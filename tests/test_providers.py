import pytest

from brieftaube import providers
from brieftaube.providers import MailConfigError


def test_every_preset_resolves():
    for key, preset in providers.PRESETS.items():
        cfg = providers.resolve({"provider": key, "address": "a@example.com", "password": "x"})
        assert cfg["provider"] == key
        assert cfg["imap_port"] == preset["imap_port"]
        assert cfg["smtp_security"] in ("ssl", "starttls")


def test_ionos_preset_values():
    cfg = providers.resolve({"provider": "ionos", "address": "a@example.com", "password": "x"})
    assert (cfg["imap_host"], cfg["imap_port"], cfg["imap_security"]) == ("imap.ionos.de", 993, "ssl")
    assert (cfg["smtp_host"], cfg["smtp_port"], cfg["smtp_security"]) == ("smtp.ionos.de", 465, "ssl")
    assert providers.missing_fields(cfg) == []


def test_gmail_does_not_store_its_own_sent_copy():
    cfg = providers.resolve({"provider": "gmail", "address": "a@example.com", "password": "x"})
    assert cfg["save_sent_copy"] is False
    cfg = providers.resolve({"provider": "gmail", "save_sent_copy": True})
    assert cfg["save_sent_copy"] is True


def test_custom_needs_servers():
    cfg = providers.resolve({"provider": "custom", "address": "a@example.com", "password": "x"})
    assert set(providers.missing_fields(cfg)) == {"imap_host", "smtp_host"}


def test_custom_values_and_starttls_imap():
    cfg = providers.resolve({
        "provider": "custom", "address": "a@example.com", "password": "x",
        "imap_host": "IMAP.Example.com", "imap_port": "143",
        "smtp_host": "smtp.example.com", "smtp_port": "587", "smtp_security": "STARTTLS",
    })
    assert cfg["imap_host"] == "imap.example.com"
    assert cfg["imap_security"] == "starttls"
    assert cfg["smtp_port"] == 587 and cfg["smtp_security"] == "starttls"


def test_missing_provider_defaults_to_custom():
    cfg = providers.resolve({})
    assert cfg["provider"] == "custom"
    assert set(providers.missing_fields(cfg)) == {"address", "password", "imap_host", "smtp_host"}


@pytest.mark.parametrize("values, message", [
    ({"provider": "nope"}, "Unknown mail provider"),
    ({"provider": "custom", "imap_port": "abc"}, "IMAP port must be a number"),
    ({"provider": "custom", "smtp_port": "70000"}, "between 1 and 65535"),
    ({"provider": "custom", "smtp_security": "plain"}, "'ssl' or 'starttls'"),
    ({"provider": "custom", "imap_host": "bad host"}, "not a valid host"),
    ({"provider": "custom", "smtp_host": "evil.com/x"}, "not a valid host"),
])
def test_invalid_values(values, message):
    with pytest.raises(MailConfigError, match=message):
        providers.resolve(values)


def test_from_env_uses_new_names_only():
    env = {"BRIEFTAUBE_MAIL_PROVIDER": "gmx", "BRIEFTAUBE_MAIL_ADDRESS": "a@example.com",
           "BRIEFTAUBE_MAIL_PASSWORD": "pw", "IONOS_MAIL_USER": "old@example.com"}
    cfg = providers.from_env(lambda k: env.get(k, ""))
    assert cfg["address"] == "a@example.com"
    assert cfg["smtp_host"] == "mail.gmx.net"


def test_no_ionos_fallback_without_provider():
    cfg = providers.from_env(lambda k: {"BRIEFTAUBE_MAIL_ADDRESS": "a@example.com"}.get(k, ""))
    assert cfg["imap_host"] == "" and "imap_host" in providers.missing_fields(cfg)
