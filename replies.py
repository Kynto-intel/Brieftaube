"""Reply rules and mail signature: what the shop owner sets on the Brieftaube page.

Everything here comes from the plugin settings (texts) and the plugin data folder (logo). Empty means
"no rule"; the plugin never fills in deadlines or promises of its own.

    reply_style_notes: "..."                 # general writing rules
    topic_rules: {payment: "...", order_status_shipped: "...", ...}
    topic_names: {payment: "Money", ...}     # only for the page
    order_deadlines: {ship_days: 7, transit_days: 10}
    custom_rules: [{id: "...", name: "Geschenk", keywords: ["geschenk"], text: "...", enabled: true}]
    signature: {enabled: true, text: "...", logo_width: 160, logo_url: "https://..."}
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import html
import os
import re
import struct
import uuid
from difflib import SequenceMatcher
from datetime import datetime, timezone
from pathlib import Path

from . import classify, drafts

GENERAL_MAX = 3000
RULE_MAX = 2000
SIGNATURE_MAX = 2000
DAYS_MAX = 365
LOGO_MAX_BYTES = 500_000
LOGO_MAX_SIDE = 4000
LOGO_WIDTH = (40, 600, 160)  # min, max, default

# "Where is my order" is split by the state of the order; every other topic has one field.
ORDER_RULES = ("order_status_unpaid", "order_status_unshipped", "order_status_shipped", "order_status_late")
TOPIC_RULES = ORDER_RULES + (
    "payment", "return_exchange", "damaged_wrong", "size_fit", "cancel_change", "product_question", "other",
)


CUSTOM_MAX = 30
CUSTOM_NAME_MAX = 60
KEYWORDS_MAX = 20
KEYWORD_LENGTH = (3, 60)

# What the AI writes where a fact is missing. A mail with such a mark is never sent.
CHECK_MARK = re.compile(r"\[\s*(?:bitte\s+prüfen|please\s+check)\b", re.I)


_CHECK = re.compile(r"\[\s*(?:bitte\s+prüfen|please\s+check)\b\s*:?\s*([^\[\]]*)\]", re.I)
_OPEN_QUESTION = re.compile(r"(?:wo|wann|was|wie|wer|wen|wem|warum|wieso|weshalb|wohin|woher|welche[rsnm]?|where|when|what|how|"
                            r"who|why|which)\b", re.I)
ANSWERS_MAX = 10
ANSWER_MAX = 300


class ReplySettingsError(ValueError):
    """A value from the settings form is not acceptable."""


def open_checks(text: str) -> list[dict]:
    """The marks the shop owner has to settle: {mark, question, kind}. ``yes_no`` and ``open`` are questions, ``note`` is
    a remark that can simply be taken out."""
    out = {}
    for found in _CHECK.finditer(str(text or "")):
        question = " ".join(found[1].split())
        kind = "note" if not question.endswith("?") else "open" if _OPEN_QUESTION.match(question) else "yes_no"
        out.setdefault(question, {"mark": found[0], "question": question, "kind": kind})
    return list(out.values())


def drop_check(text: str, mark: str) -> str:
    """The text without this mark."""
    if not _CHECK.fullmatch(str(mark or "")) or mark not in text:
        raise ReplySettingsError("This mark is no longer in the draft.")
    text = re.sub(re.escape(mark) + r"[.!]?", "", text)
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+(?=\n|$)", "", re.sub(r"(?<=\S)[ \t]{2,}", " ", text))).strip()


def _same_question(a: str, b: str) -> bool:
    """A model does not always repeat a question word by word."""
    a, b = (" ".join(re.findall(r"\w+", x.casefold())) for x in (a, b))
    return a == b or SequenceMatcher(None, a, b).ratio() >= 0.8


def settle(text: str, answers) -> str:
    """A writing rule in which the marks the shop owner has answered are replaced by the answer."""
    def answer(mark):
        found = next((a for a in answers if _same_question(a["question"], mark[1])), None)
        return f"(SETTLED: {found['question']} Answer: {found['answer']})" if found else mark[0]
    return _CHECK.sub(answer, text)


def asked_again(text: str, answers) -> bool:
    return any(_same_question(a["question"], c["question"]) for c in open_checks(text) for a in answers)


def clean_answers(value, draft: dict) -> list[dict]:
    """[{question, answer}]: what is known already plus the new ones. Only questions the draft really asks."""
    known = {a["question"]: a["answer"] for a in draft.get("answers") or []}
    if not isinstance(value, (list, tuple)):
        raise ReplySettingsError("answers: expected a list")
    asked = {c["question"] for c in open_checks(draft.get("body"))} | set(known)
    for item in value:
        item = item if isinstance(item, dict) else {}
        question, answer = str(item.get("question") or ""), " ".join(str(item.get("answer") or "").split())
        if question not in asked:
            raise ReplySettingsError("This question is no longer in the draft.")
        if not answer or len(answer) > ANSWER_MAX:
            raise ReplySettingsError(f"answer: 1 to {ANSWER_MAX} characters")
        known[question] = answer
    return [{"question": q, "answer": a} for q, a in list(known.items())[-ANSWERS_MAX:]]


def _text(value, limit: int, field: str) -> str:
    text = str(value or "").replace("\r\n", "\n").replace("\r", "\n")
    text = "".join(c for c in text if c in "\n\t" or ord(c) >= 32).strip()
    if len(text) > limit:
        raise ReplySettingsError(f"{field}: at most {limit} characters")
    return text


def _stored_text(value) -> str:
    return value.strip() if isinstance(value, str) else ""


def _days(value, field: str) -> int | None:
    if value is None or str(value).strip() == "":
        return None
    raw = str(value).strip()
    if isinstance(value, bool) or not re.fullmatch(r"[0-9]{1,3}", raw) or not 1 <= int(raw) <= DAYS_MAX:
        raise ReplySettingsError(f"{field}: a whole number of days from 1 to {DAYS_MAX}, or empty")
    return int(raw)


def _stored_days(value) -> int | None:
    try:
        return _days(value, "")
    except ReplySettingsError:
        return None


# ---------------------------------------------------------------------------------- rules

def clean_general(value) -> str:
    return _text(value, GENERAL_MAX, "general")


def clean_topics(payload: dict) -> tuple[dict, dict]:
    """(topic_rules, order_deadlines) from the form. Always complete, so cleared fields are stored."""
    rules = payload.get("topic_rules") or {}
    if not isinstance(rules, dict):
        raise ReplySettingsError("topic_rules: expected an object")
    days = payload.get("order_deadlines") or {}
    if not isinstance(days, dict):
        raise ReplySettingsError("order_deadlines: expected an object")
    return (
        {key: _text(rules.get(key), RULE_MAX, key) for key in TOPIC_RULES},
        {key: _days(days.get(key), key) for key in ("ship_days", "transit_days")},
    )


def topic_rules(settings: dict) -> dict:
    raw = (settings or {}).get("topic_rules")
    raw = raw if isinstance(raw, dict) else {}
    return {key: _stored_text(raw.get(key)) for key in TOPIC_RULES}


def topic_names(settings: dict) -> dict:
    """{category: name} for the categories the shop owner has renamed. Only the page shows them, no model."""
    raw = (settings or {}).get("topic_names")
    raw = raw if isinstance(raw, dict) else {}
    return {cat: _stored_text(raw.get(cat)) for cat in classify.CATEGORIES if _stored_text(raw.get(cat))}


def clean_topic(payload: dict, settings: dict) -> dict:
    """{setting: value} for one topic from the form: its name, rules, deadlines and words. The rest stays."""
    topic = payload.get("topic")
    if topic not in classify.CATEGORIES:
        raise ReplySettingsError("topic: unknown")
    names = {**dict.fromkeys(classify.CATEGORIES, ""), **topic_names(settings)}
    names[topic] = " ".join(_text(payload.get("name"), CUSTOM_NAME_MAX, "name").split())
    out = {"topic_names": names}
    keys = ORDER_RULES if topic == "order_status" else (topic,) if topic in TOPIC_RULES else ()
    if keys:
        sent = payload.get("rules") if isinstance(payload.get("rules"), dict) else {}
        days = payload.get("days") if topic == "order_status" else order_deadlines(settings)
        rules = {**topic_rules(settings), **{key: sent.get(key) for key in keys}}
        out["topic_rules"], out["order_deadlines"] = clean_topics({"topic_rules": rules, "order_deadlines": days})
    if topic != "other":
        group = classify.SENDERS if topic == "not_customer" else topic
        out["classifier"] = classify.clean_words({group: payload.get("words")}, settings, {group: payload.get("ignored")})
    return out


def clean_custom(value) -> list[dict]:
    """The shop owner's own rules from the form. Each needs a name, keywords and a text."""
    if not isinstance(value, list):
        raise ReplySettingsError("custom_rules: expected a list")
    if len(value) > CUSTOM_MAX:
        raise ReplySettingsError(f"custom_rules: at most {CUSTOM_MAX} rules")
    out, names, ids = [], set(), set()
    for item in value:
        item = item if isinstance(item, dict) else {}
        name = " ".join(_text(item.get("name"), CUSTOM_NAME_MAX, "name").split())
        if not name:
            raise ReplySettingsError("name: every rule needs a name")
        if name.casefold() in names:
            raise ReplySettingsError(f"name: there are two rules called {name}")
        names.add(name.casefold())
        raw = item.get("keywords")
        raw = raw if isinstance(raw, list) else re.split(r"[,;\n]", str(raw or ""))
        words = list(dict.fromkeys(w for w in (" ".join(str(k or "").split()).casefold() for k in raw) if w))
        low, high = KEYWORD_LENGTH
        bad = [w for w in words if not low <= len(w) <= high]
        if bad:
            raise ReplySettingsError(f"keywords ({name}): {low} to {high} characters each, not: {bad[0][:high]}")
        if not words or len(words) > KEYWORDS_MAX:
            raise ReplySettingsError(f"keywords ({name}): 1 to {KEYWORDS_MAX} words")
        text = _text(item.get("text"), RULE_MAX, f"text ({name})")
        if not text:
            raise ReplySettingsError(f"text ({name}): the rule is empty")
        rule_id = str(item.get("id") or "")
        if not re.fullmatch(r"[0-9a-f]{8,32}", rule_id) or rule_id in ids:
            rule_id = uuid.uuid4().hex[:12]
        ids.add(rule_id)
        out.append({"id": rule_id, "name": name, "keywords": words, "text": text,
                    "enabled": item.get("enabled") is not False})
    return out


