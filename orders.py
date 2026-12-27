"""Order lookup: find order number candidates in a mail and look them up in Shopify.

Rules:
1. Candidates (``#1234`` or keyword + digits) are looked up by number. Only numbers Shopify
   knows count as real. With at least one real number, the lookup is by number only.
2. Without a real number, the lookup is by the sender address (From, never Reply-To) only:
   the latest orders, newest first. Numbers that were mentioned but not found are reported.
3. Never both. ``method`` is ``order_number``, ``email``, ``none`` or ``unavailable``.
4. Ownership: an order found by number whose e-mail differs from the sender is withheld
   (``ownership: mismatch``); without any e-mail on the order it is withheld too (``unverified``).
"""

from __future__ import annotations

import re
from email.utils import parseaddr

from . import textutil

DEFAULT_PREFIX = "#"
DEFAULT_MIN_DIGITS = 3
DEFAULT_MAX_DIGITS = 7
MAX_CANDIDATES = 3
EMAIL_LOOKUP_LIMIT = 5

_KEYWORDS = (
    r"bestellnummer|bestell-?nr\.?|bestellung(?:snummer)?|auftragsnummer|"
    r"order\s+number|order\s+no\.?|order\s+nr\.?|order"
)


def _settings_int(settings: dict, key: str, default: int) -> int:
    try:
        return int(((settings or {}).get("order_numbers") or {}).get(key, default))
    except (TypeError, ValueError):
        return default


def number_rules(settings: dict | None) -> dict:
    settings = settings or {}
    on = settings.get("order_numbers") or {}
    prefix = str(on.get("prefix", DEFAULT_PREFIX) if on.get("prefix") is not None else DEFAULT_PREFIX)
    min_d = max(1, _settings_int(settings, "min_digits", DEFAULT_MIN_DIGITS))
    max_d = max(min_d, _settings_int(settings, "max_digits", DEFAULT_MAX_DIGITS))
    return {"prefix": prefix, "min_digits": min_d, "max_digits": max_d}


_ADDRESS = re.compile(r"[\w.+%'-]+@[\w-]+(?:\.[\w-]+)+")
MAX_NAMED = 5

# Ownership of an order found by number, the most careful answer first.
WITHHELD = ("mismatch", "unverified")
SHOWN = ("owner", "confirmed", "named", "match")


def extract_candidates(subject: str, text: str, settings: dict | None = None) -> list[str]:
    """Order names like ``#1234`` found in subject and text (max 3, subject first)."""
    rules = number_rules(settings)
    prefix = re.escape(rules["prefix"]) if rules["prefix"] else ""
    digits = r"(\d{%d,%d})(?!\d)" % (rules["min_digits"], rules["max_digits"])
    patterns = []
    if prefix:
        patterns.append(re.compile(r"(?<![\w#])" + prefix + r"\s?" + digits))
    patterns.append(re.compile(
        r"(?<![\w])(?:" + _KEYWORDS + r")\s*(?:[:.]\s*)?(?:nr\.?|no\.?|nummer|number)?\s*[:#]?\s*"
        + (r"(?:" + prefix + r")?" if prefix else "") + r"\s?" + digits,
        re.I,
    ))
    found: list[tuple[int, int, str]] = []
    for source_index, source in enumerate((subject or "", text or "")):
        for pattern in patterns:
            for match in pattern.finditer(source):
                # A digit run directly before (e.g. "12#345") is not an order number.
                found.append((source_index, match.start(), match.group(1)))
    out: list[str] = []
    for _, _, number in sorted(found):
        name = f"{rules['prefix']}{number}"
        if name not in out:
            out.append(name)
        if len(out) >= MAX_CANDIDATES:
            break
    return out


def search_value(value: str) -> str:
    """Quote a value for Shopify's search syntax (``name:"#1234"``)."""
    cleaned = re.sub(r"[\x00-\x1f\x7f]", "", str(value))
    return '"' + cleaned.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _money(set_value) -> dict | None:
    money = (set_value or {}).get("shopMoney") or {}
    if not money:
        return None
    return {"amount": money.get("amount"), "currency": money.get("currencyCode")}


def _nodes(value) -> list:
    if isinstance(value, dict):
        return value.get("nodes") or [e.get("node") for e in value.get("edges") or [] if e.get("node")]
    return value or []


def customer_name(node: dict) -> str:
    """Who ordered: name of the billing address, else of the customer account. Not the shipping address, a gift
    goes to somebody else."""
    for person in (node.get("billingAddress"), node.get("customer")):
        name = textutil.clean_name(" ".join(str((person or {}).get(k) or "") for k in ("firstName", "lastName")))
        if name:
            return name
    return ""


