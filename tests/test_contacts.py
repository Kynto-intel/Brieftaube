"""Customer files: who counts as a customer, which mails belong together, what is stored and when it is gone."""

import json
import time

import pytest

from brieftaube import contacts, drafts, mailcore, prepare, privacy, rewrite, runtime, writer
from test_automation import Model
from test_cases_tools import FakeShop, mail, node

DAY = contacts.DAY
NOW = time.time()


def as_raw(m):
    """The mail as a server would hand it out."""
    from email.message import EmailMessage
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = f"{m['from_name']} <{m['from_addr']}>", m["to"], m["subject"]
    if m["reply_to_addr"] != m["from_addr"]:
        msg["Reply-To"] = m["reply_to_addr"]
    for header, key in (("Message-ID", "message_id"), ("In-Reply-To", "in_reply_to"), ("References", "references")):
        if m[key]:
            msg[header] = m[key]
    msg.set_content(m["text"])
    for a in m["attachments"]:
        main, sub = a["type"].split("/")
        msg.add_attachment(a.get("data", b"12345"), maintype=main, subtype=sub, filename=a["name"])
    return msg.as_bytes()


class Mailbox:
    """Inbox, trash and Sent folder with the functions the files need. Knows no way to write."""

    parse_message = staticmethod(mailcore.parse_message)
    picture = staticmethod(mailcore.picture)

    def __init__(self):
        self.folders = {"inbox": [], "trash": [], "sent": []}
        self.loaded = 0
        self.validity = "1"
        self.gone = set()

    def config(self):
        return {"address": "shop@example.com"}

    def add(self, text, subject="Frage", sender="kim@example.org", days=1.0, role="inbox", to=(), **extra):
        rows = self.folders[role]
        uid = str(len(rows) + 1)
        m = mail(subject, text, sender=sender, uid=uid, folder={"inbox": "INBOX", "trash": "Trash", "sent": "Sent"}[role],
                 message_id=f"<{role}{uid}@example.org>", references="", from_name="Kim Test")
        m.update(ts=NOW - days * DAY, to_addrs=list(to), **extra)
        rows.append(m)
        return m

    def reply(self, text, to="kim@example.org", **extra):
        return self.add(text, sender="shop@example.com", role="sent", to=[to], **extra)

    def headers_after(self, role, after_uid=0, uidvalidity="", days=365, limit=50, address=""):
        start = int(after_uid) if uidvalidity == self.validity else 0
        rows = [m for m in self.folders[role] if int(m["uid"]) > start and m["ts"] > time.time() - days * DAY
                and (not address or address in (m["from_addr"].casefold(), *m["to_addrs"]))]
        page = [{**m, "text": "", "attachments": []} for m in rows[:limit]]
        return {"folder": "x", "uidvalidity": self.validity, "more": len(rows) > limit, "mails": page,
                "max_uid": int(page[-1]["uid"]) if page else start}

    def read_known(self, items):
        everything = {m["message_id"]: m for rows in self.folders.values() for m in rows}
        self.loaded += len(items)
        found = [None if i["message_id"] in self.gone else everything.get(i["message_id"]) for i in items]
        return [m and {**m, "raw": as_raw(m)} for m in found]

    def empty(self):
        """The shop owner deletes everything, also from the trash."""
        for rows in self.folders.values():
            self.gone.update(m["message_id"] for m in rows)
            rows.clear()


@pytest.fixture
def box(isolated_runtime, monkeypatch):
    box = Mailbox()
    contacts._update_state(lambda s: s.update(started="now"))
    monkeypatch.setattr(contacts, "mailcore", box)
    return box


KIM = node("#1234", email="kim@example.org")


def read(box, shop=None):
    shop = shop or FakeShop([KIM, node("#1201", email="toni@example.org")])
    contacts.sync(box, lambda: shop)
    assert contacts.read_state()["last"]["error"] == ""
    return contacts.overview()["contacts"]


def one(box, shop=None):
    row, = read(box, shop)
    return contacts.details(row["id"])


# ------------------------------------------------------------------------------ who is in

def test_nothing_is_created_before_the_owner_starts_it(isolated_runtime, monkeypatch):
    box = Mailbox()
    box.add("Wo ist meine Bestellung #1234?")
    contacts.sync(box, lambda: None)
    contacts.refresh()
    assert not (isolated_runtime["data"] / "contacts").exists() or contacts.overview()["contacts"] == []
    with pytest.raises(contacts.ContactError):
        contacts.start_sync()
    jobs = []
    monkeypatch.setattr(contacts, "_shopify", lambda: None)
    with pytest.raises(contacts.ContactError, match="Shopify"):
        contacts.start_sync(first=True, spawn=jobs.append)
    assert not contacts.started() and jobs == []
    monkeypatch.setattr(contacts, "_shopify", FakeShop)
    state = contacts.start_sync(first=True, spawn=jobs.append)
    assert state["started"] and state["running"] and len(jobs) == 1