def custom_rules(settings: dict) -> list[dict]:
    """Stored rules; entries that are broken in config.yaml are left out."""
    raw = (settings or {}).get("custom_rules")
    out = []
    for item in raw if isinstance(raw, list) else []:
        try:
            out.extend(clean_custom([item]))
        except ReplySettingsError:
            continue
    return out


def matching_custom(settings: dict, subject: str, text: str) -> list[dict]:
    """Active rules with a keyword in the mail (at the start of a word, so "geschenk" also finds
    "Geschenkbox")."""
    haystack = " ".join(f"{subject}\n{text}".casefold().split())
    return [r for r in custom_rules(settings) if r["enabled"]
            and any(re.search(r"(?<!\w)" + re.escape(w), haystack) for w in r["keywords"])]


def order_deadlines(settings: dict) -> dict:
    raw = (settings or {}).get("order_deadlines")
    raw = raw if isinstance(raw, dict) else {}
    return {key: _stored_days(raw.get(key)) for key in ("ship_days", "transit_days")}


def _days_since(iso, now: datetime) -> int | None:
    try:
        then = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except ValueError:
        return None
    if then.tzinfo is None:
        then = then.replace(tzinfo=timezone.utc)
    return max(0, (now - then).days)


def order_stage(order: dict, deadlines: dict, now: datetime | None = None) -> dict:
    """State of one (minimized) order: stage, days_in_stage, late.

    Stages: cancelled, refunded, unpaid, unshipped, partly_shipped, shipped, delivered. ``late`` is only
    set when the shop owner entered a number of days, never for unpaid or delivered orders."""
    now = now or datetime.now(timezone.utc)
    payment = str(order.get("financial_status") or "").upper()
    fulfillment = str(order.get("fulfillment_status") or "").upper()
    sent = [f for f in order.get("fulfillments") or []
            if str(f.get("status") or "").upper() not in ("CANCELLED", "ERROR", "FAILURE")]
    since_order = _days_since(order.get("created_at"), now)
    if order.get("cancelled_at"):
        return {"stage": "cancelled", "days_in_stage": None, "late": False}
    if fulfillment == "PARTIALLY_FULFILLED":
        stage, days, limit = "partly_shipped", since_order, deadlines.get("ship_days")
    elif fulfillment == "FULFILLED":
        if sent and all(f.get("delivered_at") for f in sent):
            last = max(str(f["delivered_at"]) for f in sent)
            return {"stage": "delivered", "days_in_stage": _days_since(last, now), "late": False}
        dates = [str(f.get("created_at")) for f in sent if f.get("created_at")]
        stage, limit = "shipped", deadlines.get("transit_days")
        days = _days_since(max(dates), now) if dates else None
    elif payment in ("REFUNDED", "VOIDED"):
        return {"stage": "refunded", "days_in_stage": None, "late": False}
    elif payment in ("PENDING", "PARTIALLY_PAID", "EXPIRED"):
        return {"stage": "unpaid", "days_in_stage": since_order, "late": False}
    else:
        stage, days, limit = "unshipped", since_order, deadlines.get("ship_days")
    return {"stage": stage, "days_in_stage": days, "late": bool(limit and days is not None and days > limit)}


