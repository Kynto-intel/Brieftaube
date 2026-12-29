import pytest

from brieftaube import mailcore, providers
from brieftaube.providers import MailConfigError

CFG = providers.resolve({"provider": "ionos", "address": "shop@example.com", "password": "pw"})


class FakeIMAP:
    """Just enough IMAP for the Sent/Answered/trash helpers."""

    def __init__(self, folders):
        self.folders = folders
        self.calls = []
        self.capabilities = ("IMAP4REV1", "MOVE", "UIDPLUS")

    def list(self):
        return "OK", [f.encode() for f in self.folders]

    def select(self, name, readonly=False):
        self.calls.append(("select", name, readonly))
        return "OK", [b"3"]

    def append(self, folder, flags, date, data):
        self.calls.append(("append", folder, flags, data))
        return "OK", [b""]

    def uid(self, command, *args):
        self.calls.append(("uid", command.upper(), *args))
        if command.upper() == "SEARCH":
            return "OK", [b"7"]
        return "OK", [b""]

    def logout(self):
        self.calls.append(("logout",))


def test_missing_account_is_reported(isolated_runtime):
    with pytest.raises(MailConfigError, match="not set up"):
        mailcore.status()
    chk = mailcore.check_config()
    assert not chk["ok"] and "address" in chk["missing"]


def test_config_reads_new_env_names(isolated_runtime):
    isolated_runtime["env"].update({
        "BRIEFTAUBE_MAIL_PROVIDER": "ionos", "BRIEFTAUBE_MAIL_ADDRESS": "shop@example.com",
        "BRIEFTAUBE_MAIL_PASSWORD": "pw",
    })
    cfg = mailcore.config()
    assert cfg["imap_host"] == "imap.ionos.de" and cfg["address"] == "shop@example.com"
    assert mailcore.check_config(cfg)["ok"]


def test_save_sent_copy_setting_overrides_preset(isolated_runtime):
    isolated_runtime["env"]["BRIEFTAUBE_MAIL_PROVIDER"] = "ionos"
    isolated_runtime["settings"]["save_sent_copy"] = False
    assert mailcore.config()["save_sent_copy"] is False


def test_build_message_headers():
    msg = mailcore.build_message(CFG, "kunde@example.org", "Re: Frage", "Hallo",
                                 "<abc@example.org>", "<x@example.org> <abc@example.org>")
    assert msg["From"] == "shop@example.com"
    assert msg["In-Reply-To"] == "<abc@example.org>"
    assert msg["Message-ID"].endswith("@example.com>")


def test_build_message_rejects_header_injection():
    msg = mailcore.build_message(CFG, "kunde@example.org", "Hi\r\nBcc: evil@example.net", "x")
    assert "Bcc" not in msg
    with pytest.raises(MailConfigError):
        mailcore.build_message(CFG, "not an address", "Hi", "x")
    with pytest.raises(MailConfigError):
        mailcore.build_message(CFG, "kunde@example.org", "", "x")


def test_save_to_sent_uses_special_use_folder(monkeypatch):
    fake = FakeIMAP(['(\\HasNoChildren) "/" "INBOX"', '(\\HasNoChildren \\Sent) "/" "Gesendete Objekte"'])
    monkeypatch.setattr(mailcore, "_imap", lambda cfg: fake)
    msg = mailcore.build_message(CFG, "kunde@example.org", "Hi", "x")
    res = mailcore.save_to_sent(CFG, msg)
    assert res == {"ok": True, "folder": "Gesendete Objekte"}
    append = [c for c in fake.calls if c[0] == "append"][0]
    assert append[1] == '"Gesendete Objekte"' and append[2] == "(\\Seen)"
    assert b"Subject: Hi" in append[3]


def test_save_to_sent_falls_back_to_known_names(monkeypatch):
    fake = FakeIMAP(['() "." "INBOX"', '() "." "INBOX.Sent"'])
    monkeypatch.setattr(mailcore, "_imap", lambda cfg: fake)
    res = mailcore.save_to_sent(CFG, mailcore.build_message(CFG, "k@example.org", "Hi", "x"))
    assert res["folder"] == "INBOX.Sent"


