"""Customer files: who wrote to the shop, how often, about what, and what came of it.

Built from the inbox, the trash and the Sent folder, read only. Stored are the address and name of a customer, the cases
(topic, order number, status, outcome, note) and a copy of each mail, so that a file stays complete when the shop owner
deletes mails in the mailbox. Order data are not stored, they are loaded when a file is opened. Nothing is created before
the shop owner starts it on the page.

    contacts/state.json              how far the folders have been read, and fingerprints of the mails of deleted files
    contacts/<id>.json               one customer; the id is made from the address
    contacts/mails/<id>/<mail>.eml   the copies

Only customers have a file, see ``_is_customer``. Nothing is stored about anybody else. A case is deleted with its copies 12 months after its last mail. Mails in the mailbox are never touched.
"""

from __future__ import annotations

import contextvars
import re
import shutil
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from . import classify, drafts, mailcore, orders, replies, runtime, textutil

RETENTION_DAYS = 365
DAY = 86400
# Without a thread or an order number, a mail continues an open case about the same topic for this long.
SAME_CASE_DAYS = 14
CHUNK = 50
LOAD = 10  # complete mails at a time, they can carry large photos
COMPLETE_MAX = 200  # earlier mails of a new customer, per folder
LAYOUT = 5  # 2: with copies. 3: customers by order. 4: with test mails. 5: only customers. An older list is read in again once.
# Notices of the shop system. Its contact form writes from there as well, with the customer as Reply-To.
_SHOP_SYSTEM = re.compile(r"@([\w-]+\.)*(shopify|shopifyemail|mystoreshopify)\.com$", re.I)
# The trash as well: a mail may be deleted before it was read in. Sent comes last, replies belong to known customers.
ROLES = ("inbox", "trash", "sent")
SYNC_STALE = 10 * 60
MAX_SHOWN = 40
HISTORY_MAILS = 3
HISTORY_TEXT = 1500
OUTCOME_MAX = 300
NOTE_MAX = 2000

STATUSES = ("open", "waiting", "done")
TOPICS = tuple(c for c in classify.CATEGORIES if c != "not_customer")
_ID = re.compile(r"[0-9a-f]{32}")
_MESSAGE_ID = re.compile(r"<[^<>\s]+>")


class ContactError(ValueError):
    """Something the user has to know or correct."""


# ----------------------------------------------------------------------------------- files

def _root() -> Path:
    return runtime.data_dir() / "contacts"


def _path(contact_id: str) -> Path:
    if not isinstance(contact_id, str) or not _ID.fullmatch(contact_id):
        raise ContactError("Unknown customer.")
    return _root() / f"{contact_id}.json"


def contact_id(address: str) -> str:
    return drafts.fingerprint(orders.sender_address(address).casefold())


def _lock(contact: str):
    _path(contact)  # refuses anything that is not an id
    return drafts.file_lock(_root() / f".{contact}.lock")


def _load(contact: str) -> dict | None:
    try:
        return drafts.read_json(_path(contact))
    except FileNotFoundError:
        return None


def _all() -> list[dict]:
    out = []
    for path in _root().glob("*.json"):
        if _ID.fullmatch(path.stem):
            try:
                out.append(drafts.read_json(path))
            except (OSError, ValueError):
                continue
    return out


# ---------------------------------------------------------------------------------- copies

def _copies(contact: str) -> Path:
    _path(contact)  # refuses anything that is not an id
    return _root() / "mails" / contact


def _copy(contact: str, key: str) -> bytes | None:
    try:
        return drafts.patient((_copies(contact) / f"{drafts.fingerprint(key)}.eml").read_bytes)
    except FileNotFoundError:
        return None


def _keep(contact: dict, key: str, raw: bytes | None) -> None:
    """Store a copy of one mail. Only while the lock of the contact is held and after its file has been written."""
    path = _copies(contact["id"]) / f"{drafts.fingerprint(key)}.eml"
    if raw and not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        drafts.write_bytes(path, raw)


def _tidy(contact: str, entries: list[dict]) -> None:
    """Delete the copies of all mails that are not in ``entries``."""
    folder, wanted = _copies(contact), {f"{drafts.fingerprint(m['key'])}.eml" for m in entries}
    if not wanted:
        shutil.rmtree(folder, ignore_errors=True)  # what is in use right now is swept by the next purge
        return
    for path in folder.glob("*.eml"):
        if path.name not in wanted:
            path.unlink(missing_ok=True)


