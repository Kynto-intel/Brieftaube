import os
import threading
import time

import pytest

from brieftaube import drafts


@pytest.fixture
def store(tmp_path):
    return drafts.Store(tmp_path / "data")


def test_lifecycle(store):
    d = store.create(to="kunde@example.org", subject="Re: Frage", body="Hallo")
    assert drafts.valid_id(d["id"]) and d["status"] == "draft"
    store.update(d["id"], body="Hallo Kunde")
    assert store.get(d["id"])["body"] == "Hallo Kunde"
    store.begin_send(d["id"])
    with pytest.raises(drafts.DraftError):
        store.update(d["id"], body="zu spät")
    with pytest.raises(drafts.DraftError):
        store.begin_send(d["id"])
    sent = store.finish_send(d["id"], {"saved_to_sent": True})
    assert sent["status"] == "sent" and sent["sent_at"] and sent["after_send"]["saved_to_sent"]
    with pytest.raises(drafts.DraftError):
        store.discard(d["id"])


def test_fail_send_returns_to_draft(store):
    d = store.create(to="a@example.org", subject="s", body="b")
    store.begin_send(d["id"])
    failed = store.fail_send(d["id"], "SMTP down")
    assert failed["status"] == "draft" and failed["error"] == "SMTP down"
    store.begin_send(d["id"])  # can be retried


def test_discarded_cannot_be_sent(store):
    d = store.create(to="a@example.org", subject="s", body="b")
    store.discard(d["id"])
    with pytest.raises(drafts.DraftError):
        store.begin_send(d["id"])