def test_two_mails_about_one_order_are_one_customer_with_one_case(box):
    box.add("Wo ist meine Bestellung #1234?", days=5)
    box.add("Bestellung #1234 ist noch nicht da", days=2, sender="Kim@Example.org")
    found = one(box)
    assert found["received"] == 2 and found["cases"] == 1
    assert found["case_list"][0]["orders"] == ["#1234"] and found["topic"] == "order_status" and found["status"] == "open"


def test_newsletters_and_own_mails_are_left_out(box):
    box.add("Wo ist meine Bestellung?", sender="news@example.net", headers={"list_id": "<x>"})
    box.add("Wo ist meine Bestellung?", sender="noreply@example.net")
    box.add("Wo ist meine Bestellung?", sender="shop@example.com")
    assert read(box) == []


def test_mails_from_a_test_address_are_shown_and_marked(box, isolated_runtime, monkeypatch):
    isolated_runtime["settings"]["owner_addresses"] = ["Chef@example.org"]
    box.add("Hallo", sender="chef@example.org", days=1)
    box.add("Hallo", sender="kim@example.org", days=1)
    box.add("Hallo", sender="fremd@example.net", days=1)
    assert {r["address"]: r["test"] for r in read(box)} == {"chef@example.org": True, "kim@example.org": False}
    monkeypatch.setattr(time, "time", lambda: NOW + 40 * DAY)
    assert len(contacts.overview()["contacts"]) == 2


def nothing_stored(isolated_runtime):
    root = isolated_runtime["data"] / "contacts"
    return [p for p in root.rglob("*") if p.is_file() and p.suffix in (".json", ".eml")] == [root / "state.json"]


@pytest.mark.parametrize("text", ["Wo ist meine Bestellung?", "Your payment is due", "Ich möchte mit euch zusammenarbeiten",
                                  "Wo ist Bestellung #9999?"])
def test_nothing_is_stored_about_somebody_without_an_order(box, isolated_runtime, text):
    box.add(text, sender="sales@example.net")
    box.reply("Nein danke", to="sales@example.net", days=0.5)
    assert read(box) == [] and nothing_stored(isolated_runtime)
    assert "sales" not in (isolated_runtime["data"] / "contacts" / "state.json").read_text(encoding="utf-8")


def test_a_real_order_number_makes_a_customer(box):
    box.add("Wo ist Bestellung #1234?", sender="andere@example.org")
    shop = FakeShop([KIM])
    found = one(box, shop)
    got = contacts.orders_of(found["id"], lambda: shop)
    assert got["orders"] == [] and got["withheld"] == ["#1234"]  # the data stay hidden all the same


def test_earlier_mails_are_added_when_somebody_becomes_a_customer(box):
    first = box.add("Welche Größe brauche ich?", days=5)
    box.reply("XL", days=4, in_reply_to=first["message_id"])
    box.add("Welche Größe brauche ich?", sender="fremd@example.net", days=4)
    assert read(box, FakeShop([])) == []
    box.add("Danke, habe bestellt.", days=1, in_reply_to="<sent1@example.org>")
    found = one(box, FakeShop([KIM]))
    assert found["received"] == 2 and [c["mails"] for c in found["case_list"]] == [3]
    contacts.delete(found["id"])
    box.add("Hallo, noch etwas", days=0.5)
    assert one(box, FakeShop([KIM]))["received"] == 1  # deleted mails are not fetched again


def test_nobody_is_lost_or_added_while_shopify_is_down(box, isolated_runtime):
    box.add("Wo ist meine Bestellung?")

    class Down:
        def find_orders(self, query, first):
            raise RuntimeError("offline")
    for shop in (Down(), None):
        contacts.sync(box, lambda: shop)
        assert "Shopify" in contacts.read_state()["last"]["error"] and nothing_stored(isolated_runtime)
    assert len(read(box)) == 1  # the mail is looked at again


def test_every_address_is_looked_up_once_per_run(box):
    for i in range(5):
        box.add("Buy our boxes", sender="sales@example.net", days=5 - i)
    shop = FakeShop([])
    read(box, shop)
    assert len(shop.queries) == 1
    read(box, shop)
    assert len(shop.queries) == 1  # and not again without a new mail


def test_contact_form_belongs_to_the_person_and_shopify_is_nobody(box):
    box.add("Zahlungseinstellungen geändert", sender="mailer@shopify.com")
    box.add("Handlungsbedarf", sender="support@account.mystoreshopify.com")
    box.add("Wo ist meine Bestellung?", sender="mailer@shopify.com", reply_to_addr="kim@example.org", from_name="Shop (Shopify)")
    box.add("Hallo", sender="mailer@shopify.com", reply_to_addr="shop@example.com")
    found = one(box, FakeShop([node("#1234", email="kim@example.org")]))
    assert (found["address"], found["name"]) == ("kim@example.org", "")