def _sweep() -> None:
    """Copies without a file, for example after the program was stopped halfway."""
    for folder in (_root() / "mails").glob("*"):
        if _ID.fullmatch(folder.name) and not _path(folder.name).exists():
            shutil.rmtree(folder, ignore_errors=True)


def kept(draft: dict, mail=None) -> dict | None:
    """The mail a draft answers, from the copies. Only if its answer goes where the draft goes: a Message-ID can be
    forged."""
    found, source = _MESSAGE_ID.search(str(draft.get("in_reply_to") or "")), draft.get("source") or {}
    if not found:
        return None
    for path in (_root() / "mails").glob(f"*/{drafts.fingerprint(found[0])}.eml"):
        raw = _copy(path.parent.name, found[0])
        full = (mail or mailcore).parse_message(raw, uid=str(source.get("uid") or ""), folder=source.get("folder") or "INBOX") \
            if raw else {}
        if full and orders.sender_address(full["reply_to_addr"]).casefold() == orders.sender_address(draft.get("to") or "").casefold():
            return {**full, "raw": raw}
    return None


def read_state() -> dict:
    try:
        return drafts.read_json(_root() / "state.json")
    except FileNotFoundError:
        return {}


def _update_state(change) -> dict:
    with drafts.file_lock(_root() / ".state.lock"):
        state = read_state()
        change(state)
        drafts.write_json(_root() / "state.json", state)
        return state


def started() -> bool:
    return bool(read_state().get("started"))


def running() -> bool:
    try:
        return time.time() - (_root() / ".sync.lock").stat().st_mtime < SYNC_STALE
    except FileNotFoundError:
        return False


# ----------------------------------------------------------------------------------- cases

def _key(mail: dict) -> str:
    """The Message-ID survives moving a mail to another folder, the uid does not."""
    found = _MESSAGE_ID.search(str(mail.get("message_id") or ""))
    return found[0] if found else f"{mail.get('folder')}/{mail.get('uid')}/{int(mail.get('ts') or 0)}"


def _references(mail: dict) -> set[str]:
    return set(_MESSAGE_ID.findall(f"{mail.get('in_reply_to') or ''} {mail.get('references') or ''}"))


def _mails(contact: dict, case_id: str) -> list[dict]:
    return sorted((m for m in contact["mails"] if m["case"] == case_id), key=lambda m: m["ts"])


def case_status(contact: dict, case: dict) -> str:
    """What the shop owner chose, until something new happens: "done" ends with the next mail of the customer, the others
    with any mail. Otherwise the last mail decides: from the customer "open", from the shop "waiting"."""
    mails, manual = _mails(contact, case["id"]), case.get("manual") or {}
    if manual:
        newer = [m for m in mails if m["ts"] > manual["ts"] and (m["dir"] == "in" or manual["status"] != "done")]
        if not newer:
            return manual["status"]
    return "open" if not mails or mails[-1]["dir"] == "in" else "waiting"


def _find_case(contact: dict, mail: dict, numbers: list[str], topic: str) -> dict | None:
    """The case a mail of this customer continues: by thread, by order number, or shortly after about the same topic."""
    by_id = {c["id"]: c for c in contact["cases"]}
    refs = _references(mail)
    for known in sorted(contact["mails"], key=lambda m: m["ts"], reverse=True):
        if known["key"] in refs:
            return by_id[known["case"]]
    active = [c for c in contact["cases"] if case_status(contact, c) != "done"]
    active.sort(key=lambda c: _mails(contact, c["id"])[-1]["ts"], reverse=True)
    for case in active:
        if set(numbers) & set(case["orders"]):
            return case
    for case in active:
        near = abs(mail["ts"] - _mails(contact, case["id"])[-1]["ts"]) <= SAME_CASE_DAYS * DAY
        same = topic == case["topic"] or "other" in (topic, case["topic"])
        if near and same and not (numbers and case["orders"]):
            return case
    return None


def _add(contact: dict, mail: dict, direction: str, case: dict) -> None:
    contact["mails"].append({"key": _key(mail), "folder": mail["folder"], "uid": str(mail["uid"]), "ts": mail["ts"],
                             "dir": direction, "case": case["id"]})


