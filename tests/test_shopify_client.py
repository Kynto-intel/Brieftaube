import io
import json
import threading
import urllib.error
import urllib.parse

import pytest

from brieftaube import shopify_client as sc


class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def http_error(url, code, payload):
    return urllib.error.HTTPError(url, code, "err", {}, io.BytesIO(json.dumps(payload).encode()))


class FakeShopify:
    """Fake token endpoint + GraphQL endpoint."""

    def __init__(self, expires_in=86399, graphql=None):
        self.token_calls = 0
        self.graphql_calls = []
        self.expires_in = expires_in
        self.graphql = graphql or (lambda body, token: {"data": {"shop": {"name": "Test Shop"}}})
        self.reject_tokens = set()
        self.lock = threading.Lock()

    def __call__(self, req, timeout=None):
        url = req.full_url
        if url.endswith("/admin/oauth/access_token"):
            form = urllib.parse.parse_qs(req.data.decode())
            assert form["grant_type"] == ["client_credentials"]
            assert "scope" not in form
            if form["client_secret"] != ["secret"]:
                raise http_error(url, 400, {"error": "invalid_client"})
            with self.lock:
                self.token_calls += 1
                n = self.token_calls
            return Resp(json.dumps({"access_token": f"tok{n}", "scope": "read_orders",
                                    "expires_in": self.expires_in}).encode())
        assert "/admin/api/2026-10/graphql.json" in url
        token = req.headers.get("X-shopify-access-token")
        self.graphql_calls.append(token)
        if token in self.reject_tokens:
            raise http_error(url, 401, {"errors": "Invalid API key or access token"})
        return Resp(json.dumps(self.graphql(json.loads(req.data), token)).encode())


class Clock:
    def __init__(self, now=1_000_000.0):
        self.now = now

    def __call__(self):
        return self.now


def make(fake, clock=None, store=None, secret="secret"):
    return sc.ShopifyClient("test-shop.myshopify.com", "cid", secret, opener=fake,
                            clock=clock or Clock(), token_store=store or sc.MemoryTokenStore())


def test_token_is_cached():
    fake = FakeShopify()
    client = make(fake)
    assert client.shop_name() == "Test Shop"
    assert client.shop_name() == "Test Shop"
    assert fake.token_calls == 1
    assert fake.graphql_calls == ["tok1", "tok1"]


def test_token_renewed_when_less_than_60_minutes_left():
    fake, clock = FakeShopify(), Clock()
    client = make(fake, clock)
    client.shop_name()
    clock.now += 86399 - 61 * 60  # 61 minutes left: still fine
    client.shop_name()
    assert fake.token_calls == 1
    clock.now += 2 * 60  # 59 minutes left: renew
    client.shop_name()
    assert fake.token_calls == 2 and fake.graphql_calls[-1] == "tok2"


def test_artificially_expired_cache_renews_without_intervention():
    fake, clock = FakeShopify(), Clock()
    store = sc.MemoryTokenStore()
    store.set({"access_token": "old", "expires_at": clock.now - 10, "domain": "test-shop.myshopify.com",
               "client_id": "cid"})
    client = make(fake, clock, store)
    assert client.shop_name() == "Test Shop"
    assert fake.graphql_calls == ["tok1"]
    assert store.get()["access_token"] == "tok1"


def test_cache_survives_restart_via_store():
    fake, clock, store = FakeShopify(), Clock(), sc.MemoryTokenStore()
    make(fake, clock, store).shop_name()
    second = make(fake, clock, store)  # new process, same persistent store
    second.shop_name()
    assert fake.token_calls == 1


def test_cache_of_other_shop_is_ignored():
    fake, store = FakeShopify(), sc.MemoryTokenStore()
    store.set({"access_token": "x", "expires_at": 9e12, "domain": "other.myshopify.com", "client_id": "cid"})
    make(fake, store=store).shop_name()
    assert fake.graphql_calls == ["tok1"]


def test_401_renews_once_and_retries():
    fake = FakeShopify()
    client = make(fake)
    client.shop_name()
    fake.reject_tokens.add("tok1")
    assert client.shop_name() == "Test Shop"
    assert fake.graphql_calls == ["tok1", "tok1", "tok2"]


def test_401_twice_raises():
    fake = FakeShopify()
    fake.reject_tokens.update({"tok1", "tok2"})
    with pytest.raises(sc.ShopifyError) as e:
        make(fake).shop_name()
    assert e.value.code == "unauthorized"


