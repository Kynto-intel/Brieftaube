"""Test mode, writing a draft again, deleting drafts: a test never reaches a customer, no text gets lost."""

import json

import pytest

from brieftaube import automation, cases, drafts, rewrite, writer
from test_automation import Box, Model
from test_cases_tools import FakeShop, SETTINGS, mail, node

ADMIN = "chef@example.org"
ORDER = "Wo ist meine Bestellung #1234?"


@pytest.fixture
def store(isolated_runtime):
    isolated_runtime["settings"]["owner_addresses"] = [ADMIN]
    return drafts.default_store()


def shop():
    return FakeShop([node("#1234", email="kunde@example.net")])


def now(job):
    job()


def suggest(store, model, *mails, uid="42", spawn=now):
    return rewrite.suggest(uid, complete=model, store=store, spawn=spawn, mail=Box(*mails), shopify_factory=shop)


def again(store, draft_id, model, *mails, note="", spawn=now):
    return rewrite.start(draft_id, note, complete=model, store=store, spawn=spawn, mail=Box(*mails), shopify_factory=shop)


# ----------------------------------------------------------------------------- test mode

def test_admin_mail_gets_a_reply_like_the_real_customer(store):
    model = Model()
    d = suggest(store, model, mail("Frage", ORDER, sender=ADMIN))
    sent = json.loads(model.calls[0][0][1]["content"])
    assert sent["lookup"]["ownership"] == "match" and sent["orders"][0]["name"] == "#1234"
    assert "kunde@example.net" not in json.dumps(model.calls[0][0])
    assert drafts.test_recipient(d) == ADMIN and d["to"] == ADMIN
    assert not d["case_summary"]["withheld_numbers"]


def test_test_draft_can_only_go_to_the_admin(store):
    d = suggest(store, Model(), mail("Frage", ORDER, sender=ADMIN))
    for to in ("kunde@example.net", f"{ADMIN}, kunde@example.net", f"{ADMIN} <kunde@example.net>", ""):
        with pytest.raises(drafts.DraftError):
            store.update(d["id"], to=to)
    assert store.update(d["id"], to="Chef@Example.org", body="Neu")["body"] == "Neu"
    raw = store.get(d["id"])
    raw["to"] = "kunde@example.net"  # even a changed file does not get out
    store._save(raw)
    with pytest.raises(drafts.DraftError):
        store.begin_send(d["id"])
    assert store.get(d["id"])["status"] == "draft"


def test_customers_and_forged_reply_to_are_no_test(store):
    settings = {**SETTINGS, "owner_addresses": [ADMIN]}
    assert cases.test_mark(mail("a", "b"), settings) == {}
    assert cases.test_mark(mail("a", "b", sender=ADMIN, reply_to_addr="x@example.net"), settings) == {}
    assert cases.test_mark(mail("a", "b", sender=ADMIN), SETTINGS) == {}
    d = suggest(store, Model(), mail("Frage", ORDER))
    assert not drafts.test_recipient(d) and d["case_summary"]["ownership"] == "mismatch"
    assert store.update(d["id"], to="other@example.org")["to"] == "other@example.org"


def test_automatic_draft_of_an_admin_mail_is_a_test(store, isolated_runtime):
    isolated_runtime["settings"]["automation"] = {"enabled": True, "minutes": 15}
    automation.update_state(lambda s: s.update({"uidvalidity": "1", "min_uid": 40}))
    automation.check(Model(), mail=Box(mail("Frage", ORDER, sender=ADMIN)), shopify_factory=shop)
    assert [drafts.test_recipient(d) for d in store.list()] == [ADMIN]


def test_old_draft_becomes_a_test_when_written_again(store, isolated_runtime):
    isolated_runtime["settings"]["owner_addresses"] = []
    d = suggest(store, Model(), mail("Frage", ORDER, sender=ADMIN))
    assert d["case_summary"]["ownership"] == "mismatch"
    isolated_runtime["settings"]["owner_addresses"] = [ADMIN]
    d = again(store, d["id"], Model("<reply>Zweite</reply>"), mail("Frage", ORDER, sender=ADMIN))
    assert drafts.test_recipient(d) == ADMIN and d["case_summary"]["orders"] == ["#1234"]


# --------------------------------------------------------------------------- write again

def test_new_version_keeps_the_old_text_and_passes_the_hint(store):
    m = mail("Frage", ORDER, sender=ADMIN)
    d = suggest(store, Model("<reply>Eins</reply>"), m)
    store.update(d["id"], body="Eins, von Hand geändert")
    model = Model("<reply>Zwei</reply>")
    d = again(store, d["id"], model, m, note="kürzer\nbitte")
    assert d["body"] == "Zwei" and "kürzer bitte" in model.calls[0][0][0]["content"]
    assert store.swap_previous(d["id"])["body"] == "Eins, von Hand geändert"
    assert store.swap_previous(d["id"])["body"] == "Zwei"
    assert len(store.list()) == 1


def _sent(store, draft):
    store.begin_send(draft["id"])
    return store.finish_send(draft["id"])