def _known(contact: dict, mail: dict) -> bool:
    """Already in the file? Then only remember where the mail is now."""
    for entry in contact["mails"]:
        if entry["key"] == _key(mail):
            entry.update(folder=mail["folder"], uid=str(mail["uid"]))
            return True
    return False


def _load_known(rows: list[dict], mail):
    """(row, complete mail or None) for each row, a few at a time."""
    for i in range(0, len(rows), LOAD):
        yield from zip(rows[i:i + LOAD], mail.read_known(rows[i:i + LOAD]))


# ------------------------------------------------------------------------------------ sync

def _writer(mail: dict) -> str:
    """Address of the person who wrote the mail, empty for notices of the shop system."""
    address, reply_to = (orders.sender_address(mail.get(k) or "") for k in ("from_addr", "reply_to_addr"))
    if not _SHOP_SYSTEM.search(address):
        return address
    return "" if _SHOP_SYSTEM.search(reply_to) else reply_to


def _sorted_mail(mail: dict, settings: dict) -> tuple[str, list[str]]:
    """(topic, order numbers) of one mail."""
    text = textutil.strip_quotes(mail.get("text") or "")
    subject = mail.get("subject") or ""
    topic = classify.classify(subject, text, mail.get("headers"), mail.get("from_addr"), settings)["primary"]
    return topic, orders.extract_candidates(subject, text, settings)


def _test_addresses(settings: dict) -> set[str]:
    """The shop owner's test addresses: shown like a customer, with a mark, so that this page can be tried out too."""
    listed = settings.get("owner_addresses")
    return {str(a).strip().casefold() for a in listed if a} if isinstance(listed, list) else set()


def _incoming(rows: list[dict], settings: dict, mail, forgotten: dict, is_customer) -> None:
    """Mails to the shop. Of anybody who is not a customer nothing is stored."""
    own, tests = str(mail.config().get("address") or "").strip().casefold(), _test_addresses(settings)
    senders = (settings.get("classifier") or {}).get(classify.SENDERS)
    ignored = classify.ignored_words(settings)[classify.SENDERS]
    wanted = []
    for row in rows:
        address = _writer(row).casefold()
        if not address or address == own or drafts.fingerprint(_key(row)) in forgotten:
            continue
        if classify.is_not_customer(row.get("headers") or {}, address, senders, ignored):
            continue
        wanted.append(row)
    for row, full in _load_known(wanted, mail):
        if full is None:  # moved or deleted a moment ago
            continue
        full = {**full, "ts": row["ts"], "folder": row["folder"], "uid": row["uid"]}
        topic, numbers = _sorted_mail(full, settings)
        if topic == "not_customer":
            continue
        address = _writer(full)
        cid = contact_id(address)
        if not (_path(cid).is_file() or address.casefold() in tests or is_customer(address, numbers)):
            continue
        with _lock(cid):
            contact = _load(cid) or {"id": cid, "address": address, "name": "", "cases": [], "mails": []}
            contact["test"] = address.casefold() in tests
            if not _known(contact, full):
                case = _find_case(contact, full, numbers, topic)
                if case is None:
                    case = {"id": drafts.new_id(), "topic": topic, "topic_by": "auto", "orders": [], "outcome": "",
                            "note": "", "manual": None}
                    contact["cases"].append(case)
                elif case["topic"] == "other" and case["topic_by"] == "auto":
                    case["topic"] = topic
                case["orders"] += [n for n in numbers if n not in case["orders"]]
                if not _SHOP_SYSTEM.search(orders.sender_address(full["from_addr"])):
                    contact["name"] = str(full.get("from_name") or "").strip()[:120] or contact["name"]
                _add(contact, full, "in", case)
            drafts.write_json(_path(cid), contact)
            _keep(contact, _key(full), full.get("raw"))


def _outgoing(rows: list[dict], mail, forgotten: dict) -> None:
    """Replies of the shop. They never create a customer."""
    wanted = [row for row in rows if drafts.fingerprint(_key(row)) not in forgotten
              and any(_path(contact_id(a)).is_file() for a in row.get("to_addrs") or [])]
    for row, full in _load_known(wanted, mail):
        for address in row.get("to_addrs") or []:
            cid = contact_id(address)
            if not _path(cid).is_file():
                continue
            with _lock(cid):
                contact = _load(cid)
                if not contact or not contact["cases"]:
                    continue
                if not _known(contact, row):
                    refs = _references(row)
                    linked = [m["case"] for m in contact["mails"] if m["key"] in refs]
                    before = [m for m in contact["mails"] if m["ts"] <= row["ts"]] or contact["mails"]
                    chosen = linked[-1] if linked else max(before, key=lambda m: m["ts"])["case"]
                    _add(contact, row, "out", next(c for c in contact["cases"] if c["id"] == chosen))
                drafts.write_json(_path(cid), contact)
                _keep(contact, _key(row), (full or {}).get("raw"))