_STAGE_RULES = {
    "unpaid": ("order_status_unpaid",),
    "unshipped": ("order_status_unshipped",),
    "partly_shipped": ("order_status_unshipped", "order_status_shipped"),
    "shipped": ("order_status_shipped",),
}


def focus_orders(orders: list[dict], method: str) -> list[dict]:
    """The orders the mail is about: all named ones, or only the newest when found by e-mail address
    (older orders of the same customer would otherwise look late)."""
    return list(orders or []) if method == "order_number" else list(orders or [])[:1]


def rules_for_case(settings: dict, classification: dict, orders: list[dict], method: str,
                   subject: str = "", text: str = "") -> dict:
    """General rules plus only the rules for the topics, order states and keywords of this mail."""
    stored = topic_rules(settings)
    topics = [t for t in [classification.get("primary"), *(classification.get("secondary") or [])]
              if t and t != "not_customer"]
    keys: list[str] = []
    for topic in topics:
        if topic != "order_status":
            keys.append(topic)
            continue
        for order in focus_orders(orders, method):
            if order.get("late") and stored["order_status_late"]:
                keys.append("order_status_late")
            else:
                keys.extend(_STAGE_RULES.get(order.get("stage"), ()))
    return {
        "general": _stored_text((settings or {}).get("reply_style_notes")),
        "topics": {key: stored[key] for key in dict.fromkeys(keys) if stored.get(key)},
        "custom": {r["name"]: r["text"] for r in matching_custom(settings, subject, text)} if topics else {},
    }