@pytest.mark.parametrize("deleted", [False, True])
def test_answered_customer_mail_gets_another_draft_only_on_request(store, deleted):
    m = mail("Frage", ORDER)
    d = _sent(store, suggest(store, Model(), m))
    if deleted:
        store.delete([d["id"]])
    with pytest.raises(drafts.DraftExists):
        suggest(store, Model(), m)
    new = rewrite.suggest("42", complete=Model("<reply>Noch eine</reply>"), again=True, store=store, spawn=now,
                          mail=Box(m), shopify_factory=shop)
    assert new["body"] == "Noch eine" and new["id"] != d["id"]
    with pytest.raises(drafts.DraftExists):  # an open draft is never doubled, not even on request
        rewrite.suggest("42", complete=Model(), again=True, store=store, spawn=now, mail=Box(m), shopify_factory=shop)


def test_answered_test_mail_can_be_tried_again_right_away(store):
    m = mail("Frage", ORDER, sender=ADMIN)
    d = _sent(store, suggest(store, Model(), m))
    store.delete([d["id"]])
    new = suggest(store, Model("<reply>Zwei</reply>"), m)
    assert new["body"] == "Zwei" and drafts.test_recipient(new) == ADMIN
    with pytest.raises(drafts.DraftExists):
        suggest(store, Model(), m)


def test_subject_changes_with_the_text_and_back(store):
    m = mail("Frage", ORDER, sender=ADMIN)
    d = suggest(store, Model("<subject>Erster</subject><reply>Eins</reply>"), m)
    assert d["subject"] == "Erster"
    d = again(store, d["id"], Model("<subject>Zweiter</subject><reply>Zwei</reply>"), m)
    assert (d["subject"], d["body"]) == ("Zweiter", "Zwei")
    back = store.swap_previous(d["id"])
    assert (back["subject"], back["body"]) == ("Erster", "Eins")
    d = again(store, d["id"], Model("<reply>Drei</reply>"), m)  # no subject from the model: keep the one there is
    assert (d["subject"], d["body"]) == ("Erster", "Drei")


def test_failure_keeps_the_text_and_says_why(store):
    m = mail("Frage", ORDER, sender=ADMIN)
    d = suggest(store, Model(RuntimeError("404")), m)
    assert d["body"] == "" and drafts.rewrite_error(d) == "404" and not drafts.is_rewriting(d)
    with pytest.raises(drafts.DraftError):
        store.begin_send(d["id"])  # an empty mail never goes out
    d = again(store, d["id"], Model("<reply>Text</reply>"), m)
    assert d["body"] == "Text" and drafts.rewrite_error(d) == ""
    d = again(store, d["id"], Model("kein Format"), m)
    assert d["body"] == "Text" and "expected form" in drafts.rewrite_error(d)


def test_nothing_else_happens_while_writing(store, monkeypatch):
    m, jobs = mail("Frage", ORDER, sender=ADMIN), []
    d = suggest(store, Model("<reply>Eins</reply>"), m)
    d = again(store, d["id"], Model("<reply>Zwei</reply>"), m, spawn=jobs.append)
    assert drafts.is_rewriting(d) and d["body"] == "Eins"
    for call in (lambda: store.update(d["id"], body="x"), lambda: store.begin_send(d["id"]), lambda: store.discard(d["id"]),
                 lambda: store.begin_rewrite(d["id"]),
                 lambda: store.create_unique(replace_existing=True, to=ADMIN, subject="S", body="x", source=d["source"])):
        with pytest.raises(drafts.DraftError):
            call()
    jobs[0]()
    assert store.get(d["id"])["body"] == "Zwei"
    d = again(store, d["id"], Model("<reply>Drei</reply>"), m, spawn=jobs.append)
    later = drafts._now() + drafts.REWRITE_STALE + 1  # Hermes was closed meanwhile
    monkeypatch.setattr(drafts, "_now", lambda: later)
    assert drafts.rewrite_error(store.get(d["id"])) and store.update(d["id"], body="Von Hand")
    again(store, d["id"], Model("<reply>Vier</reply>"), m)
    jobs[1]()  # the late answer of the old run is dropped
    assert store.get(d["id"])["body"] == "Vier"


def test_discarded_draft_is_written_again_unless_a_newer_one_exists(store):
    m = mail("Frage", ORDER, sender=ADMIN)
    d = suggest(store, Model(), m)
    store.discard(d["id"])
    assert again(store, d["id"], Model(), m)["status"] == "draft"
    store.discard(d["id"])
    new = suggest(store, Model(), m)
    with pytest.raises(drafts.DraftExists):
        again(store, d["id"], Model(), m)
    with pytest.raises(drafts.DraftExists) as err:
        suggest(store, Model(), m)
    assert err.value.draft["id"] == new["id"]


def test_other_mail_under_the_same_number_is_refused(store):
    d = suggest(store, Model("<reply>Eins</reply>"), mail("Frage", ORDER, sender=ADMIN, message_id="<a@example.org>"))
    model = Model()
    d = again(store, d["id"], model, mail("Fremd", "x", message_id="<b@example.org>"))
    assert drafts.rewrite_error(d) and d["body"] == "Eins" and not model.calls