def test_concurrent_requests_renew_once():
    fake = FakeShopify()
    client = make(fake)
    threads = [threading.Thread(target=client.shop_name) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert fake.token_calls == 1


def test_wrong_secret_message():
    with pytest.raises(sc.ShopifyError) as e:
        make(FakeShopify(), secret="wrong").shop_name()
    assert e.value.code == "invalid_client"


def test_shop_not_permitted_hint():
    def opener(req, timeout=None):
        raise http_error(req.full_url, 400, {"error": "shop_not_permitted",
                                             "error_description": "Client credentials cannot be performed on this shop."})
    with pytest.raises(sc.ShopifyError) as e:
        make(opener).access_token()
    assert e.value.code == "shop_not_permitted"
    assert "same Shopify organization" in str(e.value)


def test_secret_and_token_never_in_repr_or_errors():
    client = make(FakeShopify(), secret="secret")
    client.access_token()
    assert "secret" not in repr(client) and "tok1" not in repr(client)
    info = client.token_info()
    assert "tok1" not in json.dumps(info) and info["scope"] == "read_orders"


def test_access_denied_graphql_error():
    fake = FakeShopify(graphql=lambda b, t: {"errors": [{"message": "Access denied for orders field."}]})
    with pytest.raises(sc.ShopifyError) as e:
        make(fake).find_orders('name:"#1"')
    assert e.value.code == "access_denied"


def test_partial_data_keeps_nodes_and_notes_field_errors():
    payload = {"data": {"orders": {"nodes": [{"name": "#1001", "email": None}]}},
               "errors": [{"message": "This app is not approved to use the email field."}]}
    nodes = make(FakeShopify(graphql=lambda b, t: payload)).find_orders('name:"#1001"')
    assert nodes[0]["name"] == "#1001" and "email" in nodes[0]["_field_errors"][0]


def test_query_is_sent_as_variable():
    seen = {}

    def graphql(body, token):
        seen.update(body)
        return {"data": {"orders": {"nodes": []}}}

    make(FakeShopify(graphql=graphql)).find_orders('name:"#1\\" OR x"', 1)
    assert seen["variables"] == {"query": 'name:"#1\\" OR x"', "first": 1}
    assert "#1" not in seen["query"]


@pytest.mark.parametrize("value, expected", [
    ("test-shop", "test-shop.myshopify.com"),
    ("Test-Shop.myshopify.com", "test-shop.myshopify.com"),
    ("https://test-shop.myshopify.com/admin", "test-shop.myshopify.com"),
])
def test_normalize_domain(value, expected):
    assert sc.normalize_domain(value) == expected


@pytest.mark.parametrize("value", ["evil.com", "test-shop.myshopify.com.evil.com", "", "a b.myshopify.com"])
def test_normalize_domain_rejects(value):
    with pytest.raises(sc.ShopifyError):
        sc.normalize_domain(value)


def test_from_env_none_without_values():
    assert sc.from_env(lambda k: "") is None
    env = {"BRIEFTAUBE_SHOPIFY_DOMAIN": "s", "BRIEFTAUBE_SHOPIFY_CLIENT_ID": "c",
           "BRIEFTAUBE_SHOPIFY_CLIENT_SECRET": "x"}
    client = sc.from_env(lambda k: env.get(k, ""), token_store=sc.MemoryTokenStore())
    assert client.domain == "s.myshopify.com" and client.api_version == sc.DEFAULT_API_VERSION


def test_invalid_api_version():
    with pytest.raises(sc.ShopifyError):
        sc.ShopifyClient("s", "c", "x", api_version="2026-13")


def test_recent_payment_gateways_counts_and_sorts():
    seen = {}

    def graphql(body, token):
        seen.update(body)
        return {"data": {"orders": {"nodes": [
            {"paymentGatewayNames": ["PayPal"]}, {"paymentGatewayNames": ["Vorkasse", "PayPal"]},
            {"paymentGatewayNames": []}, {"paymentGatewayNames": ["paypal "]},
        ]}}}

    res = make(FakeShopify(graphql=graphql)).recent_payment_gateways(500)
    assert seen["variables"] == {"first": 100}
    assert "email" not in seen["query"] and "customer" not in seen["query"]
    assert res == [{"name": "PayPal", "orders": 3}, {"name": "Vorkasse", "orders": 1}]