def _is_customer(address: str, numbers: list[str], client, asked: dict) -> bool:
    """Somebody with an order on the address, or who names the number of a real order. What a mail is about does not count:
    advertising talks about orders and payments too. ``asked`` remembers the addresses of this run."""
    if client is None:
        raise ContactError("Shopify is not set up. Without it nobody can tell who is a customer.")

    def look_up(names, sender):
        found = orders.lookup(names, sender, client)
        if found["error"]:
            raise ContactError("Shopify: " + str(found["error"]))
        return bool(found["orders"] or found["withheld_numbers"])
    if address.casefold() not in asked:
        asked[address.casefold()] = look_up([], address)
    return asked[address.casefold()] or bool(numbers and look_up(numbers[-5:], ""))


def _complete(settings: dict, mail, forgotten: dict, beat) -> None:
    """Somebody has become a customer: also read what they wrote before, which was left out until then."""
    for contact in _all():
        if contact.get("complete"):
            continue
        address, known = contact["address"].casefold(), {m["key"] for m in contact["mails"]}
        for role in ROLES:
            beat()
            rows = mail.headers_after(role, days=RETENTION_DAYS, limit=COMPLETE_MAX, address=address)["mails"]
            rows = [r for r in rows if _key(r) not in known
                    and address in ([a.casefold() for a in r["to_addrs"]] if role == "sent" else [_writer(r).casefold()])]
            if role == "sent":
                _outgoing(rows, mail, forgotten)
            else:
                _incoming(rows, settings, mail, forgotten, lambda *_: True)
        with _lock(contact["id"]):
            fresh = _load(contact["id"])
            if fresh:
                drafts.write_json(_path(contact["id"]), {**fresh, "complete": True})


def purge(now: float | None = None) -> int:
    """Delete what is older than the retention time. Returns the number of deleted files."""
    limit, deleted = (now or time.time()) - RETENTION_DAYS * DAY, 0
    for contact in _all():
        old = [c["id"] for c in contact["cases"] if all(m["ts"] < limit for m in _mails(contact, c["id"]))]
        if not old:
            continue
        with _lock(contact["id"]):
            fresh = _load(contact["id"])
            if not fresh:
                continue
            fresh["mails"] = [m for m in fresh["mails"] if m["case"] not in old]
            fresh["cases"] = [c for c in fresh["cases"] if c["id"] not in old]
            if fresh["mails"]:
                drafts.write_json(_path(contact["id"]), fresh)
            else:
                _path(contact["id"]).unlink(missing_ok=True)
                deleted += 1
            _tidy(contact["id"], fresh["mails"])
    _sweep()
    if any(ts < limit for ts in (read_state().get("forgotten") or {}).values()):
        _update_state(lambda s: s.update(forgotten={k: ts for k, ts in s["forgotten"].items() if ts >= limit}))
    return deleted


def _shopify():
    from . import prepare  # prepare uses this module for the history of a case

    return prepare.shopify()


def _renew(is_customer, beat) -> None:
    """Bring a list of an older version up to date: whoever is not a customer is deleted, and all mails are read again."""
    for contact in _all():
        beat()
        numbers = list(dict.fromkeys(n for case in contact["cases"] for n in case["orders"]))
        stays = not _SHOP_SYSTEM.search(contact["address"]) and (
            contact.get("test") or contact.get("kind") == "customer" or is_customer(contact["address"], numbers))
        with _lock(contact["id"]):
            fresh = _load(contact["id"])
            if fresh and not stays:
                _path(fresh["id"]).unlink(missing_ok=True)
                _tidy(fresh["id"], [])
            elif fresh:
                old = ("sure", "kind", "has_order", "checked_ts")
                drafts.write_json(_path(fresh["id"]), {k: v for k, v in fresh.items() if k not in old})
    _update_state(lambda s: s.update(layout=LAYOUT, position={}))