def test_an_older_list_keeps_only_customers(box, isolated_runtime):
    box.add("Wo ist meine Bestellung?")
    kim = contacts._load(one(box)["id"])
    contacts.save(kim["id"], {"case": kim["cases"][0]["id"], "note": "bleibt"})
    kim = contacts._load(kim["id"])
    for address in ("mailer@shopify.com", "sales@example.net", "kim@example.org"):
        old = {**kim, "id": contacts.contact_id(address), "address": address, "kind": "", "has_order": False, "checked_ts": 5}
        drafts.write_json(contacts._path(old["id"]), old)
        contacts._keep(old, "<x@example.org>", b"x")
    contacts._update_state(lambda s: s.update(layout=4))
    rows = read(box)
    assert [(r["address"], r["received"]) for r in rows] == [("kim@example.org", 1)]
    assert contacts.details(kim["id"])["case_list"][0]["note"] == "bleibt" and "kind" not in contacts._load(kim["id"])
    assert {p.parent.name for p in copies(isolated_runtime)} == {kim["id"]}


# --------------------------------------------------------------------------------- cases

def test_thread_and_topic_decide_about_the_case(box):
    first = box.add("Da ist ein Loch im Shirt.", days=60)
    box.reply("Schick uns bitte Fotos.", days=59, in_reply_to=first["message_id"])
    box.add("Hier die Fotos.", subject="ganz anderer Betreff", days=30, references="<sent1@example.org>",
            in_reply_to=first["message_id"])
    box.add("Welche Größe brauche ich bei 1,85 m?", days=29)
    found = one(box)
    assert [(c["topic"], c["mails"]) for c in found["case_list"]] == [("size_fit", 1), ("damaged_wrong", 3)]


def test_same_topic_much_later_is_a_new_case(box):
    box.add("Welche Größe brauche ich?", days=100)
    box.add("Welche Größe brauche ich?", days=95)
    box.add("Welche Größe brauche ich?", days=10)
    assert [c["mails"] for c in one(box)["case_list"]] == [1, 2]


def test_two_orders_are_two_cases(box):
    box.add("Wo ist Bestellung #1234?", days=3)
    box.add("Wo ist Bestellung #1299?", days=2)
    assert [c["orders"] for c in one(box)["case_list"]] == [["#1299"], ["#1234"]]


def test_status_follows_the_mails_and_done_only_the_owner(box):
    m = box.add("Wo ist Bestellung #1234?", days=3)
    assert one(box)["status"] == "open"
    box.reply("Ist unterwegs.", days=2, in_reply_to=m["message_id"])
    found = one(box)
    assert found["status"] == "waiting" and found["received"] == 1 and found["case_list"][0]["mails"] == 2
    case = found["case_list"][0]["id"]
    assert contacts.save(found["id"], {"case": case, "status": "done", "outcome": "angekommen"})["status"] == "done"
    assert one(box)["status"] == "done"
    late = box.add("Doch nicht da!", days=0, in_reply_to=m["message_id"])
    late["ts"] = time.time() + 5
    found = one(box)
    assert found["status"] == "open" and found["cases"] == 1 and found["case_list"][0]["outcome"] == "angekommen"


def test_reply_to_a_stranger_creates_nobody(box):
    box.reply("Hallo!", to="niemand@example.net")
    assert read(box) == []


def test_owner_topic_is_never_overwritten(box):
    box.add("Hallo, eine Frage.", days=3)
    found = one(box)
    contacts.save(found["id"], {"case": found["case_list"][0]["id"], "topic": "other"})
    contacts.save(found["id"], {"case": found["case_list"][0]["id"], "topic": "payment"})
    box.add("Da ist ein Loch im Shirt", days=2, in_reply_to="<inbox1@example.org>")
    assert one(box)["topic"] == "payment"


@pytest.mark.parametrize("payload", [{"case": "x"}, {"status": "x"}, {"topic": "not_customer"}, {"note": "x" * 2001}])
def test_bad_input_is_refused(box, payload):
    box.add("Wo ist Bestellung #1234?")
    found = one(box)
    body = payload if "case" in payload else {"case": found["case_list"][0]["id"], **payload}
    with pytest.raises(ValueError):
        contacts.save(found["id"], body)
    for bad in ("../state", "..\\state", "", None):
        with pytest.raises(contacts.ContactError):
            contacts.save(bad, {"case": "x"})
        with pytest.raises(contacts.ContactError):
            contacts.delete(bad)


