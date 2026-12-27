"""Read-only Shopify Admin GraphQL client with automatic access tokens (client credentials grant).

The app is created by the shop owner in the Shopify Dev Dashboard (same organization as the
shop). Its token lives 24 hours and has no refresh token: renewing means asking again. The client
caches the token (memory and plugin state), renews it when less than 60 minutes are left, and once
more after an HTTP 401. Token and client secret are never logged or returned.
"""

from __future__ import annotations

import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from . import runtime

DEFAULT_API_VERSION = "2026-10"  # latest stable Admin API version (shopify.dev, 2026-12)
RENEW_BEFORE = 60 * 60
TIMEOUT = 20
_DOMAIN_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}\.myshopify\.com$")
_API_VERSION_RE = re.compile(r"^(\d{4}-(01|04|07|10)|unstable)$")

ORDER_FIELDS = """
  name createdAt cancelledAt email
  customer { firstName lastName defaultEmailAddress { emailAddress } }
  billingAddress { firstName lastName }
  displayFinancialStatus displayFulfillmentStatus
  totalPriceSet { shopMoney { amount currencyCode } }
  paymentGatewayNames
  lineItems(first: 20) { nodes { title variantTitle quantity } }
  fulfillments(first: 10) { status createdAt deliveredAt trackingInfo(first: 5) { company number url } }
  shippingAddress { countryCodeV2 }
  refunds(first: 10) { createdAt totalRefundedSet { shopMoney { amount currencyCode } } }
"""

FIND_ORDERS = (
    "query FindOrders($query: String!, $first: Int!) {"
    " orders(first: $first, query: $query, sortKey: CREATED_AT, reverse: true) { nodes {"
    + ORDER_FIELDS + "} } }"
)

SHOP_NAME = "query { shop { name } }"

# Only the gateway names of recent orders: no customer data. The Admin API has no list of the
# payment methods a shop offers, so this is a suggestion the user confirms.
RECENT_GATEWAYS = (
    "query RecentGateways($first: Int!) {"
    " orders(first: $first, sortKey: CREATED_AT, reverse: true) { nodes { paymentGatewayNames } } }"
)

_ERROR_HINTS = {
    "shop_not_permitted": "The app and the shop are not in the same Shopify organization "
                          "(client credentials only work for shops of your own organization).",
    "invalid_client": "Client ID or client secret is wrong.",
    "application_cannot_be_found": "No Shopify app with this client ID was found.",
    "invalid_request": "Shopify rejected the token request.",
}


class ShopifyError(Exception):
    """A Shopify request failed. ``code`` is a short machine-readable reason."""

    def __init__(self, message: str, code: str = "shopify_error"):
        super().__init__(message)
        self.code = code


def normalize_domain(value: str) -> str:
    """Accept ``shop``, ``shop.myshopify.com`` or an admin URL; return ``shop.myshopify.com``."""
    domain = str(value or "").strip().lower()
    domain = re.sub(r"^https?://", "", domain).split("/", 1)[0]
    if domain and "." not in domain:
        domain += ".myshopify.com"
    if not _DOMAIN_RE.match(domain):
        raise ShopifyError("The shop domain must look like your-shop.myshopify.com.", "invalid_domain")
    return domain


class MemoryTokenStore:
    def __init__(self):
        self.value = None

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class StateTokenStore:
    """Token cache in the plugin's durable state (survives restarts)."""

    KEY = "shopify_token"

    def __init__(self):
        self._state = runtime.services().state

    def get(self):
        try:
            return self._state.get(self.KEY)
        except Exception:
            return None

    def set(self, value):
        try:
            self._state.set(self.KEY, value)
        except Exception:
            pass


