"""REST backend: setup endpoints never return secrets; drafts are sent exactly once."""

import importlib.util
import json
import shutil
import sys
import threading
import time
from types import SimpleNamespace

import pytest

from conftest import ROOT

fastapi = pytest.importorskip("fastapi")
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


def _load_api():
    # Load the file the way Hermes does: as a stand-alone module.
    name = "hermes_dashboard_plugin_brieftaube_test"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, ROOT / "dashboard" / "plugin_api.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


api = _load_api()
runtime = api.runtime  # the API's own copy of the package


@pytest.fixture(autouse=True)
def isolated_api(tmp_path, monkeypatch):
    """The API has its own copy of the package, so conftest's isolation does not reach it."""
    monkeypatch.setattr(runtime, "settings", lambda: {})
    monkeypatch.setattr(runtime, "data_dir", lambda: tmp_path)


@pytest.fixture
def client(isolated_api, tmp_path, monkeypatch):
    env = {}
    settings = {}
    monkeypatch.setattr(runtime, "env_value", lambda k: env.get(k, ""))
    monkeypatch.setattr(runtime, "save_env", lambda k, v: env.__setitem__(k, v))
    monkeypatch.setattr(runtime, "settings", lambda: settings)
    monkeypatch.setattr(runtime, "setting", lambda k, d=None: settings.get(k, d))
    monkeypatch.setattr(runtime, "save_setting", lambda k, v: settings.__setitem__(k, v))
    monkeypatch.setattr(runtime, "data_dir", lambda: tmp_path)
    app = FastAPI()
    app.include_router(api.dashboard_backend.build_router(SimpleNamespace(services=None)))
    c = TestClient(app)
    c.env = env
    c.settings = settings
    return c


def test_setup_state_hides_secrets(client):
    client.env.update({
        "BRIEFTAUBE_MAIL_PROVIDER": "ionos", "BRIEFTAUBE_MAIL_ADDRESS": "shop@example.com",
        "BRIEFTAUBE_MAIL_PASSWORD": "super-secret-pw", "BRIEFTAUBE_SHOPIFY_CLIENT_SECRET": "shpss_" + "made-up",
        "BRIEFTAUBE_SHOPIFY_DOMAIN": "x.myshopify.com", "BRIEFTAUBE_SHOPIFY_CLIENT_ID": "cid",
    })
    res = client.get("/setup").json()
    raw = json.dumps(res)
    assert "super-secret-pw" not in raw and "shpss_" not in raw
    assert res["mail"]["password_saved"] is True and res["shopify"]["client_secret_saved"] is True
    assert res["mail"]["provider"] == "ionos"
    assert {p["id"] for p in res["providers"]} >= {"ionos", "gmail", "custom"}


def test_save_mail_keeps_stored_password_when_empty(client):
    client.env["BRIEFTAUBE_MAIL_PASSWORD"] = "old-pw"
    res = client.post("/setup/mail/save", json={"provider": "gmx", "address": "a@example.com", "password": ""}).json()
    assert res == {"ok": True}
    assert client.env["BRIEFTAUBE_MAIL_PASSWORD"] == "old-pw"
    assert client.env["BRIEFTAUBE_MAIL_PROVIDER"] == "gmx"


def test_save_mail_custom_stores_servers_and_preset_clears_them(client):
    body = {"provider": "custom", "address": "a@example.com", "password": "pw", "imap_host": "imap.example.com",
            "imap_port": "993", "smtp_host": "smtp.example.com", "smtp_port": "587", "smtp_security": "starttls"}
    assert client.post("/setup/mail/save", json=body).json()["ok"]
    assert client.env["BRIEFTAUBE_SMTP_SECURITY"] == "starttls"
    assert client.post("/setup/mail/save", json={"provider": "ionos", "address": "a@example.com"}).json()["ok"]
    assert client.env["BRIEFTAUBE_IMAP_HOST"] == ""


def test_save_mail_rejects_missing_values(client):
    res = client.post("/setup/mail/save", json={"provider": "custom", "address": "a@example.com", "password": "x"}).json()
    assert res["ok"] is False and "imap_host" in res["error"]