# ------------------------------------------------------------------- reading the mailbox

def test_every_mail_counts_once(box):
    for i in range(120):
        box.add("Wo ist Bestellung #1234?", days=100 - i / 2)
    assert one(box)["received"] == 120
    box.validity = "2"  # the server renumbered the folder: everything is read again
    assert one(box)["received"] == 120


def test_an_error_is_reported_and_the_next_run_goes_on(box, monkeypatch):
    box.add("Wo ist Bestellung #1234?")
    works = box.read_known
    monkeypatch.setattr(box, "read_known", lambda items: (_ for _ in ()).throw(RuntimeError("offline")))
    contacts.sync(box, lambda: None)
    assert contacts.overview()["last"]["error"] == "offline" and contacts.overview()["contacts"] == []
    monkeypatch.setattr(box, "read_known", works)
    assert len(read(box)) == 1


def test_only_one_run_at_a_time(box):
    with drafts.file_lock(contacts._root() / ".sync.lock"):
        assert contacts.running()
        with pytest.raises(drafts.LockBusy):
            contacts.sync(box, lambda: None)
        contacts.refresh()  # never in the way of a reply
    assert not contacts.running()


# ----------------------------------------------------------------------- stored and deleted

def copies(isolated_runtime):
    return list((isolated_runtime["data"] / "contacts").rglob("*.eml"))


def test_mails_deleted_in_the_mailbox_stay_in_the_file(box):
    photo = [{"name": "loch.png", "type": "image/png", "size": 0, "data": PNG}]
    m = box.add("Da ist ein Loch im Shirt.", subject="Loch", days=3, attachments=photo)
    box.reply("Schick uns bitte Fotos.", days=2, in_reply_to=m["message_id"])
    found = one(box)
    box.empty()
    box.loaded = 0
    assert one(box)["received"] == 1
    shown = contacts.mails_of(found["id"], box)["mails"]
    assert [(m["missing"], m["dir"], m["text"].strip()) for m in shown] == [
        (False, "in", "Da ist ein Loch im Shirt."), (False, "out", "Schick uns bitte Fotos.")]
    assert contacts.picture(found["id"], shown[0]["id"], 0, box)["image"].startswith("data:image/png;base64,")
    assert box.loaded == 0  # the mailbox is not even asked
    for bad in ("../x", "", "0" * 32):
        with pytest.raises(contacts.ContactError):
            contacts.picture(found["id"], bad, 0, box)


def test_a_mail_that_is_already_in_the_trash_is_read_too(box):
    box.add("Wo ist meine Bestellung #1234?", role="trash", days=5)
    box.reply("Ist unterwegs.", days=4)
    found = one(box)
    assert found["received"] == 1 and found["status"] == "waiting"
    contacts.delete(found["id"])
    box.validity = "2"
    assert read(box) == []  # a deleted file does not come back out of the trash


def test_moving_a_mail_to_the_trash_does_not_count_it_twice(box):
    m = box.add("Wo ist meine Bestellung #1234?")
    assert one(box)["received"] == 1
    box.folders["inbox"].remove(m)
    box.folders["trash"].append({**m, "folder": "Trash"})
    assert one(box)["received"] == 1


def test_lists_from_before_the_copies_are_read_again(box, isolated_runtime):
    box.add("Wo ist meine Bestellung #1234?")
    read(box)
    for path in copies(isolated_runtime):
        path.unlink()
    contacts._update_state(lambda s: s.pop("layout"))
    assert one(box)["received"] == 1 and len(copies(isolated_runtime)) == 1


def test_copies_are_deleted_with_the_file(box, isolated_runtime, monkeypatch):
    box.add("Wo ist Bestellung #1234?", days=300)
    box.add("Welche Größe brauche ich?", days=100)
    box.add("Wo ist meine Bestellung?", sender="toni@example.org", days=10)
    rows = read(box)
    assert len(copies(isolated_runtime)) == 3
    contacts.delete(next(r["id"] for r in rows if r["address"].startswith("toni")))
    assert len(copies(isolated_runtime)) == 2
    monkeypatch.setattr(time, "time", lambda: NOW + 70 * DAY)
    contacts.overview()
    assert len(copies(isolated_runtime)) == 1  # only the case that is still there
    monkeypatch.setattr(time, "time", lambda: NOW + 270 * DAY)
    contacts.overview()
    assert copies(isolated_runtime) == []


def test_copies_left_behind_are_swept(box, isolated_runtime):
    box.add("Wo ist Bestellung #1234?")
    found = one(box)
    contacts._path(found["id"]).unlink()  # as if the program had stopped halfway
    contacts.overview()
    assert copies(isolated_runtime) == []