# ------------------------------------------------------------------------------ signature

def _logo_path(data_dir: Path) -> Path:
    return Path(data_dir) / "signature" / "logo.img"


def image_info(data: bytes) -> tuple[str, int, int]:
    """(subtype, width, height) from the file content. Only complete PNG and JPEG files pass."""
    if len(data) >= 45 and data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR" and b"IEND" in data[-16:]:
        width, height = struct.unpack(">II", data[16:24])
        return "png", width, height
    if data[:3] == b"\xff\xd8\xff" and b"\xff\xd9" in data[-64:]:
        pos = 2
        while pos + 9 <= len(data):
            if data[pos] != 0xFF:
                break
            marker = data[pos + 1]
            if marker == 0xFF:  # fill byte
                pos += 1
                continue
            if marker == 0x01 or 0xD0 <= marker <= 0xD7:
                pos += 2
                continue
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                height, width = struct.unpack(">HH", data[pos + 5:pos + 9])
                return "jpeg", width, height
            pos += 2 + struct.unpack(">H", data[pos + 2:pos + 4])[0]
    raise ReplySettingsError("logo: only PNG or JPG images are possible")


def decode_logo(value) -> bytes:
    """Image bytes from a data URL or plain base64, checked by content and size."""
    raw = str(value or "")
    if raw.startswith("data:"):
        raw = raw.partition(",")[2]
    if len(raw) > LOGO_MAX_BYTES * 4 // 3 + 8:
        raise ReplySettingsError(f"logo: the file can be at most {LOGO_MAX_BYTES // 1000} KB")
    try:
        data = base64.b64decode(raw, validate=True)
    except (binascii.Error, ValueError):
        raise ReplySettingsError("logo: the file could not be read") from None
    return check_logo(data)


