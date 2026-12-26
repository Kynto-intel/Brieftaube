"""Server-side store for reply cases and mail drafts (JSON files in the plugin data folder).

A draft moves draft -> sending -> sent, or draft -> discarded. Only a draft in status "draft" can
be sent, and the switch to "sending" happens under a lock (thread lock plus an exclusive lock file
for other processes), so a draft is never sent twice. ``create_unique`` keeps one draft per mail.
"""

from __future__ import annotations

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


def new_id() -> str:
    return uuid.uuid4().hex


def valid_id(value) -> bool:
    return isinstance(value, str) and bool(_ID_RE.match(value))


def _now() -> float:
    return time.time()


def _iso(ts: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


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
        tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, path)

    @staticmethod
    def _read(path: Path) -> dict | None:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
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
                draft = json.loads(path.read_text(encoding="utf-8"))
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

    def create_unique(self, *, replace_existing: bool = False, **fields) -> dict:
        """Like ``create``, but refuses with :class:`DraftExists` when the mail already has a draft.
        ``replace_existing`` discards open drafts first; a draft being sent right now always refuses."""
        to = str(fields.get("to") or "").strip()
        subject = str(fields.get("subject") or "").strip()
        with _LOCK, self._file_lock("create"):
            known = self._same_mail(to=to, subject=subject, source=fields.get("source"),
                                    in_reply_to=str(fields.get("in_reply_to") or ""))
            sending = [d for d in known if d["status"] == "sending"]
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
        return sorted(self._all_drafts(), key=lambda d: d.get("created_ts") or 0, reverse=True)

    def get(self, draft_id: str) -> dict:
        draft = self._read(self._path(self.drafts_dir, draft_id))
        if draft is None:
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
            if to is not None:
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
            draft["status"] = "discarded"
            return self._save(draft)

    def begin_send(self, draft_id: str) -> dict:
        """Switch draft -> sending. Raises unless the draft is in status "draft"."""
        with _LOCK, self._file_lock(draft_id):
            draft = self.get(draft_id)
            if draft["status"] != "draft":
                raise DraftError(f"Draft cannot be sent (status: {draft['status']}).")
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
                draft = json.loads(path.read_text(encoding="utf-8"))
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
                    draft = json.loads(path.read_text(encoding="utf-8"))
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