def test_a_draft_still_finds_its_deleted_mail(box, isolated_runtime):
    m = box.add("Ich möchte #1234 stornieren.")
    read(box)
    box.empty()
    draft = {"in_reply_to": m["message_id"], "to": "kim@example.org", "source": {"uid": "1", "folder": "INBOX"}}
    kept = contacts.kept(draft)
    assert kept["text"].strip() == "Ich möchte #1234 stornieren." and (kept["uid"], kept["folder"]) == ("1", "INBOX")
    assert contacts.kept({**draft, "to": "fremd@example.net"}) is None
    assert contacts.kept({**draft, "in_reply_to": ""}) is None


def test_a_draft_of_a_deleted_mail_can_be_written_again(box, isolated_runtime):
    m, store = box.add("Ich möchte #1234 stornieren."), drafts.default_store()
    read(box)
    box.empty()

    class Gone:
        def read_mail(self, **kwargs):
            raise RuntimeError("not found")
    draft = store.create_unique(to="kim@example.org", subject="Re", body="alt", in_reply_to=m["message_id"],
                                source={"uid": "1", "folder": "INBOX"})
    draft = rewrite.start(draft["id"], complete=Model(), store=store, spawn=lambda job: job(), mail=Gone(),
                          shopify_factory=lambda: FakeShop([node("#1234")]))
    assert draft["body"] == "Hallo, danke für deine Mail." and not drafts.rewrite_error(draft)


def test_no_text_no_subject_and_no_order_data_are_in_the_list(box, isolated_runtime):
    box.add("Geheimer Text zu Bestellung #1234", subject="Geheimer Betreff",
            attachments=[{"name": "geheim.jpg", "type": "image/jpeg", "size": 5}])
    read(box, FakeShop([node("#1234", email="kim@example.org")]))
    raw = "".join(p.read_text(encoding="utf-8") for p in (isolated_runtime["data"] / "contacts").glob("*.json"))
    assert "kim@example.org" in raw and "geheim" not in raw.lower() and "39.90" not in raw


def test_files_are_deleted_12_months_after_the_last_mail(box, monkeypatch):
    box.add("Wo ist Bestellung #1234?", days=300)
    box.add("Welche Größe brauche ich?", days=100)
    found = one(box)
    assert found["cases"] == 2
    monkeypatch.setattr(time, "time", lambda: NOW + 70 * DAY)
    assert contacts.overview()["contacts"][0]["cases"] == 1  # the old case is gone, the customer still there
    monkeypatch.setattr(time, "time", lambda: NOW + 270 * DAY)
    assert contacts.overview()["contacts"] == []
    assert read(box) == []


def test_deleted_file_does_not_come_back_but_new_mails_count(box, isolated_runtime):
    box.add("Wo ist Bestellung #1234?", days=3)
    contacts.delete(one(box)["id"])
    box.validity = "2"
    assert read(box) == []
    raw = (isolated_runtime["data"] / "contacts" / "state.json").read_text(encoding="utf-8")
    assert "kim@" not in raw and "inbox1@" not in raw
    box.add("Hallo, wo ist Bestellung #1234?", days=1)
    assert one(box)["received"] == 1


def test_delete_all_stops_everything(box, isolated_runtime):
    box.add("Wo ist Bestellung #1234?")
    read(box)
    contacts.delete_all()
    contacts.sync(box, lambda: None)
    assert contacts.overview()["started"] is False and contacts.overview()["contacts"] == []


# --------------------------------------------------------------------- what the page shows

def test_without_a_copy_the_mailbox_is_asked_and_missing_mails_are_marked(box, isolated_runtime):
    box.add("Erste\n\nAm 12.03.2026 um 10:15 schrieb Shop:\n> alt", subject="Bestellung #1234", days=3)
    second = box.add("Zweite", subject="Bestellung #1234", days=2)
    found = one(box)
    for path in copies(isolated_runtime):
        path.unlink()
    second.update(folder="Archiv", uid="77")
    box.gone.add("<inbox1@example.org>")
    shown = contacts.mails_of(found["id"], box)["mails"]
    assert [m["missing"] for m in shown] == [True, False] and "text" not in shown[0]
    assert shown[1]["text"].strip() == "Zweite" and (shown[1]["folder"], shown[1]["uid"]) == ("Archiv", "77")
    assert contacts._load(found["id"])["mails"][1]["folder"] == "Archiv"
    assert len(copies(isolated_runtime)) == 1  # kept from now on


def test_orders_of_strangers_are_withheld(box):
    box.add("Wo ist Bestellung #1234 und Bestellung #1299?")
    shop = FakeShop([node("#1234", email="kim@example.org"), node("#1299", email="fremd@example.net")])
    got = contacts.orders_of(one(box)["id"], lambda: shop)
    assert [o["name"] for o in got["orders"]] == ["#1234"] and got["withheld"] == ["#1299"]
    assert "fremd" not in json.dumps(got) and "customer_name" not in got["orders"][0]
    assert contacts.orders_of(one(box)["id"], lambda: None)["available"] is False


