"""Mailbox core: IMAP and SMTP for any provider, Python standard library only.

Shared by tools.py (agent tools) and dashboard/plugin_api.py (desktop backend). The account comes
from the BRIEFTAUBE_* values in the profile .env (see providers.py).
"""

from __future__ import annotations

import base64
import calendar
import imaplib
import re
import smtplib
import ssl
import time
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from datetime import timezone
from email.utils import formatdate, getaddresses, make_msgid, parseaddr, parsedate_to_datetime
from html.parser import HTMLParser

from . import providers, replies, runtime
from .providers import MailConfigError

TIMEOUT = 30
IMAGE_MAX = 12_000_000

__all__ = [
    "MailConfigError", "MailConnectionError", "config", "check_config", "test_connection",
    "list_folders", "list_mails", "read_mail", "fetch_messages", "move_mail_to_trash",
    "headers_after", "read_known", "mail_image", "picture",
    "build_message", "send_message", "send_mail", "save_to_sent", "mark_answered", "status",
]


class MailConnectionError(Exception):
    """Connecting to the server or an IMAP/SMTP command failed."""


# ----------------------------------------------------------------------------- configuration

def config() -> dict:
    return providers.from_env(runtime.env_value, save_sent_copy=runtime.setting("save_sent_copy"))


def check_config(cfg: dict | None = None) -> dict:
    cfg = cfg or config()
    missing = providers.missing_fields(cfg)
    return {
        "ok": not missing,
        "missing": missing,
        "provider": cfg["provider"],
        "address": cfg["address"],
        "imap_host": cfg["imap_host"],
        "smtp_host": cfg["smtp_host"],
    }


def _require(cfg: dict) -> None:
    missing = providers.missing_fields(cfg)
    if missing:
        raise MailConfigError(
            "Mail account is not set up (missing: " + ", ".join(missing) + "). "
            "Open the Brieftaube setup page or set the BRIEFTAUBE_MAIL_* values in the profile .env."
        )


def _clean_error(exc: Exception) -> str:
    text = str(exc) or exc.__class__.__name__
    if isinstance(text, bytes):
        text = text.decode("utf-8", "replace")
    return re.sub(r"\s+", " ", text)[:300]


# ---------------------------------------------------------------------------------- IMAP/SMTP

def _imap(cfg: dict) -> imaplib.IMAP4:
    _require(cfg)
    ctx = ssl.create_default_context()
    try:
        if cfg["imap_security"] == "ssl":
            m = imaplib.IMAP4_SSL(cfg["imap_host"], cfg["imap_port"], ssl_context=ctx, timeout=TIMEOUT)
        else:
            m = imaplib.IMAP4(cfg["imap_host"], cfg["imap_port"], timeout=TIMEOUT)
            m.starttls(ssl_context=ctx)
        m.login(cfg["address"], cfg["password"])
    except Exception as e:
        raise MailConnectionError(
            f"IMAP connection to {cfg['imap_host']}:{cfg['imap_port']} failed: {_clean_error(e)}"
        ) from None
    return m


def _smtp(cfg: dict) -> smtplib.SMTP:
    _require(cfg)
    ctx = ssl.create_default_context()
    try:
        if cfg["smtp_security"] == "ssl":
            s = smtplib.SMTP_SSL(cfg["smtp_host"], cfg["smtp_port"], context=ctx, timeout=TIMEOUT)
        else:
            s = smtplib.SMTP(cfg["smtp_host"], cfg["smtp_port"], timeout=TIMEOUT)
            s.ehlo()
            s.starttls(context=ctx)
            s.ehlo()
        s.login(cfg["address"], cfg["password"])
    except Exception as e:
        raise MailConnectionError(
            f"SMTP connection to {cfg['smtp_host']}:{cfg['smtp_port']} failed: {_clean_error(e)}"
        ) from None
    return s


def _close(m) -> None:
    try:
        m.logout()
    except Exception:
        pass