class ShopifyClient:
    _locks: dict[str, threading.Lock] = {}
    _locks_guard = threading.Lock()

    def __init__(self, domain: str, client_id: str, client_secret: str, *,
                 api_version: str = DEFAULT_API_VERSION, token_store=None, opener=None, clock=None):
        self.domain = normalize_domain(domain)
        self.client_id = str(client_id or "").strip()
        self._secret = str(client_secret or "").strip()
        if not self.client_id or not self._secret:
            raise ShopifyError("Shopify client ID and client secret are required.", "not_configured")
        api_version = str(api_version or DEFAULT_API_VERSION).strip()
        if not _API_VERSION_RE.match(api_version):
            raise ShopifyError("Invalid Shopify API version (expected e.g. 2026-10).", "invalid_api_version")
        self.api_version = api_version
        self.store = token_store or MemoryTokenStore()
        self._open = opener or urllib.request.urlopen
        self._clock = clock or time.time
        self._token = None  # {"access_token", "expires_at", "domain", "client_id"}
        with self._locks_guard:
            self._lock = self._locks.setdefault(f"{self.domain}|{self.client_id}", threading.Lock())

    def __repr__(self):  # never show the secret or the token
        return f"ShopifyClient(domain={self.domain!r}, api_version={self.api_version!r})"

    # ------------------------------------------------------------------ token
    def _cached(self):
        for candidate in (self._token, self.store.get()):
            if (isinstance(candidate, dict) and candidate.get("access_token")
                    and candidate.get("domain") == self.domain
                    and candidate.get("client_id") == self.client_id):
                return candidate
        return None

    def _fresh(self, token) -> bool:
        return bool(token) and float(token.get("expires_at", 0)) - self._clock() > RENEW_BEFORE

    def _request_token(self) -> dict:
        body = urllib.parse.urlencode({
            "grant_type": "client_credentials",
            "client_id": self.client_id,
            "client_secret": self._secret,
        }).encode("ascii")
        req = urllib.request.Request(
            f"https://{self.domain}/admin/oauth/access_token",
            data=body,
            method="POST",
            headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
        )
        try:
            with self._open(req, timeout=TIMEOUT) as resp:
                data = json.loads(resp.read().decode("utf-8") or "{}")
        except urllib.error.HTTPError as e:
            code, detail = "token_request_failed", ""
            try:
                payload = json.loads(e.read().decode("utf-8") or "{}")
                code = str(payload.get("error") or code)
                detail = str(payload.get("error_description") or "")[:200]
            except Exception:
                pass
            hint = _ERROR_HINTS.get(code, f"Token request failed (HTTP {e.code}).")
            raise ShopifyError(f"{hint} {detail}".strip(), code) from None
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise ShopifyError(f"Shopify is not reachable: {getattr(e, 'reason', e)}", "network") from None
        except ValueError:
            raise ShopifyError("Shopify sent an unreadable token response.", "bad_response") from None
        access = data.get("access_token")
        if not access:
            code = str(data.get("error") or "no_token")
            raise ShopifyError(_ERROR_HINTS.get(code, "Shopify returned no access token."), code)
        expires_in = int(data.get("expires_in") or 86399)
        return {
            "access_token": access,
            "expires_at": self._clock() + expires_in,
            "scope": str(data.get("scope") or ""),
            "domain": self.domain,
            "client_id": self.client_id,
        }

    def access_token(self, force: bool = False) -> str:
        token = None if force else self._cached()
        if self._fresh(token):
            self._token = token
            return token["access_token"]
        with self._lock:
            token = None if force else self._cached()  # another thread may have renewed meanwhile
            if not self._fresh(token):
                token = self._request_token()
                self.store.set(token)
            self._token = token
            return token["access_token"]

    def token_info(self) -> dict:
        """Expiry and scopes of the cached token, without the token itself."""
        token = self._cached()
        if not token:
            return {"cached": False}
        return {
            "cached": True,
            "expires_in_minutes": int((float(token["expires_at"]) - self._clock()) // 60),
            "scope": token.get("scope", ""),
        }

    # ---------------------------------------------------------------- GraphQL
    def _post(self, query: str, variables: dict, token: str):
        req = urllib.request.Request(
            f"https://{self.domain}/admin/api/{self.api_version}/graphql.json",
            data=json.dumps({"query": query, "variables": variables or {}}).encode("utf-8"),
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "X-Shopify-Access-Token": token,
            },
        )
        with self._open(req, timeout=TIMEOUT) as resp:
            return json.loads(resp.read().decode("utf-8") or "{}")

    def graphql(self, query: str, variables: dict | None = None) -> dict:
        """Run a query. Renews the token once on HTTP 401. Raises ShopifyError on errors."""
        for attempt in range(2):
            token = self.access_token(force=attempt == 1)
            try:
                payload = self._post(query, variables or {}, token)
                break
            except urllib.error.HTTPError as e:
                if e.code == 401 and attempt == 0:
                    continue
                if e.code == 401:
                    raise ShopifyError("Shopify refused the access token.", "unauthorized") from None
                if e.code == 403:
                    raise ShopifyError("The app lacks a required permission (scope).", "forbidden") from None
                if e.code == 429:
                    raise ShopifyError("Shopify rate limit reached, try again shortly.", "throttled") from None
                raise ShopifyError(f"Shopify request failed (HTTP {e.code}).", "http_error") from None
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                raise ShopifyError(f"Shopify is not reachable: {getattr(e, 'reason', e)}", "network") from None
            except ValueError:
                raise ShopifyError("Shopify sent an unreadable response.", "bad_response") from None
        errors = payload.get("errors")
        data = payload.get("data")
        if errors and not data:
            messages = "; ".join(str(e.get("message", e))[:200] for e in errors if isinstance(e, dict))
            if "access denied" in messages.lower():
                raise ShopifyError(f"Access denied: {messages}", "access_denied")
            raise ShopifyError(messages or "GraphQL error", "graphql_error")
        result = data or {}
        if errors:
            # Partial data, e.g. redacted protected customer fields: keep data, report the issue.
            result["_errors"] = [str(e.get("message", e))[:200] for e in errors if isinstance(e, dict)]
        return result

    def shop_name(self) -> str:
        return str(((self.graphql(SHOP_NAME).get("shop")) or {}).get("name") or "")

    def recent_payment_gateways(self, first: int = 50) -> list[dict]:
        """Payment gateway names used in the last ``first`` orders, most used first."""
        first = max(1, min(int(first), 100))
        data = self.graphql(RECENT_GATEWAYS, {"first": first})
        counts: dict[str, list] = {}  # lower-case key -> [first spelling, count]
        for node in ((data.get("orders") or {}).get("nodes")) or []:
            for name in node.get("paymentGatewayNames") or []:
                name = " ".join(str(name).split())
                if name:
                    entry = counts.setdefault(name.lower(), [name, 0])
                    entry[1] += 1
        ranked = sorted(counts.values(), key=lambda e: (-e[1], e[0].lower()))
        return [{"name": name, "orders": count} for name, count in ranked]

    def find_orders(self, query: str, first: int = 5) -> list[dict]:
        first = max(1, min(int(first), 10))
        data = self.graphql(FIND_ORDERS, {"query": query, "first": first})
        nodes = ((data.get("orders") or {}).get("nodes")) or []
        if data.get("_errors"):
            for node in nodes:
                node["_field_errors"] = data["_errors"]
        return nodes


ENV_KEYS = {
    "domain": "BRIEFTAUBE_SHOPIFY_DOMAIN",
    "client_id": "BRIEFTAUBE_SHOPIFY_CLIENT_ID",
    "client_secret": "BRIEFTAUBE_SHOPIFY_CLIENT_SECRET",
}


def configured(get) -> bool:
    return all(get(v) for v in ENV_KEYS.values())


def from_env(get, api_version: str | None = None, token_store=None):
    """Client from BRIEFTAUBE_SHOPIFY_* values, or None when Shopify is not set up."""
    if not configured(get):
        return None
    if token_store is None:
        try:
            token_store = StateTokenStore()
        except Exception:
            token_store = MemoryTokenStore()
    return ShopifyClient(
        get(ENV_KEYS["domain"]), get(ENV_KEYS["client_id"]), get(ENV_KEYS["client_secret"]),
        api_version=api_version or DEFAULT_API_VERSION, token_store=token_store,
    )
