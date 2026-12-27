"""The privacy details have to be true: they show exactly what a model gets, and every request is in the log."""

import json
from pathlib import Path

import pytest

from brieftaube import automation, drafts, mailcore, model, privacy, runtime, shopify_client, tools
from test_automation import Model
from test_cases_tools import FakeShop, mail, node
from test_rewrite import again, shop, suggest

CUSTOMER = "kunde@example.net"
ORDER = "Wo ist meine Bestellung #1234?"


@pytest.fixture
def store(isolated_runtime):
    return drafts.default_store()


def describe(m, factory=shop):
    return privacy.describe(m, factory)


def test_shows_exactly_what_the_model_gets(store):
    m, fake = mail("Frage", ORDER, sender=CUSTOMER), Model()
    before = describe(m)
    assert before["log"]["calls"] == [] and fake.calls == []
    suggest(store, fake, m)
    system, user = fake.calls[0][0]
    assert before["data"] == user["content"] and before["instructions"] == system["content"]
    entry, = describe(m)["log"]["calls"]
    assert entry["via"] == "page" and entry["same"] is True and entry["hint"] is False
    assert not before["address_in_data"] and CUSTOMER not in before["data"]


def test_log_has_no_content_and_no_address(store, isolated_runtime):
    d = suggest(store, Model(), mail("Geheimer Betreff", ORDER, sender=CUSTOMER))
    again(store, d["id"], Model(), mail("Geheimer Betreff", ORDER, sender=CUSTOMER), note="kürzer")
    raw = (isolated_runtime["data"] / "privacy.json").read_text(encoding="utf-8")
    for secret in ("Geheimer", CUSTOMER, "1234", "kürzer"):
        assert secret not in raw
    calls = describe(mail("Geheimer Betreff", ORDER, sender=CUSTOMER))["log"]["calls"]
    assert [c["hint"] for c in calls] == [True, False]  # newest first
    assert all("fingerprint" not in c for c in calls)


def test_changed_data_are_marked(store):
    suggest(store, Model(), mail("Frage", ORDER, sender=CUSTOMER))
    info = describe(mail("Frage", ORDER, sender=CUSTOMER), lambda: FakeShop([]))
    assert [c["same"] for c in info["log"]["calls"]] == [False]


def test_a_failed_request_is_in_the_log_too(store):
    def broken(messages, **options):
        raise RuntimeError("timeout")
    suggest(store, broken, mail("Frage", ORDER, sender=CUSTOMER))
    assert len(describe(mail("Frage", ORDER, sender=CUSTOMER))["log"]["calls"]) == 1


def test_nothing_goes_out_without_an_entry(store, monkeypatch):
    fake = Model()
    monkeypatch.setattr(privacy, "_change", lambda change: (_ for _ in ()).throw(OSError("disk full")))
    d = suggest(store, fake, mail("Frage", ORDER, sender=CUSTOMER))
    assert fake.calls == [] and "disk full" in drafts.rewrite_error(d)


def test_automation_is_in_the_log(store):
    m = mail("Frage", ORDER, sender=CUSTOMER)
    automation.handle_mail(m, "INBOX", Model(), store, shop, requested=False)
    assert [c["via"] for c in describe(m)["log"]["calls"]] == ["auto"]


def test_chat_is_in_the_log(store, monkeypatch):
    m = mail("Frage", ORDER, sender=CUSTOMER)
    monkeypatch.setattr(mailcore, "read_mail", lambda **kw: {**m, "to": "", "cc": ""})
    assert "error" not in json.loads(tools.read_mail({"uid": "42"}))
    assert "error" not in json.loads(tools.prepare_reply({"uid": "42"}))
    calls = describe(m)["log"]["calls"]
    assert [c["via"] for c in calls] == ["chat", "chat"] and calls[0]["same"] is None and not calls[0]["model"]