def test_connection(cfg: dict) -> dict:
    """Log in to IMAP and SMTP without sending anything. Never raises."""
    result = {"imap": {"ok": False}, "smtp": {"ok": False}}
    missing = providers.missing_fields(cfg)
    if missing:
        msg = "Missing: " + ", ".join(missing)
        return {"ok": False, "imap": {"ok": False, "error": msg}, "smtp": {"ok": False, "error": msg}}
    try:
        m = _imap(cfg)
        _close(m)
        result["imap"] = {"ok": True}
    except Exception as e:
        result["imap"] = {"ok": False, "error": _clean_error(e)}
    try:
        s = _smtp(cfg)
        try:
            s.quit()
        except Exception:
            pass
        result["smtp"] = {"ok": True}
    except Exception as e:
        result["smtp"] = {"ok": False, "error": _clean_error(e)}
    result["ok"] = result["imap"]["ok"] and result["smtp"]["ok"]
    return result


# ------------------------------------------------------------------------------------ helpers

def _quote(mailbox) -> str:
    """Quote a mailbox name for IMAP when needed."""
    mailbox = "INBOX" if mailbox is None else str(mailbox)
    if re.fullmatch(r"[A-Za-z0-9&+\-._]{1,200}", mailbox):
        return mailbox
    return '"' + mailbox.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _check_uid(uid) -> str:
    uid = str(uid or "").strip()
    if not uid.isdigit():
        raise MailConnectionError("Invalid mail uid.")
    return uid


def _imap_utf7_decode(text: str) -> str:
    """Decode modified UTF-7 (RFC 3501) folder names for display."""
    out = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == "&":
            j = text.find("-", i)
            if j == -1:
                out.append(text[i:])
                break
            seg = text[i + 1 : j]
            if seg == "":
                out.append("&")
            else:
                try:
                    encoded = seg.replace(",", "/")
                    encoded += "=" * ((-len(encoded)) % 4)
                    out.append(base64.b64decode(encoded).decode("utf-16-be"))
                except Exception:
                    out.append(text[i : j + 1])
            i = j + 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def _unquote(raw: str) -> str:
    """Mailbox name (last token) of a LIST response line."""
    mm = re.search(r'"((?:[^"\\]|\\.)*)"\s*$', raw)
    if mm:
        return re.sub(r"\\(.)", r"\1", mm.group(1))
    mm = re.search(r"(\S+)\s*$", raw)
    return mm.group(1) if mm else raw.strip()


_ROLE_ATTRS = {
    "\\sent": "sent", "\\drafts": "drafts", "\\trash": "trash",
    "\\junk": "junk", "\\archive": "archive", "\\all": "all",
}
_ROLE_NAMES = {
    "sent": {"sent", "sent items", "sent messages", "sent mail", "gesendet", "gesendete objekte",
             "gesendete elemente", "gesendete nachrichten"},
    "drafts": {"drafts", "draft", "entwürfe", "entwurf"},
    "trash": {"trash", "deleted items", "deleted messages", "papierkorb", "gelöschte elemente",
              "gelöschte objekte", "bin"},
    "junk": {"spam", "junk", "junk e-mail", "junk email", "bulk mail"},
    "archive": {"archive", "archiv"},
}


def _list_entries(m) -> list[dict]:
    typ, data = m.list()
    if typ != "OK":
        raise MailConnectionError("IMAP LIST failed")
    entries = []
    for row in data or []:
        if not row:
            continue
        raw = row.decode("utf-8", "replace") if isinstance(row, bytes) else str(row)
        raw = raw.strip()
        name = _unquote(raw)
        fm = re.match(r"\(([^)]*)\)", raw)
        attrs = {a.lower() for a in (fm.group(1).split() if fm else [])}
        display = _imap_utf7_decode(name)
        role = None
        if name.upper() == "INBOX":
            role = "inbox"
        else:
            for attr, r in _ROLE_ATTRS.items():
                if attr in attrs:
                    role = r
                    break
            if role is None:
                tail = re.split(r"[./]", display.rstrip("./"))[-1].casefold()
                for r, names in _ROLE_NAMES.items():
                    if tail in names:
                        role = r
                        break
        entries.append({"name": name, "display": display, "role": role,
                        "selectable": "\\noselect" not in attrs})
    return entries


def _find_role(m, role: str) -> str | None:
    """Folder for a role: special-use attribute first, then known names."""
    entries = _list_entries(m)
    for e in entries:
        if e["role"] == role and e["selectable"]:
            return e["name"]
    return None


def _unseen_count(m) -> int:
    try:
        typ, data = m.uid("search", None, "UNSEEN")
        if typ == "OK" and data and data[0]:
            return len(data[0].split())
    except Exception:
        pass
    return 0


def _hdr(msg, name, default=""):
    try:
        value = msg.get(name)
        return str(value) if value is not None else default
    except Exception:
        return default


