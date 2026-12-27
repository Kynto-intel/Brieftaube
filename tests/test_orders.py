import pytest

from brieftaube import orders


def order(name, email="kunde@example.org", customer_email=None):
    return {
        "name": name, "createdAt": "2026-12-01T10:00:00Z", "cancelledAt": None, "email": email,
        "customer": {"defaultEmailAddress": {"emailAddress": customer_email}} if customer_email else None,
        "displayFinancialStatus": "PAID", "displayFulfillmentStatus": "FULFILLED",
        "totalPriceSet": {"shopMoney": {"amount": "39.90", "currencyCode": "EUR"}},
        "paymentGatewayNames": ["paypal"],
        "lineItems": {"nodes": [{"title": "Shirt", "variantTitle": "XL / Schwarz", "quantity": 1}]},
        "fulfillments": [{"status": "SUCCESS", "createdAt": "2026-12-02T10:00:00Z",
                          "trackingInfo": [{"company": "DHL", "number": "00340000000000000000", "url": "https://example.org/t"}]}],
        "shippingAddress": {"countryCodeV2": "DE", "address1": "Musterweg 1", "phone": "+49 000"},
        "refunds": [],
    }


class FakeClient:
    def __init__(self, by_name=None, by_email=None):
        self.by_name = by_name or {}
        self.by_email = by_email or {}
        self.queries = []

    def find_orders(self, query, first):
        self.queries.append(query)
        if query.startswith("name:"):
            name = query[len('name:"'):-1]
            return [self.by_name[name]] if name in self.by_name else []
        if query.startswith("email:"):
            return list(self.by_email.get(query[len('email:"'):-1], []))[:first]
        raise AssertionError(query)


@pytest.mark.parametrize("subject, text, expected", [
    ("", "Wo ist meine Bestellung #1234?", ["#1234"]),
    ("", "Bestellnummer: 1234", ["#1234"]),
    ("", "Bestell-Nr. #1234 und Bestellung 1235", ["#1234", "#1235"]),
    ("Order #1001", "order number 1002", ["#1001", "#1002"]),
    ("", "My order no. 98765 has not arrived", ["#98765"]),
    ("", "# 4321 bitte", ["#4321"]),
    ("", "PLZ 12345, Datum 12.10.2026, Sendung 00340434161234567890", []),
    ("", "Bestellung vom 12.10.2026", []),
    ("", "#12 ist zu kurz, #12345678 zu lang", []),
    ("", "#1001 #1002 #1003 #1004", ["#1001", "#1002", "#1003"]),
    ("", "Telefon 0151 1234567", []),
])
def test_extract_candidates(subject, text, expected):
    assert orders.extract_candidates(subject, text) == expected


def test_custom_prefix_and_digits():
    settings = {"order_numbers": {"prefix": "DW-", "min_digits": 4, "max_digits": 5}}
    text = "Bestellung DW-12345, Bestellnummer 2345 und #1234"
    # With a custom prefix "#1234" is no candidate; a keyword number gets the prefix.
    assert orders.extract_candidates("", text, settings) == ["DW-12345", "DW-2345"]


def test_search_value_masks_quotes_and_backslashes():
    assert orders.search_value('#1" OR email:x') == '"#1\\" OR email:x"'
    assert orders.search_value("a\\b") == '"a\\\\b"'
    assert orders.search_value("x\ny") == '"xy"'


def test_found_by_number_only():
    client = FakeClient(by_name={"#1234": order("#1234")}, by_email={"kunde@example.org": [order("#9")]})
    res = orders.lookup(["#1234"], "Kunde <Kunde@Example.org>", client)
    assert res["method"] == "order_number" and res["ownership"] == "match"
    assert [o["name"] for o in res["orders"]] == ["#1234"]
    assert all(q.startswith("name:") for q in client.queries)


def test_number_not_found_falls_back_to_email():
    client = FakeClient(by_email={"kunde@example.org": [order("#2000"), order("#1999")]})
    res = orders.lookup(["#1234"], "kunde@example.org", client)
    assert res["method"] == "email"
    assert res["not_found_numbers"] == ["#1234"]
    assert [o["name"] for o in res["orders"]] == ["#2000", "#1999"]


def test_no_number_searches_email_only():
    client = FakeClient(by_email={"kunde@example.org": [order(f"#{n}") for n in range(10, 0, -1)]})
    res = orders.lookup([], "kunde@example.org", client)
    assert res["method"] == "email" and len(res["orders"]) == 5
    assert all(q.startswith("email:") for q in client.queries)