def test_unknown_numbers_do_not_double_the_orders(box):
    box.add("Wo ist Bestellung #9999?")
    shop = FakeShop([node("#1234", email="kim@example.org")])
    assert [o["name"] for o in contacts.orders_of(one(box)["id"], lambda: shop)["orders"]] == ["#1234"]


# ----------------------------------------------------------------- history for the reply

@pytest.fixture
def talk(box, isolated_runtime):
    isolated_runtime["settings"]["signature"] = {"enabled": True, "text": "Viele Grüße\nDein Shop"}
    first = box.add("Da ist ein Loch im Shirt aus Bestellung #1234.", days=5)
    box.reply("Schick uns bitte Fotos.\n\nViele Grüße\nDein Shop", days=4, in_reply_to=first["message_id"])
    new = box.add("Hier die Fotos.", days=1, in_reply_to="<sent1@example.org>", references=first["message_id"],
                  attachments=[{"name": "loch.jpg", "type": "image/jpeg", "size": 5}])
    found = one(box)
    contacts.save(found["id"], {"case": found["case_list"][0]["id"], "note": "GEHEIME NOTIZ", "outcome": "GEHEIMES ERGEBNIS"})
    return new


def test_reply_gets_the_earlier_mails_of_the_case(talk):
    history = contacts.history(talk)
    assert [(h["from"], h["text"].strip()) for h in history] == [
        ("customer", "Da ist ein Loch im Shirt aus Bestellung #1234."), ("shop", "Schick uns bitte Fotos.")]
    case, _ = prepare.build(talk, lambda: None, history=True)
    system, user = (m["content"] for m in writer.messages(case))
    assert writer.HISTORY in system and "Loch im Shirt" in user and "GEHEIM" not in system + user
    assert "history" not in prepare.build(talk, lambda: None)[0]  # the tools of the chat


@pytest.mark.parametrize("change", [{"reply_to_addr": "fremd@example.net"}, {"from_addr": "fremd@example.net", "reply_to_addr": ""}])
def test_no_history_for_a_forged_or_other_sender(talk, change):
    assert contacts.history({**talk, **change}) == []


def test_history_of_a_mail_that_was_not_read_in_yet(talk, box):
    new = {**talk, "message_id": "<neu@example.org>", "uid": "9", "date": drafts._iso(time.time())}
    assert [h["text"].strip() for h in contacts.history(new)][-1] == "Hier die Fotos."
    other = {**new, "text": "Welche Größe brauche ich?", "references": "", "in_reply_to": ""}
    assert contacts.history(other) == []


def test_history_is_short_and_limited(talk, box):
    for i in range(6):
        box.add("x" * 5000, days=0.9 - i / 10, references="<inbox1@example.org>")
    read(box)
    last = box.folders["inbox"][-1]
    history = contacts.history(last)
    assert len(history) == contacts.HISTORY_MAILS and all(len(h["text"]) < contacts.HISTORY_TEXT + 30 for h in history)


def test_privacy_details_show_the_history(talk, monkeypatch):
    monkeypatch.setattr(runtime, "env_value", lambda key: "")
    info = privacy.describe(talk, lambda: None)
    assert [h["from"] for h in json.loads(info["data"])["history"]] == ["customer", "shop"]


def test_a_reply_is_written_even_if_the_history_fails(talk, monkeypatch):
    monkeypatch.setattr(contacts, "history", lambda mail: (_ for _ in ()).throw(RuntimeError("offline")))
    case, _ = prepare.build(talk, lambda: None, history=True)
    assert "history" not in case and any("offline" in n for n in case["notes"])


# ------------------------------------------------------------------------- open questions

def test_marks_are_recognised():
    from brieftaube import replies
    text = ("Hallo [bitte prüfen: Ist die Bestellung schon in Produktion?] und [bitte prüfen: Wo steckt sie?]\n"
            "[Bitte prüfen: Der Chef muss das ansehen]. [bitte prüfen: Ist die Bestellung schon in Produktion?]")
    assert [(c["kind"], c["question"]) for c in replies.open_checks(text)] == [
        ("yes_no", "Ist die Bestellung schon in Produktion?"), ("open", "Wo steckt sie?"), ("note", "Der Chef muss das ansehen")]
    assert replies.drop_check("Hallo.\n\n[bitte prüfen: Ansehen].\n\nDanke.", "[bitte prüfen: Ansehen]") == "Hallo.\n\nDanke."
    for bad in ("Hallo", "[bitte prüfen: anders]", ""):
        with pytest.raises(ValueError):
            replies.drop_check("Hallo [bitte prüfen: x]", bad)


