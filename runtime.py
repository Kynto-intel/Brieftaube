"""Bridge to the Hermes host: secrets, plugin settings and data folder, through the public plugin SDK.

Hermes hands its ``Services`` to every tool, command and page request. They belong to one profile, so
they are bound to the current call (a context variable) and never kept in a global: two profiles in one
Hermes process cannot see each other's mailbox.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from hermes_sdk import Services

PLUGIN_ID = "brieftaube"

# Every key the plugin reads from ``plugins.entries.brieftaube.settings``.
SETTING_KEYS = ("shop_facts", "owner_addresses", "reply_style_notes", "topic_rules", "topic_names", "order_deadlines",
                "custom_rules", "signature", "automation", "writer", "order_numbers", "classifier",
                "save_sent_copy", "shopify_api_version")

# Folders the plugin keeps in its data folder.
_DATA_FOLDERS = ("drafts", "cases", "signature", "automation")

_current: ContextVar["Services | None"] = ContextVar("brieftaube_services", default=None)


def bind(value: "Services | None") -> None:
    """Use these services for the rest of the current request."""
    _current.set(value)


@contextmanager
def using(value: "Services"):
    """Use these services inside the block."""
    token = _current.set(value)
    try:
        yield value
    finally:
        _current.reset(token)


def services() -> "Services":
    value = _current.get()
    if value is None:
        raise RuntimeError("Brieftaube is not active in this Hermes profile.")
    return value


def env_value(key: str) -> str:
    """A credential or server name declared in plugin.yaml, from the active profile."""
    return services().secrets.get(key) or ""


def save_env(key: str, value: str) -> None:
    """Store a declared value in the active profile; an empty value removes it."""
    if value:
        services().secrets.set(key, value)
    else:
        services().secrets.delete(key)


def save_setting(key: str, value: Any) -> None:
    """Write ``plugins.entries.brieftaube.settings.<key>`` of the active profile."""
    services().settings.set(key, value)


def settings() -> dict[str, Any]:
    """The plugin's settings that are set in the active profile."""
    store = services().settings
    found = {key: store.get(key) for key in SETTING_KEYS}
    return {key: value for key, value in found.items() if value is not None}


def setting(key: str, default: Any = None) -> Any:
    """One setting by dotted path, e.g. ``shop_facts.payment_methods``."""
    return services().settings.get(key, default)


def data_dir() -> Path:
    """This plugin's data folder in the active profile.

    Versions before 3.0 kept drafts and signature in another folder. An installation that has files there
    keeps using it, so an update neither loses nor copies customer data.
    """
    old = Path(services().legacy_data_dir)
    path = old if any((old / name).is_dir() for name in _DATA_FOLDERS) else Path(services().data_dir)
    path.mkdir(parents=True, exist_ok=True)
    return path