def clean_logo_url(value) -> str:
    url = str(value or "").strip()
    if url and (len(url) > 500 or not re.fullmatch(r"https://[^\s<>\"'\\]+", url)):
        raise ReplySettingsError("logo_url: a complete address starting with https://")
    return url


def check_logo(data: bytes) -> bytes:
    """The one check every logo passes, uploaded or loaded from an address."""
    if len(data) > LOGO_MAX_BYTES:
        raise ReplySettingsError(f"logo: the file can be at most {LOGO_MAX_BYTES // 1000} KB")
    _, width, height = image_info(data)
    if not (1 <= width <= LOGO_MAX_SIDE and 1 <= height <= LOGO_MAX_SIDE):
        raise ReplySettingsError(f"logo: at most {LOGO_MAX_SIDE} x {LOGO_MAX_SIDE} pixels")
    return data


def logo_data_url(data: bytes) -> str:
    return f"data:image/{image_info(data)[0]};base64,{base64.b64encode(data).decode()}"


def _load_logo(data_dir: Path) -> bytes | None:
    try:
        data = drafts.patient(_logo_path(data_dir).read_bytes)
        image_info(data)
        return data
    except (OSError, ReplySettingsError):
        return None


def save_signature(payload: dict, data_dir: Path, save_setting) -> None:
    """Validate everything first, then store. ``logo``: missing = keep, null = remove, else new image."""
    enabled = payload.get("enabled") is True
    text = _text(payload.get("text"), SIGNATURE_MAX, "text")
    if enabled and not text:
        raise ReplySettingsError("text: needed while the signature is on (many mail programs hide images)")
    low, high, default = LOGO_WIDTH
    raw_width = payload.get("logo_width")
    raw_width = default if raw_width in (None, "") else raw_width
    if isinstance(raw_width, bool) or not re.fullmatch(r"[0-9]{1,4}", str(raw_width).strip()) \
            or not low <= int(raw_width) <= high:
        raise ReplySettingsError(f"logo_width: a whole number from {low} to {high}")
    logo_url = clean_logo_url(payload.get("logo_url"))
    logo = decode_logo(payload["logo"]) if payload.get("logo") else None
    path = _logo_path(data_dir)
    if logo is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f".{uuid.uuid4().hex}.tmp")
        tmp.write_bytes(logo)
        drafts.patient(lambda: os.replace(tmp, path))
    elif "logo" in payload:
        path.unlink(missing_ok=True)
    save_setting("signature", {"enabled": enabled, "text": text, "logo_width": int(raw_width),
                               "logo_url": logo_url})


def load_signature(settings: dict, data_dir: Path) -> dict:
    """Stored signature: enabled, text, logo_width, logo (bytes or None), logo_type, fingerprint.

    ``fingerprint`` is empty while no signature is appended; otherwise it changes with every visible
    change, so the server can tell whether the user saw the version that would be sent."""
    raw = (settings or {}).get("signature")
    raw = raw if isinstance(raw, dict) else {}
    text = _stored_text(raw.get("text"))
    low, high, default = LOGO_WIDTH
    width = raw.get("logo_width")
    width = width if isinstance(width, int) and not isinstance(width, bool) and low <= width <= high else default
    logo = _load_logo(data_dir)
    enabled = raw.get("enabled") is True and bool(text)
    fingerprint = ""
    if enabled:
        digest = hashlib.sha256(f"{width}\n{text}\n".encode() + (logo or b""))
        fingerprint = digest.hexdigest()[:16]
    return {"enabled": enabled, "text": text, "logo_width": width, "logo": logo,
            "logo_type": image_info(logo)[0] if logo else None, "fingerprint": fingerprint}