def test_answers_reach_the_model_and_stay_with_the_draft(isolated_runtime):
    from test_automation import Box
    question = "Ist die Bestellung schon in Produktion?"
    m, store = mail("Storno", "Ich möchte #1234 stornieren."), drafts.default_store()
    shop = lambda: FakeShop([node("#1234")])  # noqa: E731

    def go(model, **kw):
        return dict(complete=model, store=store, spawn=lambda job: job(), mail=Box(m), shopify_factory=shop, **kw)
    d = rewrite.suggest("42", **go(Model(f"<reply>Moment. [bitte prüfen: {question}]</reply>")))
    model = Model("<reply>Ist leider schon in Produktion.</reply>")
    d = rewrite.start(d["id"], **go(model, answers=[{"question": question, "answer": "Ja"}]))
    assert d["body"] == "Ist leider schon in Produktion." and d["status"] == "draft"
    assert writer.ANSWERS + json.dumps([{"question": question, "answer": "Ja"}], ensure_ascii=False) in model.calls[0][0][0]["content"]
    model = Model()
    rewrite.start(d["id"], "kürzer", **go(model))
    assert question in model.calls[0][0][0]["content"]  # known from now on
    for bad in ([{"question": "Erfunden?", "answer": "Ja"}], [{"question": question, "answer": ""}], "x", [5]):
        with pytest.raises(ValueError):
            rewrite.start(d["id"], **go(Model(), answers=bad))
    assert not drafts.is_rewriting(store.get(d["id"]))


def test_an_answered_question_is_not_asked_again(isolated_runtime):
    from brieftaube import cases
    question = "Ist die Bestellung schon in Produktion?"
    settings = {"topic_rules": {"cancel_change": f"Schreib [bitte prüfen: {question}]. Sonst [bitte prüfen: Wo ist sie?]."}}
    case = cases.build_case(mail("Storno", "Ich möchte stornieren."), settings, None)
    model = Model(f"<reply>[Bitte prüfen: {question}]</reply>", "<reply>Geht noch.</reply>")
    out = writer.write(case, model, answers=[{"question": "Ist die Bestellung schon in der Produktion?", "answer": "Nein"}])
    assert out["reply"] == "Geht noch." and len(model.calls) == 2
    rule = json.loads(model.calls[0][0][1]["content"])["reply_rules"]["topics"]["cancel_change"]
    assert "Answer: Nein" in rule and question not in rule and "[bitte prüfen: Wo ist sie?]" in rule
    model = Model(f"<reply>[bitte prüfen: {question}]</reply>")
    assert "bitte prüfen" in writer.write(case, model)["reply"] and len(model.calls) == 1  # not answered: the mark stays


# ------------------------------------------------------------------------------- pictures

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


def picture_mail(*parts):
    from email.message import EmailMessage
    msg = EmailMessage()
    msg["From"], msg["Subject"], msg["Message-ID"] = "kim@example.org", "Foto", "<p@example.org>"
    msg.set_content("Hallo")
    for data, main, sub, extra in parts:
        msg.add_attachment(data, maintype=main, subtype=sub, **extra)
    return msg.as_bytes()


class ImageBox:
    def __init__(self, raw):
        self.raw, self.calls = raw, []

    def select(self, name, readonly=False):
        assert readonly is True
        return "OK", [b"1"]

    def uid(self, command, *args):
        self.calls.append((command, *args))
        return "OK", [(b"1 (UID 7 FLAGS () BODY[] {9}", self.raw), b")"]

    def logout(self):
        pass


def test_pictures_are_checked_by_content(monkeypatch):
    raw = picture_mail((b"<svg onload=x>", "image", "png", {"filename": "a.png"}), (PNG, "image", "png", {"disposition": "inline"}),
                       (b"\x00\x00\x00\x18ftypheic", "image", "heic", {"filename": "b.heic"}),
                       (PNG + b"1" * 50, "image", "png", {"filename": "gross.png"}))
    fake = ImageBox(raw)
    monkeypatch.setattr(mailcore, "_imap", lambda cfg: fake)
    monkeypatch.setattr(mailcore, "config", dict)
    names = mailcore.parse_message(raw)["attachments"]
    assert [a["name"] for a in names] == ["a.png", "image/png", "b.heic", "gross.png"]
    assert [bool(a.get("nameless")) for a in names] == [False, True, False, False]
    monkeypatch.setattr(mailcore, "IMAGE_MAX", 40)
    got = [mailcore.mail_image("7", "INBOX", i) for i in range(5)]
    assert [g.get("code") for g in got] == ["type", None, "heic", "size", "missing"]
    assert got[1]["image"].startswith("data:image/png;base64,")
    assert all("PEEK" in c[2] for c in fake.calls if c[0] == "fetch")
    with pytest.raises(mailcore.MailConnectionError):
        mailcore.mail_image("1 OR 2")