def test_email_search_drops_fuzzy_matches():
    client = FakeClient(by_email={"kunde@example.org": [order("#1", email="andere@example.org")]})
    res = orders.lookup([], "kunde@example.org", client)
    assert res["orders"] == []


def test_mismatch_withholds_details():
    client = FakeClient(by_name={"#1234": order("#1234", email="fremd@example.net")})
    res = orders.lookup(["#1234"], "kunde@example.org", client)
    assert res["method"] == "order_number" and res["ownership"] == "mismatch"
    assert res["orders"] == [] and res["withheld_numbers"] == ["#1234"]


def test_customer_email_counts_for_ownership():
    client = FakeClient(by_name={"#1234": order("#1234", email="alt@example.org", customer_email="KUNDE@example.org")})
    assert orders.lookup(["#1234"], "kunde@example.org", client)["ownership"] == "match"


def test_unverified_without_any_email():
    node = order("#1234", email=None)
    node["_field_errors"] = ["This app is not approved to use the email field."]
    res = orders.lookup(["#1234"], "kunde@example.org", FakeClient(by_name={"#1234": node}))
    assert res["ownership"] == "unverified" and res["orders"] == []
    assert "email_field_not_available" in res["warnings"]


def test_name_must_match_exactly():
    client = FakeClient(by_name={"#1234": order("#12345")})
    res = orders.lookup(["#1234"], "", client)
    assert res["method"] == "none" and res["not_found_numbers"] == ["#1234"]


def test_unavailable_without_client():
    assert orders.lookup(["#1"], "a@example.org", None)["method"] == "unavailable"


def test_errors_are_reported_not_raised():
    class Broken:
        def find_orders(self, q, f):
            raise RuntimeError("network down")

    res = orders.lookup(["#1"], "a@example.org", Broken())
    assert "network down" in res["error"] and res["orders"] == []


def test_minimize_drops_address_and_phone():
    m = orders.minimize(order("#1"))
    flat = str(m)
    assert "Musterweg" not in flat and "+49" not in flat and "kunde@example.org" not in flat
    assert m["shipping_country"] == "DE" and m["total"] == {"amount": "39.90", "currency": "EUR"}
    assert m["fulfillments"][0]["tracking"][0]["company"] == "DHL"


def _foreign_order():
    return FakeClient(by_name={"#1234": order("#1234", email="muell@example.net")})


def test_number_and_address_of_the_order_together_count():
    named = orders.named_addresses("Bestellt mit Muell@Example.net.", "kunde@example.org")
    res = orders.lookup(["#1234"], "kunde@example.org", _foreign_order(), named=named)
    assert res["ownership"] == "named" and [o["name"] for o in res["orders"]] == ["#1234"] and not res["withheld_numbers"]


@pytest.mark.parametrize("text", ["Bestellt mit andere@example.net", "xmuell@example.net", "muell@example.net.evil.example",
                                  " ".join(f"m{i}@example.net" for i in range(5)) + " muell@example.net"])
def test_wrong_or_guessed_addresses_do_not_count(text):
    res = orders.lookup(["#1234"], "k@example.org", _foreign_order(), named=orders.named_addresses(text, "k@example.org"))
    assert res["ownership"] == "mismatch" and res["orders"] == []


def test_confirmed_covers_only_the_named_order():
    client = _foreign_order()
    client.by_name["#1235"] = order("#1235", email="andere@example.net")
    res = orders.lookup(["#1234", "#1235"], "kunde@example.org", client, confirmed=["#1234"])
    assert res["ownership"] == "mismatch" and res["withheld_numbers"] == ["#1235"]
    assert orders.lookup(["#1234"], "kunde@example.org", client, confirmed=["#1234"])["ownership"] == "confirmed"


def test_customer_name_is_who_ordered_not_who_gets_the_parcel():
    person = {"billingAddress": {"firstName": "KIM", "lastName": "MUSTER"}, "customer": {"firstName": "Alt", "lastName": "Konto"},
              "shippingAddress": {"firstName": "Oma", "lastName": "Muster", "countryCodeV2": "DE"}}
    assert orders.customer_name(person) == "Kim Muster"
    assert orders.customer_name({**person, "billingAddress": None}) == "Alt Konto"
    assert orders.customer_name({"shippingAddress": person["shippingAddress"], "customer": None}) == ""
    assert orders.customer_name({"billingAddress": {"firstName": None, "lastName": "Muster GmbH"}}) == ""