def public_signature(sig: dict) -> dict:
    """For the UI: the logo as a data URL."""
    logo = sig.get("logo")
    return {**{k: sig[k] for k in ("enabled", "text", "logo_width", "fingerprint")},
            "logo": logo_data_url(logo) if logo else None}


_URL = re.compile(r"https?://[^\s<>\"']+", re.I)


def text_to_html(text: str) -> str:
    """Escaped text with line breaks; only http(s) addresses become links."""
    out, pos = [], 0
    for match in _URL.finditer(text):
        url = match.group(0).rstrip(".,;:!?)]}")
        out.append(html.escape(text[pos:match.start()]))
        out.append(f'<a href="{html.escape(url, quote=True)}">{html.escape(url)}</a>')
        pos = match.start() + len(url)
    out.append(html.escape(text[pos:]))
    return "".join(out).replace("\n", "<br>\n")


# In a signature people write addresses without https://. Bare names only with a common ending, so that
# "z.B." or "Dr.med" stays text.
_SIGNATURE_LINK = re.compile(
    r"(?P<url>https?://[^\s<>\"']+)"
    r"|(?P<mail>[\w.+-]+@(?:[\w-]+\.)+[a-z]{2,})"
    r"|(?<![\w@./-])(?P<host>(?:www\.(?:[\w-]+\.)+[a-z]{2,}"
    r"|(?:[\w-]+\.)+(?:de|at|ch|eu|com|net|org|info|shop|store|online|io|uk|fr|nl|it|es|pl))"
    r"(?![\w-])(?:/[^\s<>\"']*)?)", re.I)

# Mail programs turn street addresses, phone numbers and dates into links on their own. They cannot be told not to,
# but such a link can look like the text around it. Not solved with invisible characters inside the address: spam
# filters count those as an attempt to hide something.
_STYLE = (".bt-plain a, u + #body .bt-plain a, #MessageViewBody .bt-plain a "
          "{color:inherit !important;text-decoration:none !important;font:inherit !important}")


def signature_html(text: str) -> str:
    """Web and mail addresses become links. Everything else is marked as plain text, see ``_STYLE``."""
    out, pos = [], 0

    def plain(part: str) -> None:
        if part:
            out.append(f'<span class="bt-plain">{html.escape(part)}</span>' if part.strip() else part)
    for match in _SIGNATURE_LINK.finditer(text):
        shown = match.group(0).rstrip(".,;:!?)]}")
        prefix = {"mail": "mailto:", "host": "https://"}.get(match.lastgroup, "")
        plain(text[pos:match.start()])
        out.append(f'<a href="{html.escape(prefix + shown, quote=True)}">{html.escape(shown)}</a>')
        pos = match.start() + len(shown)
    plain(text[pos:])
    return "".join(out).replace("\n", "<br>\n")


def plain_body(body: str, sig: dict) -> str:
    return f"{body.rstrip()}\n\n{sig['text']}\n"


def html_body(body: str, sig: dict, logo_cid: str | None) -> str:
    parts = [f"<div>{text_to_html(body.rstrip())}</div>", "<br>", f"<div>{signature_html(sig['text'])}</div>"]
    if logo_cid:
        width = int(sig["logo_width"])
        parts.append(f'<div style="margin-top:12px"><img src="cid:{html.escape(logo_cid, quote=True)}" alt="Logo" '
                     f'width="{width}" style="width:{width}px;max-width:100%;height:auto;border:0"></div>')
    return ('<!DOCTYPE html>\n<html><head><meta charset="utf-8">\n'
            f'<style>{_STYLE}</style></head>\n'
            '<body id="body" style="font-family:Arial,Helvetica,sans-serif;font-size:14px;line-height:1.5">\n'
            + "\n".join(parts) + "\n</body></html>\n")