# ----------------------------------------------------------------------------------- imap

class FolderBox:
    """A small IMAP server: {folder: {uid: raw}}. Fails on everything that could change a mail."""

    def __init__(self, folders, validity=b"5"):
        self.folders, self.validity, self.open = folders, validity, None

    def list(self):
        return "OK", ['() "/" "INBOX"'.encode(), '(\\Sent) "/" "Gesendet"'.encode(), '() "/" "Erledigt"'.encode(),
                      '(\\Trash) "/" "Papierkorb"'.encode()]

    def select(self, name, readonly=False):
        assert readonly is True
        self.open = name.strip('"')
        return ("OK", [b"1"]) if self.open in self.folders else ("NO", [b""])

    def response(self, code):
        return code, [self.validity]

    def uid(self, command, *args):
        rows = self.folders[self.open]
        if command == "search":
            if "HEADER" in args:
                wanted = args[-1].strip('"').encode()
                return "OK", [b" ".join(str(u).encode() for u, raw in rows.items() if wanted in raw)]
            start = int(args[2].split(":")[0])
            hits = [u for u in rows if u >= start] or list(rows)[-1:]  # "n:*" always contains the newest
            return "OK", [b" ".join(str(u).encode() for u in hits)]
        assert command == "fetch" and "PEEK" in args[1]
        out = []
        for uid in map(int, args[0].split(",")):
            if uid in rows:
                out += [(b'1 (UID %d INTERNALDATE "01-Dec-2026 10:00:00 +0100" FLAGS () BODY[] {5}' % uid, rows[uid]), b")"]
        return "OK", out

    def logout(self):
        pass


def raw_mail(n, **headers):
    lines = [f"Message-ID: <r{n}@example.org>", "From: Kim <kim@example.org>", "To: a@example.org, B <b@example.org>",
             *(f"{k}: {v}" for k, v in headers.items())]
    return ("\r\n".join(lines) + "\r\n\r\nText").encode()


@pytest.fixture
def imap(monkeypatch):
    fake = FolderBox({"INBOX": {n: raw_mail(n) for n in range(3, 8)}, "Gesendet": {}, "Erledigt": {}, "Papierkorb": {}})
    monkeypatch.setattr(mailcore, "_imap", lambda cfg: fake)
    monkeypatch.setattr(mailcore, "config", dict)
    return fake


def test_headers_are_read_in_steps(imap):
    first = mailcore.headers_after("inbox", limit=3)
    assert [m["uid"] for m in first["mails"]] == ["3", "4", "5"] and first["more"] and first["max_uid"] == 5
    assert first["mails"][0]["ts"] == 1796115600.0 and first["mails"][0]["to_addrs"] == ["a@example.org", "b@example.org"]
    rest = mailcore.headers_after("inbox", first["max_uid"], first["uidvalidity"], limit=3)
    assert [m["uid"] for m in rest["mails"]] == ["6", "7"] and not rest["more"]
    done = mailcore.headers_after("inbox", rest["max_uid"], "5")
    assert done["mails"] == [] and done["max_uid"] == 7
    assert len(mailcore.headers_after("inbox", 7, "4")["mails"]) == 5  # renumbered
    assert mailcore.headers_after("sent")["folder"] == "Gesendet"


def test_mails_of_one_person_are_searched_safely(imap):
    calls, plain = [], imap.uid
    imap.uid = lambda *a: (calls.append(a), plain(*a))[1]
    mailcore.headers_after("inbox", address="kim@example.org")
    mailcore.headers_after("sent", address="kim@example.org")
    assert calls[0][-2:] == ("FROM", '"kim@example.org"') and calls[-1][-2:] == ("TO", '"kim@example.org"')
    before = len(calls)
    for bad in ('a"@x.de', "a@x.de\r\nDELETE", "ä@x.de", "a b@x.de", "a\\@x.de"):
        assert mailcore.headers_after("inbox", address=bad)["mails"] == []
    assert len(calls) == before


def test_a_moved_mail_is_found_but_not_in_the_trash(imap):
    items = [{"folder": "INBOX", "uid": str(n), "message_id": f"<r{n}@example.org>"} for n in (3, 4, 5)]
    imap.folders["Erledigt"][1] = imap.folders["INBOX"].pop(3)
    imap.folders["Papierkorb"][1] = imap.folders["INBOX"].pop(4)
    imap.folders["INBOX"][4] = raw_mail(99)  # another mail under the old number
    moved, trashed, same = mailcore.read_known(items)
    assert (moved["folder"], moved["uid"]) == ("Erledigt", "1") and trashed is None and same["folder"] == "INBOX"