def test_withheld_order_is_named_but_its_data_stay_here(store):
    info = describe(mail("Frage", ORDER, sender="fremd@example.org"))
    assert info["shop"]["withheld_numbers"] == ["#1234"] and info["shop"]["ownership"] == "mismatch"
    assert json.loads(info["data"])["orders"] == []


def test_address_in_the_text_is_reported(store):
    info = describe(mail("Frage", f"{ORDER}\nMeine Adresse: Kunde@Example.net", sender=CUSTOMER))
    assert info["address_in_data"] is True


def test_quoted_history(store):
    assert describe(mail("Frage", "Hallo,\r\n\r\n\r\n\r\nalles gut  \r\n"))["quotes_removed"] is False
    info = describe(mail("Frage", "Danke!\n\nAm 12.03.2026 um 10:15 schrieb Shop:\n> alter Verlauf"))
    assert info["quotes_removed"] is True and "alter Verlauf" not in info["data"]


def test_sorting_names_the_words_of_the_mail(store):
    info = describe(mail("Frage", ORDER, sender=CUSTOMER))
    assert info["sorting"]["primary"] == "order_status"
    assert ["order_status", "Wo ist meine"] in info["sorting"]["words"]


def test_shopify_problem_is_reported(store):
    def broken():
        raise shopify_client.ShopifyError("no access")
    assert "no access" in describe(mail("Frage", ORDER), broken)["shop"]["error"]


def test_text_about_shopify_is_true():
    """The page says: the name, but no street and no phone number. The parcel's recipient is not asked for either."""
    asked = shopify_client.ORDER_FIELDS.lower()
    for field in ("address1", "address2", "zip", "city", "phone", "displayname", "note"):
        assert field not in asked
    assert "shippingaddress { countrycodev2 }" in asked and asked.count("firstname") == 2
    for language in ("de", "en"):
        texts = json.loads((Path(__file__).parent.parent / "locales" / f"{language}.json").read_text(encoding="utf-8"))
        assert "name" in texts["privacy"]["shop_what"].lower()


def test_shows_where_the_name_is_from(store, isolated_runtime):
    info = describe(mail("Frage", "Wie lange dauert es?\n\nLG Toni", sender=CUSTOMER, from_name="Alex Test"))
    assert json.loads(info["data"])["customer_name"] == "Toni" and info["name_from"] == "mail"
    assert info["sender_name"] == "Alex Test" and "Alex" not in info["data"]
    info = describe(mail("Frage", "Wie lange dauert es?", sender=CUSTOMER, from_name="Alex Test"), lambda: FakeShop([]))
    assert info["name_from"] == "sender" and info["sender_name"] == ""


def test_old_entries_are_deleted(store, monkeypatch):
    m = mail("Frage", ORDER, sender=CUSTOMER)
    privacy.record(m, "chat")
    later = privacy.time.time() + (privacy.LOG_DAYS + 1) * 86400
    monkeypatch.setattr(privacy.time, "time", lambda: later)
    monkeypatch.setattr(drafts, "_now", lambda: later)
    assert describe(m)["log"]["calls"] == []


def services(local="http://127.0.0.1:11434/v1"):
    from types import SimpleNamespace as N
    rows = [N(id="ollama", label="Ollama", base_url=local), N(id="cloud", label="Cloud", base_url="https://api.example.com")]
    return N(models=N(providers=lambda: rows, route=lambda: N(provider="cloud", model="big")))


def test_place_of_the_model(isolated_runtime, monkeypatch):
    assert model.destination()["local"] is None  # unknown is never shown as local
    monkeypatch.setattr(runtime, "services", services)
    assert model.destination() == {"provider": "cloud", "model": "big", "label": "Cloud", "local": False, "main": True}
    for name, local in (("small", True), ("big:cloud", False)):
        isolated_runtime["settings"]["writer"] = {"provider": "ollama", "model": name}
        assert (model.destination()["local"], model.destination()["main"]) == (local, False)