def minimize(node: dict) -> dict:
    """Only the fields the reply needs: no address lines, no phone. ``customer_name`` is only for the greeting,
    ``cases.build_case`` takes it out of the order again."""
    return {
        "customer_name": customer_name(node),
        "name": node.get("name"),
        "created_at": node.get("createdAt"),
        "cancelled_at": node.get("cancelledAt"),
        "financial_status": node.get("displayFinancialStatus"),
        "fulfillment_status": node.get("displayFulfillmentStatus"),
        "total": _money(node.get("totalPriceSet")),
        "payment_gateways": list(node.get("paymentGatewayNames") or []),
        "line_items": [
            {"title": li.get("title"), "variant": li.get("variantTitle"), "quantity": li.get("quantity")}
            for li in _nodes(node.get("lineItems"))
        ],
        "fulfillments": [
            {
                "status": f.get("status"),
                "created_at": f.get("createdAt"),
                "delivered_at": f.get("deliveredAt"),
                "tracking": [
                    {"company": t.get("company"), "number": t.get("number"), "url": t.get("url")}
                    for t in (f.get("trackingInfo") or [])
                ],
            }
            for f in (node.get("fulfillments") or [])
        ],
        "shipping_country": ((node.get("shippingAddress") or {}).get("countryCodeV2")),
        "refunds": [
            {"amount": _money(r.get("totalRefundedSet")), "created_at": r.get("createdAt")}
            for r in (node.get("refunds") or [])
        ],
    }


def _order_emails(node: dict) -> set[str]:
    emails = set()
    for value in (
        node.get("email"),
        (node.get("customer") or {}).get("email"),
        ((node.get("customer") or {}).get("defaultEmailAddress") or {}).get("emailAddress"),
    ):
        if value:
            emails.add(str(value).strip().casefold())
    return emails


def sender_address(from_header_or_addr: str) -> str:
    _, addr = parseaddr(from_header_or_addr or "")
    addr = (addr or "").strip()
    return addr if "@" in addr else ""


def _note_field_errors(nodes: list, result: dict) -> None:
    for node in nodes or []:
        for message in node.get("_field_errors") or []:
            if "email" in message.lower() and "email_field_not_available" not in result["warnings"]:
                result["warnings"].append("email_field_not_available")


def named_addresses(text: str, sender: str = "") -> list[str]:
    """Other e-mail addresses written in the mail. Empty for a long list: that is guessing, not a customer."""
    own = sender_address(sender).casefold()
    found = dict.fromkeys(a.casefold() for a in _ADDRESS.findall(text or ""))
    found.pop(own, None)
    return list(found) if len(found) <= MAX_NAMED else []


def lookup(candidates: list[str], sender: str, client, trusted_owner: bool = False, named=(), confirmed=()) -> dict:
    """Run the lookup rules. ``client`` needs ``find_orders(query, first)`` or is None.

    ``trusted_owner`` (shop owner's own test address, see cases.owner_exception) keeps orders that
    belong to other addresses instead of withholding them; their ownership is reported as ``owner``.
    ``named``: addresses written in the mail. An order the mail names by number and by its address counts as the
    customer's (``named``): a stranger may guess a number, but not the address with it. ``confirmed``: order names
    the shop owner has assigned to this sender (``confirmed``)."""
    result = {
        "method": "none",
        "searched_numbers": list(candidates or []),
        "not_found_numbers": [],
        "withheld_numbers": [],
        "ownership": "not_applicable",
        "orders": [],
        "error": None,
        "warnings": [],
    }
    if client is None:
        result["method"] = "unavailable"
        return result
    sender_cf = sender_address(sender).casefold()
    try:
        real: list[dict] = []
        for name in candidates or []:
            nodes = client.find_orders("name:" + search_value(name), 1)
            _note_field_errors(nodes, result)
            node = next((n for n in nodes if str(n.get("name", "")) == name), None)
            if node:
                real.append(node)
            else:
                result["not_found_numbers"].append(name)
        if real:
            result["method"] = "order_number"
            states = set()
            for node in real:
                emails = _order_emails(node)
                if sender_cf and sender_cf in emails:
                    state = "match"
                elif trusted_owner:
                    state = "owner"
                elif node.get("name") in confirmed:
                    state = "confirmed"
                elif emails & set(named):
                    state = "named"
                else:
                    state = "mismatch" if emails else "unverified"
                states.add(state)
                if state in WITHHELD:
                    result["withheld_numbers"].append(node.get("name"))
                else:
                    result["orders"].append(minimize(node))
            result["ownership"] = next(s for s in (*WITHHELD, *SHOWN) if s in states)
            return result
        if not sender_cf:
            return result
        result["method"] = "email"
        nodes = client.find_orders("email:" + search_value(sender_address(sender)), EMAIL_LOOKUP_LIMIT)
        _note_field_errors(nodes, result)
        for node in nodes[:EMAIL_LOOKUP_LIMIT]:
            # Shopify's search is fuzzy: keep only orders that really carry this address.
            if sender_cf in _order_emails(node):
                result["orders"].append(minimize(node))
        result["ownership"] = "match" if result["orders"] else "not_applicable"
        return result
    except Exception as exc:  # network, auth, GraphQL errors
        result["error"] = str(exc)[:300]
        result["orders"] = []
        return result
