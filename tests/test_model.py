"""The model for the replies: choice, no silent change of the provider, calls in a new process, try-out."""

import http.server
import importlib.util
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from conftest import ROOT

from brieftaube import drafts, model, runtime, writer

HERMES = all(importlib.util.find_spec(name) for name in ("agent", "openai"))
PICK = {"provider": "ollama", "model": "gemma"}


@pytest.fixture
def store(isolated_runtime, monkeypatch):
    settings = isolated_runtime["settings"]
    monkeypatch.setattr(runtime, "save_setting", settings.__setitem__)
    model._tests.clear()
    return settings


def calls():
    return list((runtime.data_dir() / "calls").glob("*"))


# -------------------------------------------------------------------------------- choice

def test_choice_is_stored_whole_or_not_at_all(store):
    assert model.chosen() == {"provider": "", "model": ""}
    assert model.save({"provider": " p ", "model": "m/x:free"}) == {"provider": "p", "model": "m/x:free"}
    for bad in ({"provider": "p"}, {"model": "m"}, {"provider": "p q", "model": "m"}, {"provider": "p", "model": "m" * 201}):
        with pytest.raises(model.ModelError):
            model.save(bad)
    assert store["writer"] == {"provider": "p", "model": "m/x:free"}
    assert model.save({}) == {"provider": "", "model": ""}
    for broken in ("text", {"provider": "p"}, {"model": "m"}):
        store["writer"] = broken
        assert model.chosen() == {"provider": "", "model": ""}


@pytest.mark.parametrize("url, local", [
    ("http://127.0.0.1:11434/v1", True), ("http://localhost:1234", True), ("http://[::1]:8080/v1", True),
    ("http://192.168.0.5:11434/v1", False), ("https://api.example.com/v1", False), ("http://localhost.example.com", False),
    ("", False), (None, False), ("http://[bad", False)])
def test_only_this_computer_counts_as_local(url, local):
    assert model.is_local(url) is local


def test_options_tell_which_models_run_here(monkeypatch):
    listed = {"ollama": ("gemma", "", "big:120b-cloud", "other:cloud"), "web": ("w",), "empty": ()}
    rows = [SimpleNamespace(id="ollama", label="Ollama", base_url="http://127.0.0.1:11434/v1"),
            SimpleNamespace(id="web", label="", base_url=""), SimpleNamespace(id="empty", label="E", base_url="")]
    facts = SimpleNamespace(providers=lambda: rows, models=listed.__getitem__,
                            route=lambda: SimpleNamespace(provider="web", model="w"))
    monkeypatch.setattr(runtime, "services", lambda: SimpleNamespace(models=facts))
    assert model.options() == {"main": {"provider": "web", "model": "w"}, "providers": [
        {"slug": "ollama", "name": "Ollama", "models": ["gemma", "big:120b-cloud", "other:cloud"], "local": ["gemma"]},
        {"slug": "web", "name": "web", "models": ["w"], "local": []}]}


# --------------------------------------------------------- the mail stays with the chosen model

def test_only_a_chosen_model_gets_the_dead_end():
    assert "fallback_chain" not in writer.slot_defaults(None)
    chain = writer.slot_defaults(PICK)["fallback_chain"]
    assert len({entry["base_url"] for entry in chain}) == 2
    assert all(entry["base_url"].startswith("http://127.0.0.1:0/") for entry in chain)