def test_save_to_sent_skipped_for_gmail(monkeypatch):
    cfg = providers.resolve({"provider": "gmail", "address": "a@example.com", "password": "x"})
    monkeypatch.setattr(mailcore, "_imap", lambda cfg: pytest.fail("must not connect"))
    assert mailcore.save_to_sent(cfg, mailcore.build_message(cfg, "k@example.org", "Hi", "x"))["skipped"]


def test_save_to_sent_without_folder_reports(monkeypatch):
    monkeypatch.setattr(mailcore, "_imap", lambda cfg: FakeIMAP(['() "/" "INBOX"']))
    res = mailcore.save_to_sent(CFG, mailcore.build_message(CFG, "k@example.org", "Hi", "x"))
    assert res["ok"] is False


def test_mark_answered(monkeypatch):
    fake = FakeIMAP(['() "/" "INBOX"'])
    monkeypatch.setattr(mailcore, "_imap", lambda cfg: fake)
    assert mailcore.mark_answered(CFG, "42", "INBOX") == {"ok": True}
    assert ("uid", "STORE", "42", "+FLAGS", "(\\Answered)") in fake.calls
    assert ("select", "INBOX", False) in fake.calls


def test_mark_answered_rejects_bad_uid(monkeypatch):
    monkeypatch.setattr(mailcore, "_imap", lambda cfg: pytest.fail("must not connect"))
    assert mailcore.mark_answered(CFG, "1 OR 2")["ok"] is False


def test_trash_detection_by_attribute(monkeypatch):
    fake = FakeIMAP(['() "/" "INBOX"', '(\\Trash) "/" "Papierkorb"'])
    monkeypatch.setattr(mailcore, "_imap", lambda cfg: fake)
    monkeypatch.setattr(mailcore, "config", lambda: CFG)
    res = mailcore.move_mail_to_trash("7", "INBOX")
    assert res["trash"] == "Papierkorb"


def test_parse_message_headers_and_text():
    raw = (
        b"From: Kunde <kunde@example.org>\r\nReply-To: other@example.org\r\nTo: shop@example.com\r\n"
        b"Subject: =?utf-8?q?Gr=C3=B6=C3=9Fe?=\r\nList-Unsubscribe: <mailto:u@example.org>\r\n"
        b"Message-ID: <m1@example.org>\r\nContent-Type: text/plain; charset=utf-8\r\n\r\nHallo Welt\r\n"
    )
    m = mailcore.parse_message(raw, uid="5", flags="\\Seen \\Answered")
    assert m["subject"] == "Größe"
    assert m["from_addr"] == "kunde@example.org" and m["reply_to_addr"] == "other@example.org"
    assert m["headers"]["list_unsubscribe"]
    assert m["text"].strip() == "Hallo Welt"
    assert m["seen"] and m["answered"]


def test_parse_message_html_only():
    raw = (b"From: a@example.org\r\nSubject: x\r\nContent-Type: text/html; charset=utf-8\r\n\r\n"
           b"<p>Hallo<br>Welt</p><script>bad()</script>")
    assert mailcore.parse_message(raw)["text"] == "Hallo\nWelt"


def test_test_connection_without_values():
    res = mailcore.test_connection(providers.resolve({}))
    assert res["ok"] is False and "Missing" in res["imap"]["error"]


@pytest.mark.parametrize("header, expected", [
    ("Tue, 29 Dec 2026 19:45:00 -0000", "2026-12-29T19:45:00+00:00"),  # UTC, the sender's own zone is unknown (RFC 5322)
    ("Tue, 29 Dec 2026 20:45:00 +0100", "2026-12-29T20:45:00+01:00"),
])
def test_date_always_names_its_time_zone(header, expected):
    assert mailcore._date_iso(header) == expected
