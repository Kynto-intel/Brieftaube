"""Mail provider presets and resolution of the mail configuration.

Server names and ports were taken from each provider's own help pages (checked 2026-12):
  IONOS    https://www.ionos.de/hilfe/index.php?id=4770
  Gmail    https://support.google.com/a/answer/9003945
  GMX      https://hilfe.gmx.net/pop-imap/imap/imap-serverdaten.html
  WEB.DE   https://hilfe.web.de/pop-imap/imap/imap-serverdaten.html
  STRATO   https://www.strato.de/faq/mail/e-mailserver-adressen-ports-ssl-tls/
  iCloud   https://support.apple.com/en-us/102525
  Yahoo    https://help.yahoo.com/kb/SLN4075.html
Provider pages change: the "custom" preset accepts any server.
"""

from __future__ import annotations

from typing import Callable

SECURITY_VALUES = ("ssl", "starttls")

# save_sent_copy: whether Brieftaube should store a copy in the Sent folder itself (IMAP APPEND).
# Gmail files messages sent through smtp.gmail.com in "Sent Mail" on its own, so a second copy
# would be a duplicate.
PRESETS: dict[str, dict] = {
    "ionos": {
        "label": "IONOS",
        "imap_host": "imap.ionos.de", "imap_port": 993,
        "smtp_host": "smtp.ionos.de", "smtp_port": 465, "smtp_security": "ssl",
        "app_password": False, "save_sent_copy": True,
    },
    "gmail": {
        "label": "Gmail",
        "imap_host": "imap.gmail.com", "imap_port": 993,
        "smtp_host": "smtp.gmail.com", "smtp_port": 465, "smtp_security": "ssl",
        "app_password": True, "save_sent_copy": False,
    },
    "gmx": {
        "label": "GMX",
        "imap_host": "imap.gmx.net", "imap_port": 993,
        "smtp_host": "mail.gmx.net", "smtp_port": 587, "smtp_security": "starttls",
        "app_password": False, "save_sent_copy": True,
        "note": "imap_must_be_enabled",
    },
    "webde": {
        "label": "WEB.DE",
        "imap_host": "imap.web.de", "imap_port": 993,
        "smtp_host": "smtp.web.de", "smtp_port": 587, "smtp_security": "starttls",
        "app_password": False, "save_sent_copy": True,
        "note": "imap_must_be_enabled",
    },
    "strato": {
        "label": "STRATO",
        "imap_host": "imap.strato.de", "imap_port": 993,
        "smtp_host": "smtp.strato.de", "smtp_port": 465, "smtp_security": "ssl",
        "app_password": False, "save_sent_copy": True,
    },
    "icloud": {
        "label": "iCloud Mail",
        "imap_host": "imap.mail.me.com", "imap_port": 993,
        "smtp_host": "smtp.mail.me.com", "smtp_port": 587, "smtp_security": "starttls",
        "app_password": True, "save_sent_copy": True,
    },
    "yahoo": {
        "label": "Yahoo Mail",
        "imap_host": "imap.mail.yahoo.com", "imap_port": 993,
        "smtp_host": "smtp.mail.yahoo.com", "smtp_port": 465, "smtp_security": "ssl",
        "app_password": True, "save_sent_copy": True,
    },
    "custom": {
        "label": "Custom",
        "imap_host": "", "imap_port": 993,
        "smtp_host": "", "smtp_port": 465, "smtp_security": "ssl",
        "app_password": False, "save_sent_copy": True,
    },
}

ENV_KEYS = {
    "provider": "BRIEFTAUBE_MAIL_PROVIDER",
    "address": "BRIEFTAUBE_MAIL_ADDRESS",
    "password": "BRIEFTAUBE_MAIL_PASSWORD",
    "imap_host": "BRIEFTAUBE_IMAP_HOST",
    "imap_port": "BRIEFTAUBE_IMAP_PORT",
    "smtp_host": "BRIEFTAUBE_SMTP_HOST",
    "smtp_port": "BRIEFTAUBE_SMTP_PORT",
    "smtp_security": "BRIEFTAUBE_SMTP_SECURITY",
}


class MailConfigError(Exception):
    """The mail configuration is missing or invalid."""


def preset_list() -> list[dict]:
    """Presets for the setup page (no secrets involved)."""
    return [{"id": key, **value} for key, value in PRESETS.items()]


def _port(value, field: str) -> int:
    try:
        port = int(str(value).strip())
    except (TypeError, ValueError):
        raise MailConfigError(f"{field} must be a number.") from None
    if not 1 <= port <= 65535:
        raise MailConfigError(f"{field} must be between 1 and 65535.")
    return port


def _host(value: str, field: str) -> str:
    host = str(value or "").strip().lower()
    if not host:
        return ""
    allowed = set("abcdefghijklmnopqrstuvwxyz0123456789.-")
    if any(ch not in allowed for ch in host) or host.startswith(("-", ".")) or ".." in host:
        raise MailConfigError(f"{field} is not a valid host name.")
    return host


def resolve(values: dict) -> dict:
    """Merge raw values (address, password, provider, optional host/port overrides) with a preset.

    Explicit host/port/security values override the preset; with provider "custom" they are required.
    Raises MailConfigError for invalid values. Missing address/password are reported by ``missing``.
    """
    provider = str(values.get("provider") or "").strip().lower() or "custom"
    if provider not in PRESETS:
        raise MailConfigError(
            f"Unknown mail provider '{provider}'. Use one of: {', '.join(PRESETS)}."
        )
    preset = PRESETS[provider]
    imap_host = _host(values.get("imap_host") or preset["imap_host"], "IMAP host")
    smtp_host = _host(values.get("smtp_host") or preset["smtp_host"], "SMTP host")
    imap_port = _port(values.get("imap_port") or preset["imap_port"], "IMAP port")
    smtp_port = _port(values.get("smtp_port") or preset["smtp_port"], "SMTP port")
    security = str(values.get("smtp_security") or preset["smtp_security"]).strip().lower()
    if security not in SECURITY_VALUES:
        raise MailConfigError("SMTP security must be 'ssl' or 'starttls'.")
    cfg = {
        "provider": provider,
        "address": str(values.get("address") or "").strip(),
        "password": str(values.get("password") or ""),
        "imap_host": imap_host,
        "imap_port": imap_port,
        # Port 993 is IMAP over TLS; any other port must upgrade with STARTTLS (never plain text).
        "imap_security": "ssl" if imap_port == 993 else "starttls",
        "smtp_host": smtp_host,
        "smtp_port": smtp_port,
        "smtp_security": security,
        "save_sent_copy": bool(preset["save_sent_copy"]),
    }
    if values.get("save_sent_copy") is not None:
        cfg["save_sent_copy"] = bool(values["save_sent_copy"])
    return cfg


def missing_fields(cfg: dict) -> list[str]:
    missing = []
    for field in ("address", "password", "imap_host", "smtp_host"):
        if not cfg.get(field):
            missing.append(field)
    return missing


def from_env(get: Callable[[str], str], save_sent_copy=None) -> dict:
    """Resolve the configuration from BRIEFTAUBE_* environment values."""
    raw = {field: get(env) for field, env in ENV_KEYS.items()}
    raw["save_sent_copy"] = save_sent_copy
    return resolve(raw)