def test_mail_test_never_saves(client, monkeypatch):
    monkeypatch.setattr(api.mailcore, "test_connection", lambda cfg: {"ok": True, "imap": {"ok": True}, "smtp": {"ok": True}})
    res = client.post("/setup/mail/test", json={"provider": "ionos", "address": "a@example.com", "password": "pw"}).json()
    assert res["ok"] and client.env == {}


def test_shop_save_validates_domain(client):
    res = client.post("/setup/shopify/save", json={"domain": "evil.com", "client_id": "a", "client_secret": "b"}).json()
    assert res["ok"] is False
    res = client.post("/setup/shopify/save", json={"domain": "my-shop", "client_id": "a", "client_secret": "b"}).json()
    assert res["ok"] and client.env["BRIEFTAUBE_SHOPIFY_DOMAIN"] == "my-shop.myshopify.com"


class FakeMail:
    def __init__(self, fail_send=False):
        self.sent = []
        self.fail_send = fail_send
        self.lock = threading.Lock()

    def config(self):
        return {"address": "shop@example.com", "save_sent_copy": True}

    def build_message(self, cfg, to, subject, body, in_reply_to=None, references=None, signature=None):
        return {"to": to, "subject": subject, "body": body, "in_reply_to": in_reply_to}

    def send_message(self, cfg, msg):
        if self.fail_send:
            raise RuntimeError("SMTP down")
        with self.lock:
            self.sent.append(msg)

    def save_to_sent(self, cfg, msg):
        return {"ok": True, "folder": "Sent"}

    def mark_answered(self, cfg, uid, folder):
        return {"ok": True, "uid": uid}


def _draft(store, **kw):
    base = {"to": "kunde@example.org", "subject": "Re: Frage", "body": "Hallo",
            "source": {"uid": "12", "folder": "INBOX"}}
    base.update(kw)
    return store.create(**base)


def test_send_draft_once_then_sent_and_answered(tmp_path):
    store = api.drafts.Store(tmp_path)
    mail = FakeMail()
    d = _draft(store)
    result = api.send_draft(d["id"], store=store, mail=mail)
    assert result["status"] == "sent"
    assert result["after_send"]["sent_copy"]["folder"] == "Sent"
    assert result["after_send"]["answered"] == {"ok": True, "uid": "12"}
    with pytest.raises(api.drafts.DraftError, match="status: sent"):
        api.send_draft(d["id"], store=store, mail=mail)
    assert len(mail.sent) == 1


