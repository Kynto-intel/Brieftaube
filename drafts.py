"""Server-side store for reply cases and mail drafts (JSON files in the plugin data folder).

A draft moves draft -> sending -> sent, or draft -> discarded. Only a draft in status "draft" can
be sent, and the switch to "sending" happens under a lock (thread lock plus an exclusive lock file
for other processes), so a draft is never sent twice. ``create_unique`` keeps one draft per mail.
A test draft (``case_summary.test``) can only go to the admin address the test mail came from.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

STATUSES = ("draft", "sending", "sent", "discarded")
RETENTION_DAYS = 14
MAX_BODY = 50_000
# A new version that takes longer than this was cut off, for example by a restart of Hermes.
REWRITE_STALE = 10 * 60
_ID_RE = re.compile(r"^[0-9a-f]{32}$")
_LOCK = threading.RLock()


class DraftError(Exception):
    """A draft operation is not allowed (wrong status, unknown id, invalid input)."""


class LockBusy(DraftError):
    """Someone else holds the lock."""


class DraftExists(DraftError):
    """There already is a draft for this mail; ``draft`` is the existing one."""

    def __init__(self, draft: dict):
        super().__init__(f"A draft for this mail already exists (status: {draft['status']}).")
        self.draft = draft


def patient(action, wait: float = 2):
    """Run a file operation, again for a moment if the file is in use: Windows refuses to replace a file that
    another thread or program is reading, and to open one that is being replaced."""
    deadline = time.monotonic() + wait
    while True:
        try:
            return action()
        except PermissionError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.01)


def read_json(path: Path):
    return json.loads(patient(lambda: path.read_text(encoding="utf-8")))


def write_json(path: Path, data: dict) -> None:
    write_bytes(path, json.dumps(data, ensure_ascii=False, indent=1).encode("utf-8"))


def write_bytes(path: Path, data: bytes) -> None:
    """Replace the whole file at once, so nobody ever reads half of it."""
    tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        tmp.write_bytes(data)
        patient(lambda: os.replace(tmp, path))
    finally:
        tmp.unlink(missing_ok=True)


@contextmanager
def file_lock(path: Path, stale: float = 120, wait: float = 10):
    """Exclusive lock between processes. Yields a function that keeps a long-held lock alive. A lock
    older than ``stale`` seconds belongs to a crashed process and is taken over."""
    path.parent.mkdir(parents=True, exist_ok=True)
    deadline = _now() + wait
    while True:
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except (FileExistsError, PermissionError):  # Windows: PermissionError while it is being deleted
            try:
                if _now() - path.stat().st_mtime > stale:
                    path.unlink(missing_ok=True)
                    continue
            except (FileNotFoundError, PermissionError):
                pass
            if _now() > deadline:
                raise LockBusy("Busy, try again.") from None
            time.sleep(0.05)
    try:
        yield lambda: os.utime(path)
    finally:
        os.close(fd)
        path.unlink(missing_ok=True)


def fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:32]


def new_id() -> str:
    return uuid.uuid4().hex


def is_rewriting(draft: dict) -> bool:
    state = draft.get("rewrite") or {}
    return state.get("state") == "running" and _now() - (state.get("started_ts") or 0) < REWRITE_STALE


def rewrite_error(draft: dict) -> str:
    state = draft.get("rewrite") or {}
    if not state or is_rewriting(draft):
        return ""
    return state.get("error") or "It was interrupted."


def test_recipient(draft: dict) -> str:
    """The only address a test draft may go to; empty for a normal draft."""
    summary = draft.get("case_summary") or {}
    return str(summary.get("test_to") or "") if summary.get("test") else ""


def _check_recipient(draft: dict, to: str) -> None:
    summary = draft.get("case_summary") or {}
    if summary.get("test") and (not test_recipient(draft) or to.strip().casefold() != test_recipient(draft).casefold()):
        raise DraftError(f"This is a test draft. It can only go to your admin address {test_recipient(draft)}.")


def _check_idle(draft: dict) -> None:
    if is_rewriting(draft):
        raise DraftError("A new version is being written. Wait until it is done.")


def valid_id(value) -> bool:
    return isinstance(value, str) and bool(_ID_RE.match(value))


def _now() -> float:
    return time.time()


def _iso(ts: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def _sender(mail: dict) -> list[str]:
    sender = str(mail.get("from_addr") or "").strip().casefold()
    return [sender, str(mail.get("reply_to_addr") or "").strip().casefold() or sender]


class Store:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.drafts_dir = self.root / "drafts"
        self.cases_dir = self.root / "cases"

    # ------------------------------------------------------------------ files
    def _path(self, folder: Path, item_id: str) -> Path:
        if not valid_id(item_id):
            raise DraftError("Invalid id.")
        return folder / f"{item_id}.json"

    @staticmethod
    def _write(path: Path, data: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        write_json(path, data)

    @staticmethod
    def _read(path: Path) -> dict | None:
        try:
            return read_json(path)
        except FileNotFoundError:
            return None
        except (OSError, ValueError) as exc:
            raise DraftError(f"Stored item is unreadable: {exc}") from None

    def _file_lock(self, item_id: str):
        """Exclusive cross-process lock for one draft."""
        return file_lock(self.drafts_dir / f".{item_id}.lock")

    # ------------------------------------------------------------------ cases
    def save_case(self, case: dict) -> str:
        case_id = case.get("case_id") or new_id()
        case["case_id"] = case_id
        case.setdefault("created_at", _iso(_now()))
        with _LOCK:
            self._write(self._path(self.cases_dir, case_id), case)
        return case_id

    def get_case(self, case_id: str) -> dict | None:
        if not valid_id(case_id):
            return None
        return self._read(self._path(self.cases_dir, case_id))

    # ----------------------------------------------------------------- drafts
    def create(self, *, to: str, subject: str, body: str, in_reply_to: str = "",
               references: str = "", source: dict | None = None, case_id: str = "",
               case_summary: dict | None = None, origin: str = "") -> dict:
        body = str(body or "")
        if len(body) > MAX_BODY:
            raise DraftError(f"The text is longer than {MAX_BODY} characters.")
        now = _now()
        draft = {
            "id": new_id(),
            "status": "draft",
            "to": str(to or "").strip(),
            "subject": str(subject or "").strip(),
            "body": body,
            "in_reply_to": str(in_reply_to or ""),
            "references": str(references or ""),
            "source": source or None,
            "case_id": case_id or "",
            "case_summary": case_summary or None,
            "origin": origin,  # "auto": written by the automatic run
            "created_at": _iso(now),
            "updated_at": _iso(now),
            "created_ts": now,
            "updated_ts": now,
            "sent_at": None,
            "error": "",
            "after_send": None,
        }
        with _LOCK:
            self._write(self._path(self.drafts_dir, draft["id"]), draft)
        return draft

    def _all_drafts(self) -> list[dict]:
        out = []
        for path in list(self.drafts_dir.glob("*.json")):
            try:
                draft = read_json(path)
            except (OSError, ValueError):
                continue
            if isinstance(draft, dict) and draft.get("status") in STATUSES:
                out.append(draft)
        return out

    def _same_mail(self, *, to: str, subject: str, in_reply_to: str, source: dict | None) -> list[dict]:
        """Drafts that answer the same mail, newest first, without discarded ones. A new mail (no
        source) counts as the same while an open draft has the same recipient and subject."""
        uid = str((source or {}).get("uid") or "")
        folder = str((source or {}).get("folder") or "INBOX")
        out = []
        for d in self._all_drafts():
            if d["status"] == "discarded":
                continue
            src = d.get("source") or {}
            if uid or in_reply_to:
                same = bool(uid) and str(src.get("uid") or "") == uid and str(src.get("folder") or "INBOX") == folder
                same = same or (bool(in_reply_to) and d.get("in_reply_to") == in_reply_to)
            else:
                same = (d["status"] != "sent" and d.get("to", "").casefold() == to.casefold()
                        and d.get("subject", "").casefold() == subject.casefold())
            if same:
                out.append(d)
        return sorted(out, key=lambda d: d.get("created_ts") or 0, reverse=True)

    def create_unique(self, *, replace_existing: bool = False, after_sent: bool = False, **fields) -> dict:
        """Like ``create``, but refuses with :class:`DraftExists` when the mail already has a draft.
        ``replace_existing`` discards open drafts first; a draft being sent right now always refuses.
        ``after_sent``: the user wants another reply to a mail that was already answered."""
        to = str(fields.get("to") or "").strip()
        subject = str(fields.get("subject") or "").strip()
        with _LOCK, self._file_lock("create"):
            known = self._same_mail(to=to, subject=subject, source=fields.get("source"),
                                    in_reply_to=str(fields.get("in_reply_to") or ""))
            if after_sent:
                known = [d for d in known if d["status"] != "sent"]
            sending = [d for d in known if d["status"] == "sending" or is_rewriting(d)]
            if sending:
                raise DraftExists(sending[0])
            if known and not replace_existing:
                raise DraftExists(next((d for d in known if d["status"] == "draft"), known[0]))
            if len(str(fields.get("body") or "")) > MAX_BODY:  # check before anything is discarded
                raise DraftError(f"The text is longer than {MAX_BODY} characters.")
            for d in known:
                if d["status"] == "draft":
                    self.discard(d["id"])
            return self.create(**fields)

    def list(self) -> list[dict]:
        """All drafts, newest first."""
        return sorted((d for d in self._all_drafts() if not d.get("deleted")), key=lambda d: d.get("created_ts") or 0, reverse=True)

    def get(self, draft_id: str) -> dict:
        draft = self._read(self._path(self.drafts_dir, draft_id))
        if draft is None or draft.get("deleted"):
            raise DraftError("Draft not found.")
        return draft

    def _save(self, draft: dict) -> dict:
        now = _now()
        draft["updated_at"] = _iso(now)
        draft["updated_ts"] = now
        self._write(self._path(self.drafts_dir, draft["id"]), draft)
        return draft

    def update(self, draft_id: str, *, to=None, subject=None, body=None) -> dict:
        with _LOCK, self._file_lock(draft_id):
            draft = self.get(draft_id)
            if draft["status"] != "draft":
                raise DraftError(f"Draft cannot be edited (status: {draft['status']}).")
            _check_idle(draft)
            if to is not None:
                _check_recipient(draft, str(to))
                draft["to"] = str(to).strip()
            if subject is not None:
                draft["subject"] = str(subject).strip()
            if body is not None:
                if len(str(body)) > MAX_BODY:
                    raise DraftError(f"The text is longer than {MAX_BODY} characters.")
                draft["body"] = str(body)
            draft["error"] = ""
            return self._save(draft)

    def discard(self, draft_id: str) -> dict:
        with _LOCK, self._file_lock(draft_id):
            draft = self.get(draft_id)
            if draft["status"] != "draft":
                raise DraftError(f"Draft cannot be discarded (status: {draft['status']}).")
            _check_idle(draft)
            draft["status"] = "discarded"
            return self._save(draft)

    def delete(self, draft_ids) -> dict:
        """Delete drafts for good. Of a sent one only an empty entry stays until the normal cleanup, so its
        mail still counts as answered. A draft that is being sent stays. Returns {"deleted", "kept"}."""
        deleted, kept = [], []
        for draft_id in draft_ids:
            path = self._path(self.drafts_dir, draft_id)
            with _LOCK, self._file_lock(draft_id):
                draft = self._read(path)
                if draft is None or draft.get("deleted"):
                    continue
                if draft["status"] == "sending" and _now() - (draft.get("updated_ts") or 0) < REWRITE_STALE:
                    kept.append(draft_id)
                    continue
                if draft["status"] in ("sent", "sending"):  # an unconfirmed one may have gone out
                    self._save({k: draft.get(k) for k in ("id", "in_reply_to", "source", "created_ts")}
                               | {"status": "sent", "deleted": True})
                else:
                    path.unlink(missing_ok=True)
                deleted.append(draft_id)
        return {"deleted": deleted, "kept": kept}

    # ------------------------------------------------------------ a new version
    def confirm_orders(self, draft_id: str, numbers, mail: dict) -> None:
        """The shop owner says these withheld orders belong to the sender of this mail."""
        with _LOCK, self._file_lock(draft_id):
            draft = self.get(draft_id)
            held = (draft.get("case_summary") or {}).get("withheld_numbers") or []
            numbers = [n for n in held if n in (numbers or [])]
            if numbers:
                old = (draft.get("confirmed") or {}).get("orders") or []
                draft["confirmed"] = {"sender": _sender(mail), "orders": [*old, *(n for n in numbers if n not in old)]}
                self._save(draft)

    def confirmed_orders(self, mail: dict) -> list[str]:
        """Orders assigned to the sender of this mail, in this or an earlier draft. A different Reply-To does not
        count: with a forged sender the answer would leave with someone else's order."""
        found = [d["confirmed"] for d in self._all_drafts() if isinstance(d.get("confirmed"), dict)]
        return [n for c in found if c.get("sender") == _sender(mail) for n in c.get("orders") or []]

    def begin_rewrite(self, draft_id: str, answers=None) -> dict:
        """Mark a draft as being written again. A discarded one is open again from here on. ``answers``: what the shop
        owner has checked. It stays with the draft, so the next version knows it too."""
        with _LOCK, self._file_lock("create"), self._file_lock(draft_id):
            draft = self.get(draft_id)
            if draft["status"] not in ("draft", "discarded"):
                raise DraftError(f"Draft cannot be written again (status: {draft['status']}).")
            _check_idle(draft)
            if not (draft.get("source") or {}).get("uid"):
                raise DraftError("This draft does not answer a mail, so there is nothing to write it from.")
            others = [d for d in self._same_mail(to=draft["to"], subject=draft["subject"], source=draft["source"],
                                                 in_reply_to=draft.get("in_reply_to") or "") if d["id"] != draft_id]
            if draft["status"] == "discarded" and others:
                raise DraftExists(others[0])
            draft["status"] = "draft"
            draft["error"] = ""
            if answers is not None:
                draft["answers"] = answers
            draft["rewrite"] = {"state": "running", "token": new_id(), "started_ts": _now()}
            return self._save(draft)

    def _own_rewrite(self, draft_id: str, token: str) -> dict | None:
        """The draft, if this run still owns it (not deleted, not started again in the meantime)."""
        draft = self._read(self._path(self.drafts_dir, draft_id))
        if not draft or draft.get("status") != "draft" or (draft.get("rewrite") or {}).get("token") != token:
            return None
        return draft

    def finish_rewrite(self, draft_id: str, token: str, *, body: str, case_id: str, case_summary: dict,
                       subject: str = "") -> dict | None:
        """``subject`` empty: the draft keeps the one it has."""
        with _LOCK, self._file_lock(draft_id):
            draft = self._own_rewrite(draft_id, token)
            if draft is None:
                return None
            if draft["body"].strip():
                draft.update(previous_body=draft["body"], previous_subject=draft["subject"])
            draft.update(body=body, subject=subject.strip() or draft["subject"], case_id=case_id,
                         case_summary=case_summary, rewrite=None)
            draft["to"] = test_recipient(draft) or draft["to"]
            return self._save(draft)

    def fail_rewrite(self, draft_id: str, token: str, error: str) -> None:
        with _LOCK, self._file_lock(draft_id):
            draft = self._own_rewrite(draft_id, token)
            if draft is not None:
                draft["rewrite"] = {"state": "failed", "error": str(error)[:300]}
                self._save(draft)

    def swap_previous(self, draft_id: str) -> dict:
        """Back to the text before the last new version; calling it again returns to the new one."""
        with _LOCK, self._file_lock(draft_id):
            draft = self.get(draft_id)
            if draft["status"] != "draft" or not draft.get("previous_body"):
                raise DraftError("There is no earlier version.")
            _check_idle(draft)
            draft["body"], draft["previous_body"] = draft["previous_body"], draft["body"]
            if draft.get("previous_subject"):  # drafts of older versions have none
                draft["subject"], draft["previous_subject"] = draft["previous_subject"], draft["subject"]
            return self._save(draft)

    def begin_send(self, draft_id: str) -> dict:
        """Switch draft -> sending. Raises unless the draft is in status "draft"."""
        with _LOCK, self._file_lock(draft_id):
            draft = self.get(draft_id)
            if draft["status"] != "draft":
                raise DraftError(f"Draft cannot be sent (status: {draft['status']}).")
            _check_idle(draft)
            _check_recipient(draft, draft["to"])
            if not draft["body"].strip():
                raise DraftError("The draft has no text yet.")
            draft["status"] = "sending"
            draft["error"] = ""
            return self._save(draft)

    def finish_send(self, draft_id: str, after_send: dict | None = None,
                    signature: dict | None = None) -> dict:
        with _LOCK, self._file_lock(draft_id):
            draft = self.get(draft_id)
            draft["status"] = "sent"
            draft["sent_at"] = _iso(_now())
            draft["after_send"] = after_send or None
            draft["signature"] = signature or None  # what was appended: {text, logo}
            return self._save(draft)

    def fail_send(self, draft_id: str, error: str) -> dict:
        """Sending failed before the server accepted the mail: back to "draft" with the error."""
        with _LOCK, self._file_lock(draft_id):
            draft = self.get(draft_id)
            draft["status"] = "draft"
            draft["error"] = str(error)[:500]
            return self._save(draft)

    def source_status(self) -> dict[tuple[str, str], str]:
        """Best draft status per source mail ``(uid, folder)``: sent > sending > draft. Discarded
        drafts are ignored, so a mail whose draft was thrown away counts as unanswered again."""
        rank = {"draft": 1, "sending": 2, "sent": 3}
        out: dict[tuple[str, str], str] = {}
        for path in list(self.drafts_dir.glob("*.json")):
            try:
                draft = read_json(path)
            except (OSError, ValueError):
                continue
            source = draft.get("source") or {}
            status = draft.get("status")
            if not source.get("uid") or status not in rank:
                continue
            key = (str(source["uid"]), str(source.get("folder") or "INBOX"))
            if rank[status] > rank.get(out.get(key, ""), 0):
                out[key] = status
        return out

    def cleanup(self, days: int = RETENTION_DAYS) -> int:
        """Delete sent/discarded drafts and cases older than ``days``. Returns the number removed."""
        limit = _now() - days * 86400
        removed = 0
        with _LOCK:
            for path in list(self.drafts_dir.glob("*.json")):
                try:
                    draft = read_json(path)
                except (OSError, ValueError):
                    continue
                if draft.get("status") in ("sent", "discarded") and draft.get("updated_ts", 0) < limit:
                    path.unlink(missing_ok=True)
                    removed += 1
            for path in list(self.cases_dir.glob("*.json")):
                try:
                    if path.stat().st_mtime < limit:
                        path.unlink(missing_ok=True)
                        removed += 1
                except OSError:
                    continue
        return removed


def default_store() -> Store:
    from . import runtime

    return Store(runtime.data_dir())