def sync(mail=None, shopify_factory=None) -> None:
    """Read what is new in the folders. Raises LockBusy while another run is going."""
    mail = mail or mailcore
    with drafts.file_lock(_root() / ".sync.lock", stale=SYNC_STALE, wait=0) as beat:
        if not started():
            return
        error, asked = "", {}
        try:
            client = (shopify_factory or _shopify)()

            def is_customer(address, numbers):
                beat()
                return _is_customer(address, numbers, client, asked)
            purge()
            if read_state().get("layout") != LAYOUT:
                _renew(is_customer, beat)
            for role in ROLES:
                if role == "sent":
                    _complete(runtime.settings(), mail, read_state().get("forgotten") or {}, beat)
                more = True
                while more:
                    beat()
                    state = read_state()
                    at = (state.get("position") or {}).get(role) or {}
                    chunk = mail.headers_after(role, at.get("uid") or 0, at.get("uidvalidity") or "",
                                               days=RETENTION_DAYS, limit=CHUNK)
                    if role != "sent":
                        _incoming(chunk["mails"], runtime.settings(), mail, state.get("forgotten") or {}, is_customer)
                    else:
                        _outgoing(chunk["mails"], mail, state.get("forgotten") or {})
                    here = {"uid": chunk["max_uid"], "uidvalidity": chunk["uidvalidity"]}
                    _update_state(lambda s: s.setdefault("position", {}).__setitem__(role, here))
                    more = chunk["more"]
        except Exception as exc:
            error = str(exc)[:300] or type(exc).__name__
        _update_state(lambda s: s.update(last={"at": drafts._iso(time.time()), "error": error}))


def refresh() -> None:
    """Read what is new before a reply is written, if the shop owner uses the customer files. Never in the way of the
    reply: what went wrong is shown on the page."""
    try:
        if started():
            sync()
    except Exception:
        pass


def _spawn(job) -> None:
    # The copied context keeps the services of the profile this request belongs to.
    threading.Thread(target=contextvars.copy_context().run, args=(job,), name="brieftaube-contacts", daemon=True).start()


def start_sync(first: bool = False, spawn=_spawn) -> dict:
    """Read the mailbox in the background; the page asks until ``running`` is false. ``first``: the shop owner has just
    asked for customer files; without that nothing is ever created."""
    if first and not started():
        if _shopify() is None:
            raise ContactError("Set up Shopify first. Without it nobody can tell who is a customer.")
        _update_state(lambda s: s.update(started=drafts._iso(time.time())))
    if not started():
        raise ContactError("The customer list has not been started.")

    def job():
        try:
            sync()
        except drafts.LockBusy:
            pass
    if not running():
        spawn(job)
    return {**overview(), "running": True}  # the thread may not have its lock yet


# ------------------------------------------------------------------------------------ page

def _public_case(contact: dict, case: dict) -> dict:
    mails = _mails(contact, case["id"])
    return {**{k: case[k] for k in ("id", "topic", "orders", "outcome", "note")}, "status": case_status(contact, case),
            "mails": len(mails), "first_at": drafts._iso(mails[0]["ts"]), "last_at": drafts._iso(mails[-1]["ts"])}


def _cases(contact: dict) -> list[dict]:
    """Newest first."""
    return sorted((_public_case(contact, c) for c in contact["cases"]), key=lambda c: c["last_at"], reverse=True)


def _row(contact: dict) -> dict:
    cases = _cases(contact)
    states = [c["status"] for c in cases]
    return {**{k: contact[k] for k in ("id", "address", "name")}, "test": bool(contact.get("test")),
            "received": sum(m["dir"] == "in" for m in contact["mails"]), "cases": len(cases),
            "topic": cases[0]["topic"], "topics": sorted({c["topic"] for c in cases}), "last_at": cases[0]["last_at"],
            "status": next(s for s in STATUSES if s in states)}


def overview() -> dict:
    purge()  # also without a run, nothing is shown after its time
    state = read_state()
    rows = [_row(c) for c in _all() if c["cases"]]
    rows.sort(key=lambda r: r["last_at"], reverse=True)
    rows.sort(key=lambda r: STATUSES.index(r["status"]))
    return {"started": bool(state.get("started")), "running": running(), "last": state.get("last"), "contacts": rows}