def test_parallel_send_sends_once(tmp_path):
    store = api.drafts.Store(tmp_path)
    mail = FakeMail()
    d = _draft(store)
    errors = []

    def go():
        try:
            api.send_draft(d["id"], store=store, mail=mail)
        except api.drafts.DraftError as e:
            errors.append(e)

    threads = [threading.Thread(target=go) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(mail.sent) == 1 and len(errors) == 7


def test_failed_smtp_returns_to_draft(tmp_path):
    store = api.drafts.Store(tmp_path)
    d = _draft(store)
    with pytest.raises(RuntimeError):
        api.send_draft(d["id"], store=store, mail=FakeMail(fail_send=True))
    again = store.get(d["id"])
    assert again["status"] == "draft" and "SMTP down" in again["error"]


def test_draft_endpoints(client, monkeypatch):
    store = api.drafts.Store(runtime.data_dir())
    d = _draft(store)
    got = client.get(f"/draft/{d['id']}").json()
    assert got["ok"] and got["draft"]["body"] == "Hallo"
    assert "in_reply_to" not in got["draft"] and "references" not in got["draft"]
    put = client.put(f"/draft/{d['id']}", json={"body": "Neu"}).json()
    assert put["draft"]["body"] == "Neu"
    fake = FakeMail()
    monkeypatch.setattr(api, "mailcore", fake)
    sent = client.post(f"/draft/{d['id']}/send").json()
    assert sent["ok"] and sent["draft"]["status"] == "sent"
    assert fake.sent[0]["body"] == "Neu"
    twice = client.post(f"/draft/{d['id']}/send").json()
    assert twice["ok"] is False
    assert client.put(f"/draft/{d['id']}", json={"body": "x"}).json()["ok"] is False


def test_unknown_or_bad_draft_id(client):
    assert client.get("/draft/../../etc").status_code in (200, 404)
    assert client.get("/draft/" + "0" * 32).json()["ok"] is False
    assert client.post("/draft/notanid/send").json()["ok"] is False


# ----------------------------------------------------------------------------- shop facts

def test_shop_facts_save_and_read_back(client):
    res = client.post("/setup/shop_facts/save", json={
        "payment_methods": ["PayPal", "  Kreditkarte ", "", "paypal"],
        "payment_methods_not_offered": ["Klarna"],
        "extra_facts": "Jedes Teil wird auf Bestellung gefertigt.\n\n",
    }).json()
    assert res["ok"] is True
    stored = client.settings["shop_facts"]
    assert stored == {"payment_methods": ["PayPal", "Kreditkarte"], "payment_methods_not_offered": ["Klarna"],
                      "extra_facts": ["Jedes Teil wird auf Bestellung gefertigt."]}
    assert client.get("/setup").json()["shop_facts"] == stored


@pytest.mark.parametrize("body", [
    {"payment_methods": ["Klarna"], "payment_methods_not_offered": ["klarna"]},
    {"payment_methods": ["x" * 81]},
    {"payment_methods": [f"m{i}" for i in range(21)]},
    {"payment_methods": {"a": 1}},
])
def test_shop_facts_rejects_bad_input(client, body):
    res = client.post("/setup/shop_facts/save", json=body).json()
    assert res["ok"] is False and "shop_facts" not in client.settings


def test_suggest_needs_shopify(client):
    res = client.post("/setup/shop_facts/suggest", json={}).json()
    assert res["ok"] is False and "not set up" in res["error"]


def test_suggest_counts_gateways(client, monkeypatch):
    client.env.update({"BRIEFTAUBE_SHOPIFY_DOMAIN": "x.myshopify.com", "BRIEFTAUBE_SHOPIFY_CLIENT_ID": "cid",
                       "BRIEFTAUBE_SHOPIFY_CLIENT_SECRET": "secret"})

    class Fake:
        def recent_payment_gateways(self, first):
            assert first == 50
            return [{"name": "PayPal", "orders": 3}]

    monkeypatch.setattr(api, "_shop_client", lambda payload, persistent: Fake())
    res = client.post("/setup/shop_facts/suggest", json={}).json()
    assert res == {"ok": True, "gateways": [{"name": "PayPal", "orders": 3}], "orders_checked": 50}


# ------------------------------------------------------------------------ owner addresses

def test_owner_addresses_save_clear_and_read_back(client):
    assert client.get("/setup").json()["owner_addresses"] == []
    res = client.post("/setup/owner_addresses/save", json={"owner_addresses": [" chef@example.org ", "CHEF@example.org"]}).json()
    assert res["ok"] is True and client.settings["owner_addresses"] == ["chef@example.org"]
    assert client.get("/setup").json()["owner_addresses"] == ["chef@example.org"]
    assert client.post("/setup/owner_addresses/save", json={"owner_addresses": []}).json()["ok"] is True
    assert client.settings["owner_addresses"] == []


@pytest.mark.parametrize("value", [["example.org"], ["@example.org"], ["*@example.org"], ["a@example"],
                                   [f"a{i}@example.org" for i in range(6)]])
def test_owner_addresses_rejects_patterns_and_domains(client, value):
    assert client.post("/setup/owner_addresses/save", json={"owner_addresses": value}).json()["ok"] is False
    assert "owner_addresses" not in client.settings


# ------------------------------------------------------------- reply rules and signature

PNG = ("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")


def test_replies_save_load_and_clear(client):
    assert client.get("/replies").json()["general"] == ""
    assert client.post("/replies/general/save", json={"general": " Du-Form \n"}).json()["general"] == "Du-Form"
    client.post("/replies/topic/save", json={"topic": "payment", "rules": {"payment": "Vorkasse erklären"}})
    res = client.post("/replies/topic/save", json={"topic": "order_status", "days": {"ship_days": "7"}}).json()
    assert res["ok"] and client.settings["order_deadlines"] == {"ship_days": 7, "transit_days": None}
    state = client.get("/replies").json()
    assert state["topic_rules"]["payment"] == "Vorkasse erklären" and state["order_deadlines"]["ship_days"] == 7
    client.post("/replies/topic/save", json={"topic": "payment", "rules": {}})
    assert client.settings["order_deadlines"]["ship_days"] == 7  # another topic
    client.post("/replies/topic/save", json={"topic": "order_status", "days": {}})
    assert client.settings["topic_rules"]["payment"] == ""  # cleared explicitly: Hermes merges on save
    bad = client.post("/replies/topic/save", json={"topic": "order_status", "days": {"ship_days": "bald"}}).json()
    assert bad["ok"] is False and client.settings["order_deadlines"]["ship_days"] is None


def test_signature_endpoint(client):
    res = client.post("/replies/signature/save", json={"enabled": True, "text": "Gruß", "logo": PNG, "logo_width": 100})
    sig = res.json()["signature"]
    assert sig["enabled"] and sig["logo"].startswith("data:image/png;base64,") and sig["fingerprint"]
    assert client.get("/signature").json()["signature"].items() <= sig.items()
    assert client.post("/replies/signature/save", json={"enabled": True, "text": ""}).json()["ok"] is False
    assert client.get("/signature").json()["signature"].items() <= sig.items()


def test_draft_shows_and_sends_the_same_signature(client, monkeypatch, tmp_path):
    client.post("/replies/signature/save", json={"enabled": True, "text": "Gruß", "logo": PNG})
    store = api.drafts.Store(tmp_path)
    d = store.create(to="a@example.org", subject="S", body="Hallo")
    shown = client.get(f"/draft/{d['id']}").json()["draft"]["signature"]
    sent = []
    monkeypatch.setattr(api.mailcore, "config", lambda: {"address": "shop@example.com"})
    monkeypatch.setattr(api.mailcore, "send_message", lambda cfg, msg: sent.append(msg))
    monkeypatch.setattr(api.mailcore, "save_to_sent", lambda cfg, msg: sent.append(msg) or {"ok": True})
    client.post("/replies/signature/save", json={"enabled": True, "text": "Anders"})
    refused = client.post(f"/draft/{d['id']}/send", json={"signature": shown["fingerprint"]}).json()
    assert refused["ok"] is False and not sent and store.get(d["id"])["status"] == "draft"
    shown = client.get(f"/draft/{d['id']}").json()["draft"]["signature"]
    done = client.post(f"/draft/{d['id']}/send", json={"signature": shown["fingerprint"]}).json()["draft"]
    assert done["status"] == "sent" and done["signature"] == {"text": "Anders", "logo": True}
    assert sent[0] is sent[1] and "Anders" in sent[0].get_body(("plain",)).get_content()
    client.post("/replies/signature/save", json={"enabled": False, "text": ""})
    assert client.get(f"/draft/{d['id']}").json()["draft"]["signature"]["text"] == "Anders"


def test_send_without_body_still_works(client, monkeypatch, tmp_path):
    d = api.drafts.Store(tmp_path).create(to="a@example.org", subject="S", body="Hallo")
    monkeypatch.setattr(api.mailcore, "config", lambda: {"address": "shop@example.com"})
    monkeypatch.setattr(api.mailcore, "send_message", lambda cfg, msg: None)
    monkeypatch.setattr(api.mailcore, "save_to_sent", lambda cfg, msg: {"ok": True})
    done = client.post(f"/draft/{d['id']}/send").json()["draft"]
    assert done["status"] == "sent" and done["signature"] is None


# ------------------------------------------------------------------ version 2.2

def test_custom_rules_endpoint(client):
    rule = {"name": "Geschenk", "keywords": "Geschenk, Geschenkbox", "text": "Regel", "enabled": True}
    saved = client.post("/replies/custom/save", json={"custom_rules": [rule]}).json()
    assert saved["ok"] and saved["custom_rules"][0]["keywords"] == ["geschenk", "geschenkbox"]
    assert client.get("/replies").json()["custom_rules"] == saved["custom_rules"]
    assert client.post("/replies/custom/save", json={"custom_rules": [{**rule, "text": ""}]}).json()["ok"] is False
    assert client.get("/replies").json()["custom_rules"] == saved["custom_rules"]
    assert client.post("/replies/custom/save", json={"custom_rules": []}).json()["custom_rules"] == []


def test_fetch_logo_stores_nothing_and_signature_keeps_the_address(client, monkeypatch):
    monkeypatch.setattr(api.logo, "fetch", lambda url: {"logo": PNG, "logo_url": url})
    got = client.post("/replies/signature/fetch_logo", json={"url": "https://example.com/logo.png"}).json()
    assert got["ok"] and got["logo"] == PNG and "signature" not in client.settings
    body = {"enabled": True, "text": "Gruß", "logo": got["logo"], "logo_url": got["logo_url"]}
    assert client.post("/replies/signature/save", json=body).json()["signature"]["logo_url"] == got["logo_url"]
    bad = client.post("/replies/signature/save", json={**body, "logo_url": "http://example.com/x.png"}).json()
    assert bad["ok"] is False


def test_draft_list(client):
    store = api.drafts.Store(runtime.data_dir())
    a = store.create(to="a@example.org", subject="S", body="Text [bitte prüfen: Frist]", origin="auto",
                     case_summary={"category": "payment"})
    b = store.create(to="b@example.org", subject="T", body="ok")
    store.discard(b["id"])
    rows = {r["id"]: r for r in client.get("/drafts").json()["drafts"]}
    assert rows[a["id"]]["auto"] and rows[a["id"]]["needs_check"] and rows[a["id"]]["category"] == "payment"
    assert rows[b["id"]]["status"] == "discarded" and not rows[b["id"]]["auto"]
    assert "body" not in rows[a["id"]]


def test_draft_with_open_mark_is_never_sent(client, monkeypatch):
    fake = FakeMail()
    monkeypatch.setattr(api, "mailcore", fake)
    store = api.drafts.Store(runtime.data_dir())
    d = store.create(to="a@example.org", subject="S", body="Das dauert [bitte prüfen: Tage].")
    assert client.get(f"/draft/{d['id']}").json()["draft"]["needs_check"] is True
    assert client.post(f"/draft/{d['id']}/send").json()["ok"] is False
    assert not fake.sent and store.get(d["id"])["status"] == "draft"
    client.put(f"/draft/{d['id']}", json={"body": "Das dauert 3 Tage."})
    assert client.post(f"/draft/{d['id']}/send").json()["ok"] is True


def test_automation_endpoints(client, monkeypatch):
    jobs = {}

    class Jobs:
        def get(self, job_id):
            return jobs.get(job_id)

        def ensure(self, job_id, minutes):
            jobs["j1"] = SimpleNamespace(state="scheduled", next_run_at="2026-12-25T18:00:00", ran=False)
            return "j1"

        def remove(self, job_id):
            jobs.pop(job_id, None)

        def run(self, job_id):
            jobs[job_id].ran = True

    monkeypatch.setattr(api, "HermesJobs", Jobs)
    monkeypatch.setattr(api.automation.mailcore, "position",
                        lambda folder, after: {"uidvalidity": "1", "max_uid": 50, "uids": []})
    off = client.get("/automation").json()
    assert off["ok"] and not off["enabled"] and not off["job_active"]
    assert client.post("/automation/run", json={}).json()["ok"] is False
    on = client.post("/automation/save", json={"enabled": True, "minutes": 10}).json()
    assert on["ok"] and on["job_active"] and on["minutes"] == 10 and "writer" not in client.settings
    asked = client.post("/automation/run", json={"uid": "7"}).json()
    assert asked["ok"] and asked["requested"] == ["7"] and jobs["j1"].ran
    assert client.post("/automation/save", json={"enabled": True, "minutes": 7}).json()["ok"] is False
    gone = client.post("/automation/save", json={"enabled": False, "minutes": 10}).json()
    assert gone["ok"] and not gone["enabled"] and not jobs and gone["requested"] == []


def test_model_endpoints(client, monkeypatch):
    assert client.get("/model").json() == {"ok": True, "provider": "", "model": ""}
    assert client.post("/model/save", json={"provider": "p"}).json()["ok"] is False
    assert client.post("/model/save", json={"provider": "p", "model": "m"}).json() == {"ok": True, "provider": "p", "model": "m"}
    assert client.get("/model").json()["model"] == "m" and client.settings["writer"] == {"provider": "p", "model": "m"}
    monkeypatch.setattr(api.model, "options", lambda: {"providers": [], "main": {}})
    assert client.get("/model/options").json() == {"ok": True, "providers": [], "main": {}}
    monkeypatch.setattr(api.model, "complete", lambda messages, **options: "<reply>Hallo Kim</reply>")
    api.model._tests.clear()
    assert client.get("/model/test").json() == {"ok": True, "state": "none"}
    assert client.post("/model/test", json={"language": "de"}).json()["ok"]
    for _ in range(200):
        test = client.get("/model/test").json()
        if test["state"] != "running":
            break
        time.sleep(0.02)
    assert test["state"] == "done" and test["reply"] == "Hallo Kim" and test["provider"] == "p"
    assert client.get("/drafts").json()["drafts"] == []


# ------------------------------------------------------------------ version 3.1

def _wait(client, draft_id):
    for _ in range(200):
        draft = client.get(f"/draft/{draft_id}").json()["draft"]
        if not draft["rewriting"]:
            return draft
        time.sleep(0.02)
    raise AssertionError("still writing")


def test_suggest_rewrite_and_delete_over_the_page(client, monkeypatch):
    mail = {"uid": "7", "folder": "INBOX", "message_id": "<m@example.org>", "from_addr": "chef@example.org",
            "from_name": "Chef", "subject": "Frage", "text": "Wie lange dauert es?", "date": "", "headers": {}}
    monkeypatch.setattr(api.mailcore, "read_mail", lambda uid, folder="INBOX", mark_seen=True: dict(mail))
    answers, asked = iter(["Eins", "Zwei"]), []

    def complete(messages, **kwargs):
        asked.append(messages)
        return f"<reply>{next(answers)}</reply>"
    monkeypatch.setattr(api.model, "complete", complete)
    client.settings["owner_addresses"] = ["chef@example.org"]
    first = client.post("/mail/7/suggest", json={}).json()
    draft = _wait(client, first["draft"]["id"])
    assert draft["body"] == "Eins" and draft["test"] and draft["can_rewrite"] and not draft["has_previous"]
    assert client.post("/mail/7/suggest", json={}).json()["existed"] is True and len(asked) == 1
    assert client.post(f"/draft/{draft['id']}/rewrite", json={"note": "kürzer"}).json()["ok"]
    draft = _wait(client, draft["id"])
    assert draft["body"] == "Zwei" and draft["has_previous"] and "kürzer" in asked[1][0]["content"]
    assert client.post(f"/draft/{draft['id']}/previous", json={}).json()["draft"]["body"] == "Eins"
    assert client.put(f"/draft/{draft['id']}", json={"to": "kunde@example.org"}).json()["ok"] is False
    assert client.get("/drafts").json()["drafts"][0]["test"] is True
    for bad in ({}, {"ids": []}, {"ids": "all"}, {"ids": ["../../x"]}):
        assert client.post("/drafts/delete", json=bad).json()["ok"] is False
    assert client.post("/drafts/delete", json={"ids": [draft["id"]]}).json()["deleted"] == [draft["id"]]
    assert client.get("/drafts").json()["drafts"] == []


def test_answered_mail_asks_first_and_then_writes(client, monkeypatch):
    mail = {"uid": "8", "folder": "INBOX", "message_id": "<k@example.org>", "from_addr": "kim@example.org",
            "from_name": "Kim", "subject": "Frage", "text": "Wie lange dauert es?", "date": "", "headers": {}}
    monkeypatch.setattr(api.mailcore, "read_mail", lambda uid, folder="INBOX", mark_seen=True: dict(mail))
    monkeypatch.setattr(api.model, "complete", lambda messages, **options: "<reply>Hallo</reply>")
    draft = _wait(client, client.post("/mail/8/suggest", json={}).json()["draft"]["id"])
    store = api.drafts.default_store()
    store.begin_send(draft["id"])
    store.finish_send(draft["id"])
    assert client.post("/mail/8/suggest", json={}).json() == {"ok": True, "answered": True, "sent_id": draft["id"]}
    client.post("/drafts/delete", json={"ids": [draft["id"]]})
    assert client.post("/mail/8/suggest", json={}).json() == {"ok": True, "answered": True, "sent_id": ""}
    new = client.post("/mail/8/suggest", json={"again": True}).json()["draft"]
    assert new["id"] != draft["id"] and _wait(client, new["id"])["body"] == "Hallo"
    assert client.post("/mail/8/suggest", json={"again": True}).json()["existed"] is True


def test_update_while_hermes_runs_loads_everything_anew(tmp_path):
    """Hermes loads a changed plugin_api.py again and drops only that module, not the package behind it."""
    copy = tmp_path / "plugin"
    shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(".git", "tests", "__pycache__"))
    name = "hermes_dashboard_plugin_brieftaube_update"

    def load():
        sys.modules.pop(name, None)
        spec = importlib.util.spec_from_file_location(name, copy / "dashboard" / "plugin_api.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        return module
    try:
        old = load()
        with open(copy / "rewrite.py", "a", encoding="utf-8") as f:
            f.write("\nADDED_BY_UPDATE = True\n")
        new = load()
        assert new.rewrite.ADDED_BY_UPDATE and new.rewrite.drafts is new.drafts
        assert not hasattr(old.rewrite, "ADDED_BY_UPDATE") and old.rewrite.drafts is old.drafts
    finally:
        for key in [k for k in sys.modules if k.startswith(name)]:
            del sys.modules[key]


def test_mail_privacy_leaves_the_mail_unread(client, monkeypatch):
    asked = []

    def read_mail(uid, folder="INBOX", mark_seen=True, include_html=False):
        asked.append(mark_seen)
        return {"uid": uid, "folder": folder, "subject": "Größe", "text": "Welche Größe passt?", "message_id": "<7@e>",
                "from_name": "Kim", "from_addr": "kim@example.com", "headers": {}, "attachments": []}
    monkeypatch.setattr(api.mailcore, "read_mail", read_mail)
    info = client.get("/mail/7/privacy").json()
    assert info["ok"] and asked == [False]
    assert info["sorting"]["primary"] == "size_fit" and info["log"]["calls"] == []
    assert "kim@example.com" not in info["data"] and info["shop"]["method"] == "unavailable"


def test_topic_endpoint(client):
    form = {"topic": "payment", "name": " Rund ums  Geld ", "rules": {"payment": "Text", "size_fit": "fremd"},
            "words": "Skonto, Anzahlung", "ignored": ["raten", "gibt es nicht"]}
    saved = client.post("/replies/topic/save", json=form).json()
    assert saved["ok"] and saved["keywords"]["payment"] == ["skonto", "anzahlung"]
    assert saved["ignored_words"]["payment"] == ["raten"] and saved["topic_names"] == {"payment": "Rund ums Geld"}
    assert saved["topic_rules"]["payment"] == "Text" and saved["topic_rules"]["size_fit"] == ""
    assert client.get("/replies").json() == saved
    assert "paypal" in [w["text"] for w in saved["builtin_words"]["payment"]]
    # One wrong field: nothing of this topic is saved.
    assert client.post("/replies/topic/save", json={**form, "rules": {"payment": "Neu"}, "words": "ab"}).json()["ok"] is False
    assert client.post("/replies/topic/save", json={"topic": "fremd"}).json()["ok"] is False
    assert client.get("/replies").json() == saved
    # Saving another topic leaves this one alone.
    client.post("/replies/topic/save", json={"topic": "not_customer", "words": "@lieferant.de", "ignored": ["news"]})
    state = client.get("/replies").json()
    assert state["keywords"] == {**saved["keywords"], "not_customer_senders": ["@lieferant.de"]}
    assert state["ignored_words"]["payment"] == ["raten"] and state["ignored_words"]["not_customer_senders"] == ["news"]
    assert client.get("/drafts").json()["topic_names"] == {"payment": "Rund ums Geld"}


def test_assigning_an_order_passes_only_numbers(client, monkeypatch):
    seen = []
    monkeypatch.setattr(api.rewrite, "start", lambda draft_id, note, **kw: seen.append(kw["confirm"]) or _draft(api.drafts.default_store()))
    for body in ({"confirm_orders": ["#1234"]}, {"confirm_orders": "#1234"}, {}):
        assert client.post("/draft/abc/rewrite", json=body).json()["ok"]
    assert seen == [["#1234"], [], []]