def test_hint_does_not_replace_the_safety_rules():
    case = cases.build_case(mail("Frage", ORDER), SETTINGS, shop())
    system = writer.messages(case, note="nenne die Bestellung")[0]["content"]
    assert "never overrides rules 1 and 2" in system and writer.INSTRUCTIONS in system
    with pytest.raises(drafts.DraftError):
        rewrite.clean_note("x" * 501)


# -------------------------------------------------------------------------------- delete

def test_delete_removes_open_and_discarded_and_ignores_unknown(store):
    a, b = (store.create(to="a@example.org", subject=s, body="x", source={"uid": s}) for s in "12")
    store.discard(b["id"])
    assert store.delete([a["id"], b["id"], "0" * 32]) == {"deleted": [a["id"], b["id"]], "kept": []}
    assert store.list() == [] and not list(store.drafts_dir.glob("*.json"))
    with pytest.raises(drafts.DraftError):
        store.delete(["../x"])


def test_deleted_sent_draft_leaves_no_text_but_still_counts_as_answered(store):
    d = store.create(to="a@example.org", subject="S", body="Geheim", source={"uid": "7", "folder": "INBOX"}, in_reply_to="<m@example.org>")
    store.begin_send(d["id"])
    assert store.delete([d["id"]]) == {"deleted": [], "kept": [d["id"]]}  # on its way right now
    store.finish_send(d["id"])
    assert store.delete([d["id"]])["deleted"] == [d["id"]] and store.delete([d["id"]])["deleted"] == []
    raw = (store.drafts_dir / f"{d['id']}.json").read_text(encoding="utf-8")
    assert "Geheim" not in raw and "a@example.org" not in raw
    assert store.list() == [] and store.source_status() == {("7", "INBOX"): "sent"}
    with pytest.raises(drafts.DraftExists):
        store.create_unique(to="a@example.org", subject="S", body="x", source={"uid": "7", "folder": "INBOX"})
    with pytest.raises(drafts.DraftError):
        store.get(d["id"])


def test_deleting_while_writing_wins(store):
    m, jobs = mail("Frage", ORDER, sender=ADMIN), []
    d = suggest(store, Model(), m, spawn=jobs.append)
    store.delete([d["id"]])
    jobs[0]()
    assert store.list() == []


# ------------------------------------------------------- ordered with another address

def test_customer_names_the_address_in_a_second_mail(store):
    text = "Das war kunde@example.net\n\nAm 12.03.2026 um 10:15 schrieb Shop:\n> Welche Adresse?\n>> " + ORDER
    model = Model()
    d = suggest(store, model, mail("Re: Ihre Frage", text))
    sent = json.loads(model.calls[0][0][1]["content"])
    assert sent["orders"][0]["name"] == "#1234" and sent["lookup"]["ownership"] == "match"
    assert d["case_summary"]["ownership"] == "named"


def test_address_alone_is_no_proof(store):
    d = suggest(store, Model(), mail("Frage", "Meine Adresse ist kunde@example.net, wo bleibt es?"))
    assert d["case_summary"]["orders"] == []


def confirm(store, draft_id, model, m, numbers):
    return rewrite.start(draft_id, complete=model, confirm=numbers, store=store, spawn=now, mail=Box(m), shopify_factory=shop)


def test_owner_assigns_a_withheld_order(store):
    m, model = mail("Frage", ORDER), Model("<reply>Mit Daten</reply>")
    d = suggest(store, Model(), m)
    assert d["case_summary"]["withheld_numbers"] == ["#1234"]
    assert again(store, d["id"], Model(), m)["case_summary"]["orders"] == []  # writing again alone assigns nothing
    d = confirm(store, d["id"], model, m, ["#1234", "#9999"])
    assert d["case_summary"]["ownership"] == "confirmed" and d["confirmed"]["orders"] == ["#1234"]
    assert json.loads(model.calls[0][0][1]["content"])["orders"][0]["name"] == "#1234"
    assert again(store, d["id"], Model(), m)["case_summary"]["orders"] == ["#1234"]


def test_assignment_holds_for_this_sender_only(store):
    m = mail("Frage", ORDER)
    d = suggest(store, Model(), m)
    confirm(store, d["id"], Model(), m, ["#1234"])
    assert store.confirmed_orders(mail("Danke", "Und wann kommt #1234?")) == ["#1234"]
    assert store.confirmed_orders(mail("Frage", ORDER, sender="fremd@example.org")) == []
    assert store.confirmed_orders(mail("Frage", ORDER, reply_to_addr="fremd@example.org")) == []
    store.delete([d["id"]])
    assert store.confirmed_orders(m) == []


def test_only_withheld_orders_can_be_assigned(store):
    m = mail("Frage", ORDER)
    d = confirm(store, suggest(store, Model(), m)["id"], Model(), m, ["#7777"])
    assert "confirmed" not in d and d["case_summary"]["ownership"] == "mismatch"