@pytest.mark.skipif(not HERMES, reason="needs Hermes itself")
@pytest.mark.parametrize("failure", ["limit", "no key"])
def test_hermes_does_not_hand_the_mail_to_its_main_model(failure, tmp_path):
    """With the real routing of Hermes: the chosen provider fails, the main model must not be asked."""
    asked = []

    class Provider(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            self.rfile.read(int(self.headers.get("content-length") or 0))
            name = self.path.split("/")[1]
            asked.append(name)
            body = json.dumps({"error": {"message": "limit"}} if name == "chosen" else {
                "id": "x", "object": "chat.completion", "created": 1, "model": "m", "choices": [
                    {"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "usual"}}]}).encode()
            self.send_response(429 if name == "chosen" else 200)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Provider)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    names = ["usual"] if failure == "no key" else ["usual", "chosen"]
    config = {
        "model": {"provider": "usual", "default": "m"},
        "providers": {n: {"name": n, "base_url": f"http://127.0.0.1:{server.server_address[1]}/{n}/v1",
                          "api_key": "sk-invented-0123456789"} for n in names},
        # Built-in slots instead of the plugin's own, which only exists in a running Hermes.
        "auxiliary": {"title_generation": writer.slot_defaults({"provider": "chosen", "model": "m"}),
                      "compression": {"provider": "usual", "model": "m"}}}
    (tmp_path / "config.yaml").write_text(json.dumps(config), encoding="utf-8")
    # A process of its own: Hermes and this plugin both have a module "tools", and no real key gets in.
    env = {k: v for k, v in os.environ.items() if not k.upper().endswith(("_KEY", "_TOKEN"))}
    env.update(HERMES_HOME=str(tmp_path), NO_PROXY="127.0.0.1", HTTPS_PROXY="http://127.0.0.1:9",
               PYTHONPATH=os.pathsep.join(p for p in sys.path if p and Path(p).resolve() not in (ROOT, ROOT / "tests")))
    code = ("import sys\nfrom agent.auxiliary_client import call_llm\n"
            "def ask(task):\n"
            "    r = call_llm(task=task, messages=[{'role': 'user', 'content': 'x'}], max_tokens=20)\n"
            "    return r.choices[0].message.content\n"
            "print('CONTROL', ask('compression'))\n"
            "try: print('ANSWER', ask('title_generation'))\n"
            "except Exception as e: print('REFUSED', type(e).__name__)")
    try:
        done = subprocess.run([sys.executable, "-P", "-c", code], env=env, cwd=tmp_path, capture_output=True,
                              text=True, timeout=90)
    finally:
        server.shutdown()
        server.server_close()
    assert "CONTROL usual" in done.stdout, done.stderr[-2000:]  # Hermes and the invented provider work
    assert "REFUSED" in done.stdout and "ANSWER" not in done.stdout
    assert asked.count("usual") == 1 and ("chosen" in asked) == (failure == "limit")


# --------------------------------------------------------------------------------- calls

def through(llm_complete):
    """Both ends of a call in this process."""
    return lambda call_id: "some other line\n" + model.answer(call_id, llm_complete) + "\nbye\n"


def test_call_goes_through_a_file_that_is_gone_afterwards():
    seen = {}

    def llm(messages, **options):
        seen.update(options, messages=messages, left=calls())
        return "Größe L ✓\nzweite Zeile"
    text = model.complete([{"role": "user", "content": "Grüße"}], run=through(llm), task="t", max_tokens=5)
    assert text == "Größe L ✓\nzweite Zeile"
    assert seen == {"messages": [{"role": "user", "content": "Grüße"}], "task": "t", "max_tokens": 5, "left": []}


def test_failed_calls_name_the_model_and_leave_no_mail_behind(store):
    def broken(*args, **kwargs):
        raise RuntimeError("limit\nreached " + "x" * 900)

    def late(call_id):
        raise subprocess.TimeoutExpired("hermes", 1)
    with pytest.raises(model.ModelError, match="main model of Hermes did not answer"):
        model.complete([], run=through(broken))
    store["writer"] = PICK
    with pytest.raises(model.ModelError) as caught:
        model.complete([], run=through(broken))
    assert str(caught.value).startswith("gemma (ollama) did not answer: limit reached") and len(str(caught.value)) < 400

    def switched(call_id):
        store["writer"] = {"provider": "p", "model": "other"}
        return through(broken)(call_id)
    with pytest.raises(model.ModelError, match="^gemma "):
        model.complete([], run=switched)
    with pytest.raises(model.ModelError, match="in time"):
        model.complete([], run=late)
    with pytest.raises(model.ModelError, match="could not start"):
        model.complete([], run=lambda call_id: "Traceback")
    assert calls() == []


def test_command_only_reads_prepared_calls():
    outside = runtime.data_dir() / "secret.json"
    outside.write_text('{"messages": [], "options": {}}', encoding="utf-8")
    for bad in ("../secret", "", "0" * 32):
        assert '"error"' in model.answer(bad, lambda *a, **k: pytest.fail("called"))
    assert outside.is_file()


def test_leftovers_of_a_killed_process_are_removed():
    old, new = (model._folder() / f"{c * 32}.json" for c in "ab")
    for path in (old, new):
        path.write_text("{}", encoding="utf-8")
    os.utime(old, (time.time() - 3 * model.CALL_LIMIT,) * 2)
    model._folder()
    assert calls() == [new]


def test_new_process_gets_the_profile_and_never_the_mail(monkeypatch):
    seen = {}

    def run(command, **options):
        seen.update(options, command=command)
        return SimpleNamespace(stdout="out")
    monkeypatch.setattr(model.subprocess, "run", run)
    monkeypatch.setattr(runtime, "services", lambda: SimpleNamespace(profile_home="/profiles/shop"))
    assert model._process("abc") == "out"
    assert seen["command"][-3:] == ["brieftaube", "complete", "abc"] and seen["env"]["HERMES_HOME"] == "/profiles/shop"
    assert 2 * seen["timeout"] < drafts.REWRITE_STALE


# ------------------------------------------------------------------------------- try-out

def test_try_out_uses_the_rules_but_leaves_no_draft(store):
    store.update(writer=PICK, shop_facts={"extra_facts": ["Rückgabe 30 Tage"]})
    asked, jobs = [], []

    def call(messages, **options):
        asked.append(messages[1]["content"])
        return "<reply>Klar, du hast 30 Tage. In 98 Tagen nicht mehr.</reply>"
    assert model.test_state() == {"state": "none"}
    started = model.start_test("de", call=call, spawn=jobs.append)
    assert started["state"] == "running" and started["model"] == "gemma"
    assert model.start_test("de", call=call, spawn=jobs.append)["state"] == "running" and len(jobs) == 1
    jobs.pop()()
    done = model.test_state()
    assert done["state"] == "done" and done["reply"].startswith("Klar") and done["unsupported"] == ["98 Tagen"]
    assert "Kim Muster" in done["mail"] and "Kim Muster" in asked[0] and "Rückgabe 30 Tage" in asked[0]
    assert isinstance(done["seconds"], int) and drafts.default_store().list() == []


def test_try_out_reports_a_failure_and_can_run_again(store):
    def broken(*args, **kwargs):
        raise model.ModelError("no answer")
    failed = model.start_test("xx", call=broken, spawn=lambda job: job())
    assert (failed["state"], failed["error"]) == ("failed", "no answer") and "Kim Sample" in failed["mail"]

    def no_thread(job):
        raise RuntimeError("no thread")
    with pytest.raises(RuntimeError):
        model.start_test(call=broken, spawn=no_thread)
    assert model.start_test(call=lambda *a, **k: "<reply>Hi</reply>", spawn=lambda job: job())["state"] == "done"


def test_profiles_do_not_see_each_others_try_out(store, tmp_path, monkeypatch):
    model.start_test(call=lambda *a, **k: "<reply>Hi</reply>", spawn=lambda job: job())
    monkeypatch.setattr(runtime, "data_dir", lambda: tmp_path / "other")
    assert model.test_state() == {"state": "none"}