def _date_iso(value):
    if not value:
        return None
    try:
        date = parsedate_to_datetime(str(value))
        # "-0000" means UTC, but Python returns it without a zone, and the page would read it as local time.
        return (date if date.tzinfo else date.replace(tzinfo=timezone.utc)).isoformat()
    except Exception:
        return str(value)


def _part_text(part) -> str:
    try:
        content = part.get_content()
        return content if isinstance(content, str) else ""
    except Exception:
        try:
            raw = part.get_payload(decode=True) or b""
            charset = part.get_content_charset() or "utf-8"
            return raw.decode(charset, "replace")
        except Exception:
            return ""


class _HTMLToText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
        if tag in ("br", "p", "div", "li", "tr", "table", "blockquote"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
        if tag in ("p", "div", "li", "tr", "table", "blockquote"):
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def html_to_text(html: str) -> str:
    p = _HTMLToText()
    try:
        p.feed(html)
        p.close()
        text = "".join(p.parts)
    except Exception:
        text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _is_attachment(part) -> bool:
    """Attached files, and pictures pasted into the text (many phones do that) even if they have no name."""
    return bool(part.get_filename()) or part.get_content_disposition() == "attachment" \
        or part.get_content_maintype() == "image"


def parse_message(raw: bytes, uid: str = "", folder: str = "INBOX", flags: str = "",
                  include_html: bool = False) -> dict:
    """Parse raw RFC 822 bytes into the dict the tools and the case builder use."""
    msg = BytesParser(policy=policy.default).parsebytes(bytes(raw))
    name, addr = parseaddr(_hdr(msg, "From"))
    _, reply_to_addr = parseaddr(_hdr(msg, "Reply-To") or _hdr(msg, "From"))
    text_body = None
    html_body = None
    attachments = []
    for part in msg.walk():
        if part.is_multipart():
            continue
        ctype = part.get_content_type()
        disposition = part.get_content_disposition()
        filename = part.get_filename()
        if _is_attachment(part):
            try:
                size = len(part.get_payload(decode=True) or b"")
            except Exception:
                size = 0
            attachments.append({"name": filename or ctype, "type": ctype, "size": size,
                                **({} if filename or disposition == "attachment" else {"nameless": True})})
        elif disposition != "inline" or ctype in ("text/plain", "text/html"):
            if ctype == "text/plain" and text_body is None:
                text_body = _part_text(part)
            elif ctype == "text/html" and html_body is None:
                html_body = _part_text(part)
    if text_body is None and html_body:
        text_body = html_to_text(html_body)
    return {
        "uid": uid,
        "folder": folder,
        "subject": _hdr(msg, "Subject"),
        "from_name": name or "",
        "from_addr": (addr or "").strip(),
        "reply_to_addr": (reply_to_addr or addr or "").strip(),
        "to": _hdr(msg, "To"),
        "cc": _hdr(msg, "Cc"),
        "date": _date_iso(msg.get("Date")),
        "message_id": _hdr(msg, "Message-ID"),
        "in_reply_to": _hdr(msg, "In-Reply-To"),
        "references": _hdr(msg, "References"),
        "headers": {
            "list_unsubscribe": _hdr(msg, "List-Unsubscribe"),
            "list_id": _hdr(msg, "List-Id"),
            "auto_submitted": _hdr(msg, "Auto-Submitted"),
            "precedence": _hdr(msg, "Precedence"),
            "x_auto_response_suppress": _hdr(msg, "X-Auto-Response-Suppress"),
        },
        "text": text_body or "",
        "html": html_body if include_html else None,
        "attachments": attachments,
        "seen": "\\Seen" in flags,
        "answered": "\\Answered" in flags,
    }


def _fetch_raw(m, uid: str) -> tuple[bytes | None, str]:
    typ, data = m.uid("fetch", uid, "(BODY.PEEK[] FLAGS)")
    raw, flags = None, ""
    for item in data or []:
        if isinstance(item, tuple) and len(item) >= 2:
            meta_s = bytes(item[0]).decode("utf-8", "replace")
            if "BODY" in meta_s:
                raw = item[1]
                fm = re.search(r"FLAGS \(([^)]*)\)", meta_s)
                flags = fm.group(1) if fm else ""
    return raw, flags


# --------------------------------------------------------------------------------- public API

def list_folders() -> dict:
    """Folders with total and unread counts. ``role`` names well-known folders (inbox, sent, ...)."""
    cfg = config()
    m = _imap(cfg)
    try:
        folders = []
        seen = set()
        for e in _list_entries(m):
            if e["name"] in seen:
                continue
            seen.add(e["name"])
            entry = {"name": e["name"], "display": e["display"], "role": e["role"],
                     "total": None, "unread": None}
            if e["selectable"]:
                try:
                    typ, data = m.select(_quote(e["name"]), readonly=True)
                    if typ == "OK" and data and data[0]:
                        entry["total"] = int(data[0])
                        entry["unread"] = _unseen_count(m)
                except Exception:
                    pass
            folders.append(entry)
        folders.sort(key=lambda f: (0 if f["role"] == "inbox" else 1, f["display"].lower()))
        return {"ok": True, "folders": folders}
    finally:
        _close(m)


def _parse_summary_batch(data) -> list[dict]:
    out = []
    seen = set()
    for item in data or []:
        if not isinstance(item, tuple) or len(item) < 2:
            continue
        meta, raw = item[0], item[1]
        if not isinstance(meta, (bytes, bytearray)) or not isinstance(raw, (bytes, bytearray)):
            continue
        meta_s = bytes(meta).decode("utf-8", "replace")
        if "BODY" not in meta_s:
            continue
        um = re.search(r"UID (\d+)", meta_s)
        if not um or um.group(1) in seen:
            continue
        uid = um.group(1)
        seen.add(uid)
        fm = re.search(r"FLAGS \(([^)]*)\)", meta_s)
        flags = fm.group(1) if fm else ""
        sm = re.search(r"RFC822\.SIZE (\d+)", meta_s)
        msg = BytesParser(policy=policy.default).parsebytes(bytes(raw))
        name, addr = parseaddr(_hdr(msg, "From"))
        out.append({
            "uid": uid,
            "subject": _hdr(msg, "Subject"),
            "from_name": name or "",
            "from_addr": addr or "",
            "date": _date_iso(msg.get("Date")),
            "seen": "\\Seen" in flags,
            "answered": "\\Answered" in flags,
            "size": int(sm.group(1)) if sm else None,
        })
    out.sort(key=lambda x: int(x["uid"]), reverse=True)
    return out


def list_mails(folder="INBOX", limit=30, offset=0, unread_only=False) -> dict:
    """List mails of a folder, newest first. Does not mark anything as read."""
    cfg = config()
    folder = "INBOX" if not folder else str(folder)
    limit = max(1, min(int(limit or 30), 200))
    offset = max(0, int(offset or 0))
    m = _imap(cfg)
    try:
        typ, data = m.select(_quote(folder), readonly=True)
        if typ != "OK":
            raise MailConnectionError(f"Folder '{folder}' not found")
        typ, data = m.uid("search", None, "UNSEEN" if unread_only else "ALL")
        if typ != "OK":
            raise MailConnectionError("IMAP search failed")
        uids = data[0].split() if data and data[0] else []
        total = len(uids)
        unread = total if unread_only else _unseen_count(m)
        page = list(reversed(uids))[offset : offset + limit]
        mails = []
        if page:
            typ, data = m.uid(
                "fetch", b",".join(page),
                "(FLAGS BODY.PEEK[HEADER.FIELDS (FROM TO SUBJECT DATE)] RFC822.SIZE)",
            )
            if typ == "OK":
                mails = _parse_summary_batch(data)
        return {"ok": True, "folder": folder, "total": total, "unread": unread, "mails": mails}
    finally:
        _close(m)


def read_mail(uid, folder="INBOX", mark_seen=True, include_html=False) -> dict:
    """Load one mail completely. Marks it as read unless ``mark_seen`` is false."""
    cfg = config()
    uid = _check_uid(uid)
    folder = "INBOX" if not folder else str(folder)
    m = _imap(cfg)
    try:
        typ, _ = m.select(_quote(folder), readonly=not mark_seen)
        if typ != "OK":
            raise MailConnectionError(f"Folder '{folder}' not found")
        raw, flags = _fetch_raw(m, uid)
        if raw is None:
            raise MailConnectionError(f"Mail {uid} not found in {folder}")
        result = parse_message(raw, uid=uid, folder=folder, flags=flags, include_html=include_html)
        if mark_seen and "\\Seen" not in flags:
            try:
                m.uid("store", uid, "+FLAGS", "(\\Seen)")
                result["seen"] = True
            except Exception:
                pass
        result["ok"] = True
        return result
    finally:
        _close(m)


def fetch_messages(folder="INBOX", unread_only=True, limit=20) -> list[dict]:
    """Full messages (newest first) without marking them as read. Used by the triage tool."""
    cfg = config()
    folder = "INBOX" if not folder else str(folder)
    limit = max(1, min(int(limit or 20), 50))
    m = _imap(cfg)
    try:
        typ, _ = m.select(_quote(folder), readonly=True)
        if typ != "OK":
            raise MailConnectionError(f"Folder '{folder}' not found")
        typ, data = m.uid("search", None, "UNSEEN" if unread_only else "ALL")
        if typ != "OK":
            raise MailConnectionError("IMAP search failed")
        uids = [u.decode() for u in (data[0].split() if data and data[0] else [])]
        out = []
        for uid in list(reversed(uids))[:limit]:
            raw, flags = _fetch_raw(m, uid)
            if raw is not None:
                out.append(parse_message(raw, uid=uid, folder=folder, flags=flags))
        return out
    finally:
        _close(m)


def position(folder="INBOX", after_uid=None) -> dict:
    """Where the mailbox stands: ``uidvalidity``, highest UID and, with ``after_uid``, the UIDs of all
    newer mails that were not answered yet (read or unread, oldest first). Changes nothing."""
    m = _imap(config())
    try:
        typ, _ = m.select(_quote(folder), readonly=True)
        if typ != "OK":
            raise MailConnectionError(f"Folder '{folder}' not found")
        validity = (m.response("UIDVALIDITY")[1] or [None])[0]

        def search(*criteria) -> list[int]:
            typ, data = m.uid("search", None, *criteria)
            if typ != "OK":
                raise MailConnectionError("IMAP search failed")
            return sorted(int(u) for u in (data[0].split() if data and data[0] else []))

        start = int(after_uid or 0)
        newer = search("UID", f"{start + 1}:*")  # "n:*" always contains the newest mail, even if older
        newest = max(newer, default=0)
        uids = []
        if after_uid is not None and newest > start:
            uids = [str(u) for u in search("UID", f"{start + 1}:*", "UNANSWERED", "UNDELETED") if u > start]
        return {"uidvalidity": validity.decode() if isinstance(validity, bytes) else str(validity or ""),
                "max_uid": max(newest, start), "uids": uids}
    finally:
        _close(m)


_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_INTERNALDATE = re.compile(r'INTERNALDATE "\s?(\d{1,2})-(\w{3})-(\d{4}) (\d\d):(\d\d):(\d\d) ([+-])(\d\d)(\d\d)"')


def _arrived(meta: str) -> float | None:
    """When the server took the mail. Unlike the Date header the sender cannot choose it."""
    found = _INTERNALDATE.search(meta)
    if not found or found[2] not in _MONTHS:
        return None
    day, month, year, hour, minute, second, sign, off_h, off_m = found.groups()
    local = calendar.timegm((int(year), _MONTHS.index(month) + 1, int(day), int(hour), int(minute), int(second)))
    offset = (int(off_h) * 60 + int(off_m)) * 60
    return float(local - offset if sign == "+" else local + offset)


def headers_after(role, after_uid=0, uidvalidity="", days=365, limit=50, address="") -> dict:
    """Headers of the mails in the inbox, the trash or the Sent folder (``role``) that came after ``after_uid``, oldest first.
    Changes nothing. If the server renumbered the folder, it starts again ``days`` back. ``address``:
    only mails from this address, in the Sent folder to it; the server also returns similar ones. ``max_uid`` is where the next
    call goes on, ``more`` tells whether there is something left."""
    m = _imap(config())
    try:
        folder = "INBOX" if role == "inbox" else _find_role(m, role)
        if not folder:
            return {"folder": "", "uidvalidity": "", "max_uid": 0, "more": False, "mails": []}
        typ, _ = m.select(_quote(folder), readonly=True)
        if typ != "OK":
            raise MailConnectionError(f"Folder '{folder}' not found")
        validity = (m.response("UIDVALIDITY")[1] or [None])[0]
        validity = validity.decode() if isinstance(validity, bytes) else str(validity or "")
        start = int(after_uid or 0) if validity == str(uidvalidity or "") else 0
        day = time.gmtime(time.time() - days * 86400)
        since = f"{day.tm_mday:02d}-{_MONTHS[day.tm_mon - 1]}-{day.tm_year}"
        person = []
        if address:
            if not re.fullmatch(r'[^\s"\\\x00-\x1f\x7f-\uffff]+@[^\s"\\\x00-\x1f\x7f-\uffff]+', address):
                return {"folder": folder, "uidvalidity": validity, "max_uid": start, "more": False, "mails": []}
            person = ["TO" if role == "sent" else "FROM", f'"{address}"']
        typ, data = m.uid("search", None, "UID", f"{start + 1}:*", "SINCE", since, "UNDELETED", *person)
        if typ != "OK":
            raise MailConnectionError("IMAP search failed")
        uids = sorted(u for u in (int(x) for x in (data[0].split() if data and data[0] else [])) if u > start)
        page = uids[:limit]
        mails = []
        if page:
            typ, data = m.uid("fetch", ",".join(map(str, page)), "(UID INTERNALDATE BODY.PEEK[HEADER])")
            if typ != "OK":
                raise MailConnectionError("IMAP fetch failed")
            for item in data or []:
                if not isinstance(item, tuple) or len(item) < 2:
                    continue
                meta = bytes(item[0]).decode("utf-8", "replace")
                uid = re.search(r"UID (\d+)", meta)
                if not uid:
                    continue
                head = parse_message(item[1], uid=uid.group(1), folder=folder)
                head["ts"] = _arrived(meta) or time.time()
                head["to_addrs"] = [a for _, a in getaddresses([head["to"], head["cc"]]) if "@" in a]
                mails.append(head)
        mails.sort(key=lambda x: int(x["uid"]))
        return {"folder": folder, "uidvalidity": validity, "max_uid": page[-1] if page else start,
                "more": len(uids) > len(page), "mails": mails}
    finally:
        _close(m)


def _find_moved(m, message_id: str, folders: list[str]) -> dict | None:
    """The mail with this Message-ID, wherever it is now."""
    if not re.fullmatch(r"<[\x21-\x7e]{1,500}>", message_id):
        return None
    quoted = '"' + message_id.replace("\\", "\\\\").replace('"', '\\"') + '"'
    for folder in folders:
        try:
            if m.select(_quote(folder), readonly=True)[0] != "OK":
                continue
            typ, data = m.uid("search", None, "HEADER", "Message-ID", quoted)
        except imaplib.IMAP4.error:
            continue
        for uid in (data[0].split() if typ == "OK" and data and data[0] else []):
            raw, flags = _fetch_raw(m, uid.decode())
            if raw is not None:
                found = parse_message(raw, uid=uid.decode(), folder=folder, flags=flags)
                if found["message_id"] == message_id:
                    return {**found, "raw": bytes(raw)}
    return None


def read_known(items: list[dict]) -> list[dict | None]:
    """Complete mails for ``{folder, uid, message_id}`` in one connection, nothing is marked as read. A mail that was
    moved is looked for by its Message-ID, except in trash, spam and drafts. None: it is no longer in the mailbox. ``raw`` is the mail as the server sent it."""
    if not items:
        return []
    m = _imap(config())
    try:
        out, open_folder, elsewhere = [], None, None
        for item in items:
            wanted, found = str(item.get("message_id") or ""), None
            if open_folder != item["folder"]:
                open_folder = item["folder"] if m.select(_quote(item["folder"]), readonly=True)[0] == "OK" else None
            if open_folder is not None:
                raw, flags = _fetch_raw(m, _check_uid(item["uid"]))
                if raw is not None:
                    found = parse_message(raw, uid=str(item["uid"]), folder=item["folder"], flags=flags)
                    found["raw"] = bytes(raw)
                    if wanted and found["message_id"] != wanted:  # the server renumbered the folder
                        found = None
            if found is None and wanted:
                if elsewhere is None:
                    elsewhere = [e["name"] for e in _list_entries(m)
                                 if e["selectable"] and e["role"] not in ("trash", "junk", "drafts")]
                found, open_folder = _find_moved(m, wanted, elsewhere), None
            out.append(found)
        return out
    finally:
        _close(m)


def _image_type(data: bytes) -> str:
    """Type by content, not by name. Other files, also SVG, are never handed to the page."""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data[4:8] == b"ftyp" and data[8:12] in (b"heic", b"heix", b"hevc", b"mif1", b"msf1"):
        return "heic"
    return ""


def mail_image(uid, folder="INBOX", index=0) -> dict:
    """One picture of a mail in the mailbox, see ``picture``."""
    m = _imap(config())
    try:
        if m.select(_quote(folder), readonly=True)[0] != "OK":
            raise MailConnectionError(f"Folder '{folder}' not found")
        raw, _ = _fetch_raw(m, _check_uid(uid))
    finally:
        _close(m)
    if raw is None:
        raise MailConnectionError(f"Mail {uid} not found in {folder}")
    return picture(raw, index)


def picture(raw: bytes, index=0) -> dict:
    """One picture of a mail as a data URL. ``index`` is its place in ``attachments``."""
    msg = BytesParser(policy=policy.default).parsebytes(bytes(raw))
    parts = [p for p in msg.walk() if not p.is_multipart() and _is_attachment(p)]
    if not 0 <= int(index) < len(parts):
        return {"ok": False, "code": "missing", "error": "No such attachment."}
    data = parts[int(index)].get_payload(decode=True) or b""
    kind = _image_type(data)
    if kind == "heic":
        return {"ok": False, "code": "heic", "error": "HEIC photos cannot be shown here."}
    if not kind:
        return {"ok": False, "code": "type", "error": "Only PNG, JPG and WebP pictures are shown."}
    if len(data) > IMAGE_MAX:
        return {"ok": False, "code": "size", "error": "The picture is too large."}
    return {"ok": True, "image": f"data:image/{kind};base64,{base64.b64encode(data).decode()}"}


def move_mail_to_trash(uid, folder="INBOX") -> dict:
    """Move a mail to the trash folder (recoverable)."""
    cfg = config()
    uid = _check_uid(uid)
    folder = "INBOX" if not folder else str(folder)
    m = _imap(cfg)
    try:
        trash_folder = _find_role(m, "trash")
        if not trash_folder:
            raise MailConnectionError("No trash folder found in this mailbox.")
        if folder.casefold() == trash_folder.casefold():
            raise MailConnectionError("This mail is already in the trash.")
        typ, _ = m.select(_quote(folder), readonly=False)
        if typ != "OK":
            raise MailConnectionError(f"Folder '{folder}' not found")
        typ, data = m.uid("SEARCH", None, "UID", uid)
        if typ != "OK" or not data or uid.encode("ascii") not in data[0].split():
            raise MailConnectionError(f"Mail {uid} not found in {folder}")
        capabilities = {
            item.decode("ascii", "ignore").upper() if isinstance(item, bytes) else str(item).upper()
            for item in getattr(m, "capabilities", ())
        }
        if "MOVE" in capabilities or "IMAP4REV2" in capabilities:
            try:
                typ, _ = m.uid("MOVE", uid, _quote(trash_folder))
                if typ == "OK":
                    return {"ok": True, "uid": uid, "folder": folder, "trash": trash_folder}
            except imaplib.IMAP4.error:
                if "UIDPLUS" not in capabilities:
                    raise
        if "UIDPLUS" not in capabilities:
            raise MailConnectionError("The IMAP server cannot move mails to the trash safely.")
        typ, _ = m.uid("COPY", uid, _quote(trash_folder))
        if typ != "OK":
            raise MailConnectionError("Could not copy the mail to the trash.")
        typ, _ = m.uid("STORE", uid, "+FLAGS.SILENT", "(\\Deleted)")
        if typ != "OK":
            raise MailConnectionError("Mail was copied but could not be flagged in its folder.")
        typ, _ = m.uid("EXPUNGE", uid)
        if typ != "OK":
            raise MailConnectionError("Mail was copied and flagged but not removed from its folder.")
        return {"ok": True, "uid": uid, "folder": folder, "trash": trash_folder}
    finally:
        _close(m)


def _one_line(value) -> str:
    return re.sub(r"[\r\n]+", " ", str(value or "")).strip()


def build_message(cfg: dict, to, subject, body, in_reply_to=None, references=None, signature=None) -> EmailMessage:
    """``signature``: result of replies.load_signature. Without an enabled one the mail is plain text only."""
    to = _one_line(to)
    subject = _one_line(subject)
    if not to or not subject:
        raise MailConfigError("Recipient and subject are required.")
    _, addr = parseaddr(to)
    if not addr or "@" not in addr or " " in addr:
        raise MailConfigError(f"Invalid recipient address: {to}")
    msg = EmailMessage()
    msg["From"] = cfg["address"]
    msg["To"] = to
    msg["Subject"] = subject
    msg["Date"] = formatdate(localtime=True)
    domain = cfg["address"].split("@", 1)[1] if "@" in cfg["address"] else None
    msg["Message-ID"] = make_msgid(domain=domain)
    if in_reply_to:
        msg["In-Reply-To"] = _one_line(in_reply_to)
    if references:
        msg["References"] = _one_line(references)
    body = str(body or "")
    if not (signature or {}).get("enabled"):
        msg.set_content(body)
        return msg
    msg.set_content(replies.plain_body(body, signature))
    logo = signature.get("logo")
    cid = make_msgid(domain=domain) if logo else None
    msg.add_alternative(replies.html_body(body, signature, cid[1:-1] if cid else None), subtype="html")
    if logo:
        subtype = signature["logo_type"]
        msg.get_payload()[1].add_related(
            logo, maintype="image", subtype=subtype, cid=cid, disposition="inline",
            filename="logo.png" if subtype == "png" else "logo.jpg")
    return msg


def send_message(cfg: dict, msg: EmailMessage) -> None:
    s = _smtp(cfg)
    try:
        s.send_message(msg)
    except Exception as e:
        raise MailConnectionError(f"Sending via {cfg['smtp_host']} failed: {_clean_error(e)}") from None
    finally:
        try:
            s.quit()
        except Exception:
            pass


def save_to_sent(cfg: dict, msg: EmailMessage) -> dict:
    """Store a sent message in the Sent folder (IMAP APPEND). Never raises."""
    if not cfg.get("save_sent_copy", True):
        return {"ok": True, "skipped": "provider_saves_sent_copy"}
    try:
        m = _imap(cfg)
    except Exception as e:
        return {"ok": False, "error": _clean_error(e)}
    try:
        folder = _find_role(m, "sent")
        if not folder:
            return {"ok": False, "error": "No Sent folder found."}
        data = msg.as_bytes(policy=policy.SMTP)
        typ, resp = m.append(_quote(folder), "(\\Seen)", imaplib.Time2Internaldate(time.time()), data)
        if typ != "OK":
            return {"ok": False, "error": f"APPEND to {folder} failed"}
        return {"ok": True, "folder": folder}
    except Exception as e:
        return {"ok": False, "error": _clean_error(e)}
    finally:
        _close(m)


def mark_answered(cfg: dict, uid, folder="INBOX") -> dict:
    """Set \\Answered on the original mail. Never raises."""
    try:
        uid = _check_uid(uid)
        m = _imap(cfg)
    except Exception as e:
        return {"ok": False, "error": _clean_error(e)}
    try:
        typ, _ = m.select(_quote(folder or "INBOX"), readonly=False)
        if typ != "OK":
            return {"ok": False, "error": f"Folder '{folder}' not found"}
        typ, _ = m.uid("STORE", uid, "+FLAGS", "(\\Answered)")
        return {"ok": typ == "OK"} if typ == "OK" else {"ok": False, "error": "STORE failed"}
    except Exception as e:
        return {"ok": False, "error": _clean_error(e)}
    finally:
        _close(m)


def send_mail(to, subject, body, in_reply_to=None, references=None, signature=None) -> dict:
    """Send a mail and store a copy in Sent. Used by the manual compose form."""
    cfg = config()
    _require(cfg)
    msg = build_message(cfg, to, subject, body, in_reply_to, references, signature)
    send_message(cfg, msg)
    sent = save_to_sent(cfg, msg)
    return {"ok": True, "to": msg["To"], "subject": msg["Subject"], "sent_copy": sent}


def status() -> dict:
    """Check account and connection. Raises on errors."""
    cfg = config()
    _require(cfg)
    m = _imap(cfg)
    try:
        typ, data = m.select(_quote("INBOX"), readonly=True)
        inbox_total = int(data[0]) if typ == "OK" and data and data[0] else 0
        unread = _unseen_count(m)
        typ, data = m.list()
        return {
            "ok": True,
            "provider": cfg["provider"],
            "address": cfg["address"],
            "imap_host": cfg["imap_host"],
            "smtp_host": cfg["smtp_host"],
            "folders": len([r for r in (data or []) if r]),
            "inbox_total": inbox_total,
            "inbox_unread": unread,
        }
    finally:
        _close(m)
