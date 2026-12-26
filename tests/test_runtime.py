"""runtime reads everything through the services Hermes hands over, never from files or the environment."""

import importlib
from pathlib import Path

import pytest
from hermes_sdk.testing import FakeServices

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def rt(monkeypatch):
    # conftest replaces the functions for every test; reload the module to test the real ones.
    import brieftaube.runtime as runtime

    monkeypatch.undo()
    return importlib.reload(runtime)


@pytest.fixture
def make():
    made = []

    def build(**kwargs):
        made.append(FakeServices(**kwargs))
        return made[-1].to_services()
    yield build
    for fake in made:
        fake.dispose()


def test_values_come_from_the_active_profile(rt, make, monkeypatch):
    monkeypatch.setenv("BRIEFTAUBE_MAIL_ADDRESS", "from-environ@example.org")
    one = make(secrets={"BRIEFTAUBE_MAIL_ADDRESS": "one@example.org"}, settings={"writer": {"model": "a"}})
    two = make(secrets={"BRIEFTAUBE_MAIL_ADDRESS": ""}, settings={})
    with rt.using(one):
        with rt.using(two):
            assert rt.env_value("BRIEFTAUBE_MAIL_ADDRESS") == "" and rt.settings() == {}
        assert rt.env_value("BRIEFTAUBE_MAIL_ADDRESS") == "one@example.org"
        assert rt.setting("writer.model") == "a" and rt.settings() == {"writer": {"model": "a"}}
        assert rt.setting("automation", 5) == 5


def test_without_a_profile_nothing_is_read(rt):
    with pytest.raises(RuntimeError, match="not active"):
        rt.env_value("BRIEFTAUBE_MAIL_ADDRESS")


def test_save_and_clear(rt, make):
    with rt.using(make(secrets={"BRIEFTAUBE_IMAP_HOST": "old.example.org"})):
        rt.save_env("BRIEFTAUBE_IMAP_HOST", "new.example.org")
        assert rt.env_value("BRIEFTAUBE_IMAP_HOST") == "new.example.org"
        rt.save_env("BRIEFTAUBE_IMAP_HOST", "")
        assert rt.env_value("BRIEFTAUBE_IMAP_HOST") == ""
        rt.save_setting("signature", {"enabled": False})
        assert rt.setting("signature") == {"enabled": False}


def test_existing_installation_keeps_its_data_folder(rt, make):
    services = make()
    with rt.using(services):
        assert rt.data_dir() == Path(services.data_dir)  # new installation
        (Path(services.legacy_data_dir) / "drafts").mkdir(parents=True)
        assert rt.data_dir() == Path(services.legacy_data_dir)


def test_every_documented_setting_is_read(rt):
    yaml = pytest.importorskip("yaml")
    example = yaml.safe_load((ROOT / "config.example.yaml").read_text(encoding="utf-8"))
    keys = set(example["plugins"]["entries"]["brieftaube"]["settings"])
    assert keys <= set(rt.SETTING_KEYS)


def test_no_private_hermes_modules():
    for file in ROOT.glob("*.py"):
        source = file.read_text(encoding="utf-8")
        for name in ("hermes_cli", "hermes_constants", "agent.", "tools.cronjob", "cron.jobs"):
            assert f"from {name}" not in source and f"import {name}" not in source, file.name