def test_parallel_begin_send_only_one_wins(store):
    d = store.create(to="a@example.org", subject="s", body="b")
    wins, errors = [], []

    def go():
        try:
            store.begin_send(d["id"])
            wins.append(1)
        except drafts.DraftError:
            errors.append(1)

    threads = [threading.Thread(target=go) for _ in range(12)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(wins) == 1 and len(errors) == 11


def test_stale_lock_file_of_crashed_process_is_ignored(store):
    d = store.create(to="a@example.org", subject="s", body="b")
    lock = store.drafts_dir / f".{d['id']}.lock"
    lock.write_text("other")
    old = time.time() - 1000
    os.utime(lock, (old, old))
    store.begin_send(d["id"])  # stale lock from a crashed process does not block forever
    assert store.get(d["id"])["status"] == "sending"


@pytest.mark.parametrize("bad", ["", "../x", "A" * 32, "0" * 31, None, "0" * 32 + "\n"])
def test_invalid_ids(store, bad):
    with pytest.raises(drafts.DraftError):
        store.get(bad)
    assert store.get_case(bad) is None


def test_unknown_draft(store):
    with pytest.raises(drafts.DraftError):
        store.get("0" * 32)


def test_body_limit(store):
    with pytest.raises(drafts.DraftError):
        store.create(to="a@example.org", subject="s", body="x" * (drafts.MAX_BODY + 1))


def test_cases_roundtrip(store):
    cid = store.save_case({"reply": {"to": "a@example.org"}})
    assert store.get_case(cid)["reply"]["to"] == "a@example.org"


def test_cleanup_removes_only_old_finished(store, monkeypatch):
    keep = store.create(to="a@example.org", subject="s", body="open draft")
    old_sent = store.create(to="a@example.org", subject="s", body="b")
    store.begin_send(old_sent["id"])
    store.finish_send(old_sent["id"])
    case_id = store.save_case({"reply": {}})
    real_now = time.time()
    monkeypatch.setattr(drafts, "_now", lambda: real_now + 20 * 86400)
    case_path = store.cases_dir / f"{case_id}.json"
    os.utime(case_path, (real_now, real_now))
    removed = store.cleanup()
    assert removed == 2
    assert store.get(keep["id"])["status"] == "draft"
    with pytest.raises(drafts.DraftError):
        store.get(old_sent["id"])


# ------------------------------------------------------------------ one draft per mail

SRC = {"uid": "42", "folder": "INBOX"}
REPLY = {"to": "a@example.org", "subject": "Re: x", "body": "Hallo", "in_reply_to": "<m@example.org>", "source": SRC}


def _statuses(store):
    return sorted(d["status"] for d in store._all_drafts())


def test_second_draft_for_same_mail_is_refused(store):
    first = store.create_unique(**REPLY)
    with pytest.raises(drafts.DraftExists) as e:
        store.create_unique(**REPLY)
    assert e.value.draft["id"] == first["id"] and _statuses(store) == ["draft"]


def test_same_mail_in_another_folder_is_recognised(store):
    store.create_unique(**REPLY)
    with pytest.raises(drafts.DraftExists):
        store.create_unique(**{**REPLY, "source": {"uid": "7", "folder": "Archiv"}})
    store.create_unique(**{**REPLY, "source": {"uid": "43", "folder": "INBOX"}, "in_reply_to": "<other@example.org>"})
    assert _statuses(store) == ["draft", "draft"]


def test_replace_discards_all_open_drafts(store):
    store.create(**REPLY); store.create(**REPLY)  # duplicates from before the rule
    new = store.create_unique(replace_existing=True, **REPLY)
    assert _statuses(store) == ["discarded", "discarded", "draft"] and store.get(new["id"])["status"] == "draft"


def test_replace_with_too_long_body_keeps_old_draft(store):
    store.create_unique(**REPLY)
    with pytest.raises(drafts.DraftError):
        store.create_unique(replace_existing=True, **{**REPLY, "body": "x" * (drafts.MAX_BODY + 1)})
    assert _statuses(store) == ["draft"]


def test_discarded_frees_the_mail_and_sent_or_sending_block(store):
    d = store.create_unique(**REPLY)
    store.discard(d["id"])
    d = store.create_unique(**REPLY)
    store.begin_send(d["id"])
    for replace in (False, True):
        with pytest.raises(drafts.DraftExists):
            store.create_unique(replace_existing=replace, **REPLY)
    store.finish_send(d["id"])
    with pytest.raises(drafts.DraftExists):
        store.create_unique(**REPLY)
    store.create_unique(replace_existing=True, **REPLY)
    assert _statuses(store) == ["discarded", "draft", "sent"]


def test_new_mail_without_source(store):
    new = {"to": "a@example.org", "subject": "Hallo", "body": "x"}
    d = store.create_unique(**new)
    with pytest.raises(drafts.DraftExists):
        store.create_unique(**{**new, "to": "A@example.org"})
    store.create_unique(**{**new, "subject": "Anderes"})
    store.begin_send(d["id"]); store.finish_send(d["id"])
    store.create_unique(**new)


def test_parallel_create_only_one_wins(store):
    import threading
    results = []

    def run():
        try:
            store.create_unique(**REPLY); results.append("ok")
        except drafts.DraftExists:
            results.append("exists")

    threads = [threading.Thread(target=run) for _ in range(8)]
    [t.start() for t in threads]; [t.join() for t in threads]
    assert results.count("ok") == 1 and _statuses(store) == ["draft"]


def test_reading_while_writing_never_fails(store):
    """Windows refuses to replace or open a file that another thread uses at that moment."""
    d = store.create(to="a@example.org", subject="s", body="b")
    problems, done = [], threading.Event()

    def read():
        while not done.is_set():
            try:
                store.get(d["id"])
                if len(store.list()) != 1:
                    problems.append("missing in the list")
            except Exception as exc:
                problems.append(repr(exc))
            time.sleep(0.001)

    threads = [threading.Thread(target=read) for _ in range(3)]
    [t.start() for t in threads]
    try:
        for i in range(150):
            store.update(d["id"], body=f"Text {i}")
    except Exception as exc:
        problems.append(f"write: {exc!r}")
    finally:
        done.set()
        [t.join() for t in threads]
    assert not problems, problems[:3]
    assert store.get(d["id"])["body"] == "Text 149"


def test_busy_file_is_tried_again_but_not_forever(monkeypatch):
    calls = []

    def busy_twice():
        calls.append(1)
        if len(calls) < 3:
            raise PermissionError("in use")
        return "ok"
    assert drafts.patient(busy_twice) == "ok" and len(calls) == 3

    def always_busy():
        raise PermissionError("in use")
    with pytest.raises(PermissionError):
        drafts.patient(always_busy, wait=0.05)