def _need(contact: str) -> dict:
    found = _load(contact)
    if not found:
        raise ContactError("Unknown customer.")
    return found


def details(contact: str) -> dict:
    found = _need(contact)
    return {**_row(found), "case_list": _cases(found)}


def save(contact: str, payload: dict) -> dict:
    """Change one case: ``case`` with topic, status, outcome, note."""
    with _lock(contact):
        found = _need(contact)
        if payload.get("case"):
            case = next((c for c in found["cases"] if c["id"] == payload["case"]), None)
            if case is None:
                raise ContactError("Unknown case.")
            if "topic" in payload and payload["topic"] != case["topic"]:
                if payload["topic"] not in TOPICS:
                    raise ContactError("topic: unknown")
                case.update(topic=payload["topic"], topic_by="user")
            if "status" in payload and payload["status"] != case_status(found, case):
                if payload["status"] not in STATUSES:
                    raise ContactError("status: unknown")
                case["manual"] = {"status": payload["status"], "ts": time.time()}
            for field, limit in (("outcome", OUTCOME_MAX), ("note", NOTE_MAX)):
                if field in payload:
                    case[field] = replies._text(payload[field], limit, field)
        drafts.write_json(_path(contact), found)
    return details(contact)


def delete(contact: str) -> None:
    """Delete one file for good. Fingerprints of its mails stay for as long as the mails could be read in again."""
    with _lock(contact):
        found = _need(contact)
        gone = {drafts.fingerprint(m["key"]): m["ts"] for m in found["mails"]}
        _update_state(lambda s: s.setdefault("forgotten", {}).update(gone))
        _path(contact).unlink(missing_ok=True)
        _tidy(contact, [])


def delete_all() -> None:
    """Delete every file and stop reading, until the shop owner starts it again."""
    try:
        with drafts.file_lock(_root() / ".sync.lock", stale=SYNC_STALE, wait=0):
            for path in _root().glob("*.json"):
                path.unlink(missing_ok=True)
    except drafts.LockBusy:
        raise ContactError("The mailbox is being read right now. Try again in a moment.") from None
    shutil.rmtree(_root(), ignore_errors=True)


def _read(contact: dict, entries: list[dict], mail) -> list[dict]:
    """The mails of these entries: the copy, or else from the mailbox, and kept from then on. ``missing``: neither."""
    raws = [_copy(contact["id"], e["key"]) for e in entries]
    asked = [{**e, "message_id": e["key"] if _MESSAGE_ID.fullmatch(e["key"]) else ""} for e, raw in zip(entries, raws) if not raw]
    loaded = iter(mail.read_known(asked) if asked else [])
    out = []
    for entry, raw in zip(entries, raws):
        full = mail.parse_message(raw, uid=entry["uid"], folder=entry["folder"]) if raw else next(loaded)
        if full is not None and not raw:
            with _lock(contact["id"]):
                fresh = _load(contact["id"])
                if fresh and any(m["key"] == entry["key"] for m in fresh["mails"]):
                    _keep(fresh, entry["key"], full.get("raw"))
        base = {"id": drafts.fingerprint(entry["key"]), "dir": entry["dir"], "case": entry["case"], "at": drafts._iso(entry["ts"]), "missing": full is None}
        if full is not None:
            entry.update(folder=full["folder"], uid=str(full["uid"]))
            base.update(folder=entry["folder"], uid=entry["uid"], subject=full.get("subject") or "",
                        text=textutil.strip_quotes(full.get("text") or ""), attachments=full.get("attachments") or [])
        out.append(base)
    return out


def mails_of(contact: str, mail=None) -> dict:
    """The newest mails of a customer with their texts, oldest first."""
    found = _need(contact)
    entries = sorted(found["mails"], key=lambda m: m["ts"])
    shown = [dict(e) for e in entries[-MAX_SHOWN:]]
    before = [dict(e) for e in shown]
    out = _read(found, shown, mail or mailcore)
    if shown != before:  # moved to another folder in the meantime
        with _lock(contact):
            fresh = _load(contact)
            if fresh:
                places = {e["key"]: e for e in shown}
                for entry in fresh["mails"]:
                    place = places.get(entry["key"])
                    if place:
                        entry.update(folder=place["folder"], uid=place["uid"])
                drafts.write_json(_path(contact), fresh)
    return {"mails": out, "older": len(entries) - len(shown)}


