"""The plugin as Hermes runs it: tools, command and model slot through the SDK's own test host."""

import copy
import json

import pytest
from hermes_sdk.testing import FakeServices, TestHost
from hermes_sdk.tools import ArgumentError

import brieftaube
from brieftaube import automation, mailcore, model, runtime, tools, writer


@pytest.fixture
def host():
    plugin = copy.copy(brieftaube.plugin)  # setup adds the model slot once per load
    plugin._extensions = dict(plugin._extensions)
    original, brieftaube.plugin = brieftaube.plugin, plugin
    try:
        with TestHost(plugin, services=FakeServices(), plugin_id="brieftaube") as running:
            yield running
    finally:
        brieftaube.plugin = original


def test_names_and_toolset_stay_the_same():
    assert {t.name for t in brieftaube.plugin.tools} == {
        "brieftaube_list_mails", "brieftaube_read_mail", "brieftaube_triage", "brieftaube_prepare_reply",
        "brieftaube_create_draft", "brieftaube_delete_mail", "brieftaube_mail_status"}
    assert {t.toolset for t in brieftaube.plugin.tools} == {"brieftaube"}


def test_schema_shows_plain_types_and_required_fields():
    schema = {t.name: t.schema["parameters"] for t in brieftaube.plugin.tools}
    read = schema["brieftaube_read_mail"]
    assert read["required"] == ["uid"] and read["properties"]["uid"]["type"] == "string"
    assert schema["brieftaube_create_draft"]["required"] == ["body"]
    assert schema["brieftaube_triage"]["required"] == []
    assert all(p.get("description") for s in schema.values() for p in s["properties"].values())


def test_tool_gets_clean_arguments_and_its_profile(host, monkeypatch):
    seen = {}

    def fake(args):
        seen.update(args, bound=runtime.services() is not None)
        return json.dumps({"result": "ok"})
    monkeypatch.setattr(tools, "read_mail", fake)
    assert json.loads(host.call_tool("brieftaube_read_mail", {"uid": 2672, "folder": None, "x": 1})) == {"result": "ok"}
    assert seen == {"uid": "2672", "folder": "INBOX", "mark_seen": True, "max_chars": 6000, "bound": True}
    with pytest.raises(RuntimeError):
        runtime.services()  # nothing stays bound after the call
    with pytest.raises(ArgumentError):
        host.call_tool("brieftaube_read_mail", {})


def test_errors_stay_readable_for_the_model(host, monkeypatch):
    def broken():
        raise RuntimeError("login failed")
    monkeypatch.setattr(mailcore, "status", broken)
    assert json.loads(host.call_tool("brieftaube_mail_status", {})) == {"error": "login failed"}


def test_setup_declares_the_model_slot(host):
    slots = [e for e in host.plugin.extensions if getattr(e, "display_name", "") == "Brieftaube"]
    assert [s.name for s in slots] == [writer.TASK_KEY] and slots[0].defaults == {"timeout": 180}


def test_hermes_may_load_the_plugin_again_while_it_runs(host):
    with TestHost(brieftaube.plugin, services=FakeServices(), plugin_id="brieftaube"):
        pass  # used to fail with "Duplicate AuxiliaryTask", and all tools were gone
    assert [e.name for e in brieftaube.plugin.extensions].count(writer.TASK_KEY) == 1


def test_check_command_is_silent_unless_something_failed(host, monkeypatch):
    (command,) = [e for e in brieftaube.plugin.extensions if e.name == "brieftaube check"]
    from types import SimpleNamespace

    ctx = SimpleNamespace(services=host.services.to_services())
    used = []
    monkeypatch.setattr(automation, "check", lambda complete: used.append(complete) or {"error": ""})
    assert command.callback(ctx, {}) is None
    assert used == [model.complete]  # one process per mail, or the second failed one goes to the main model
    monkeypatch.setattr(automation, "check", lambda complete: {"error": "login failed"})
    result = command.callback(ctx, {})
    assert (result.text, result.status) == ("Brieftaube: login failed", 1)


def test_page_command_makes_one_model_call(host):
    from types import SimpleNamespace

    (command,) = [e for e in brieftaube.plugin.extensions if e.name == model.COMMAND]
    services = SimpleNamespace(llm=SimpleNamespace(complete=lambda messages, **options: messages[0] + options["task"]))
    printed = {}

    def run(call_id):
        printed["result"] = command.callback(SimpleNamespace(services=services), {"call": call_id})
        return printed["result"].text
    assert model.complete(["Hi "], run=run, task="there") == "Hi there" and printed["result"].status == 0