def picture(contact: str, mail_id: str, index: int, mail=None) -> dict:
    """One picture of a mail in a customer file. ``mail_id`` comes from ``mails_of``."""
    mail, found = mail or mailcore, _need(contact)
    entry = next((m for m in found["mails"] if drafts.fingerprint(m["key"]) == mail_id), None)
    if not entry:
        raise ContactError("Unknown mail.")
    raw = _copy(contact, entry["key"])
    return mail.picture(raw, index) if raw else mail.mail_image(entry["uid"], entry["folder"], index)


def orders_of(contact: str, shopify_factory=None) -> dict:
    """The orders of a customer, live from Shopify, with the same check of who they belong to as for a reply."""
    found = _need(contact)
    client = (shopify_factory or _shopify)()
    if client is None:
        return {"available": False, "orders": [], "withheld": [], "recent_only": False}
    own = orders.lookup([], found["address"], client)
    names = {o["name"] for o in own["orders"]}
    asked = [n for c in found["cases"] for n in c["orders"] if n not in names]
    confirmed = drafts.default_store().confirmed_orders({"from_addr": found["address"]})
    # The numbers the customer has written in a mail. Orders of other people stay out, only their number is shown.
    named = orders.lookup(list(dict.fromkeys(asked))[-5:], found["address"], client, confirmed=confirmed) if asked \
        else {"orders": [], "withheld_numbers": [], "error": None}
    if own["error"] or named["error"]:
        raise ContactError("Shopify: " + str(own["error"] or named["error"]))
    days = replies.order_deadlines(runtime.settings())
    rows = [{**{k: v for k, v in o.items() if k != "customer_name"}, **replies.order_stage(o, days)}
            for o in [*own["orders"], *(o for o in named["orders"] if o["name"] not in names)]]
    info = client.token_info() if hasattr(client, "token_info") else {}
    return {"available": True, "orders": rows, "withheld": named["withheld_numbers"],
            "recent_only": bool(info.get("scope")) and "read_all_orders" not in info["scope"]}


# ------------------------------------------------------------------- history for the reply

def _without_signature(text: str, settings: dict) -> str:
    signature = settings.get("signature")
    lines = str((signature if isinstance(signature, dict) else {}).get("text") or "").strip().splitlines()
    if not lines:
        return text
    at = re.search(r"^\s*" + re.escape(lines[0].strip()) + r"\s*$", text, re.M)
    return text[:at.start()].rstrip() if at else text


def _timestamp(mail: dict) -> float:
    try:
        then = datetime.fromisoformat(str(mail.get("date")))
        return (then if then.tzinfo else then.replace(tzinfo=timezone.utc)).timestamp()
    except ValueError:
        return time.time()


def history(mail: dict, reader=None) -> list[dict]:
    """The last mails of the same case before this one, for the model that writes the reply.

    Only if the answer goes back to the address the mail came from: with a forged sender and another Reply-To the reply
    could carry somebody else's conversation. The shop owner's note and outcome are never part of it."""
    sender, reply_to = drafts._sender(mail)
    if not sender or sender != reply_to or not started():
        return []
    contact = _load(contact_id(sender))
    if not contact:
        return []
    settings = runtime.settings()
    key = _key(mail)
    entry = next((m for m in contact["mails"] if m["key"] == key), None)
    if entry:
        ts, case_id = entry["ts"], entry["case"]
    else:  # not read in yet
        ts = _timestamp(mail)
        topic, numbers = _sorted_mail(mail, settings)
        case = _find_case(contact, {**mail, "ts": ts}, numbers, topic)
        if case is None:
            return []
        case_id = case["id"]
    earlier = [dict(m) for m in _mails(contact, case_id) if m["ts"] < ts and m["key"] != key]
    out = []
    for m in _read(contact, earlier[-HISTORY_MAILS:], reader or mailcore):
        if m["missing"]:
            continue
        text = m["text"] if m["dir"] == "in" else _without_signature(m["text"], settings)
        out.append({"from": "customer" if m["dir"] == "in" else "shop", "date": m["at"][:10],
                    "text": text[:HISTORY_TEXT] + (" [... shortened]" if len(text) > HISTORY_TEXT else ""),
                    "attachments": [a["name"] for a in m["attachments"] if not a.get("nameless")]})
    return out
