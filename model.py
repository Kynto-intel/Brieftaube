"""Which model writes the replies: the choice of the user, what happens to the mail there, and a try-out.

Every reply is written through ``hermes brieftaube complete``, one new process per call, for two reasons:

- Hermes reads the model of a plugin's slot when it loads the plugin. A new process loads the current choice, so it
  counts right away and no mail goes to a model that was replaced meanwhile.
- ``writer.NO_FALLBACK`` keeps a mail with the chosen model, but only for the first failed call of a process: Hermes
  then skips the dead ends for a minute and would hand the next mail to its main model.
"""

from __future__ import annotations

import contextvars
import json
import os
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit

from . import cases, drafts, replies, runtime, writer

COMMAND = "brieftaube complete"
MARK = "BRIEFTAUBE-ANSWER "  # Hermes or another plugin may print something as well
CALL_LIMIT = 280  # seconds; writer.write calls twice at most, drafts.REWRITE_STALE is 10 minutes
MAX_ERROR = 300

SAMPLES = {
    "de": ("Shirt zu klein", "Hallo,\n\nmein Shirt ist leider zu klein. Kann ich es zurückschicken, und wie läuft das "
           "bei euch ab?\n\nViele Grüße\nKim Muster"),
    "en": ("Shirt too small", "Hello,\n\nmy shirt is too small. Can I send it back, and how does that work?\n\n"
           "Kind regards\nKim Sample"),
}


class ModelError(Exception):
    """Something the user has to know or fix."""


# -------------------------------------------------------------------------------- choice

def chosen() -> dict:
    """The stored choice, both parts empty for the main model of Hermes."""
    stored = runtime.setting("writer")
    stored = stored if isinstance(stored, dict) else {}
    out = {key: str(stored.get(key) or "") for key in ("provider", "model")}
    return out if all(out.values()) else {"provider": "", "model": ""}


def clean(payload: dict) -> dict:
    """The model for the replies: both empty (the model of Hermes) or provider and model."""
    out = {}
    for key in ("provider", "model"):
        value = str(payload.get(key) or "").strip()
        if len(value) > 200 or any(c.isspace() or ord(c) < 32 for c in value):
            raise ModelError(f"{key}: not a valid name")
        out[key] = value
    if bool(out["provider"]) != bool(out["model"]):
        raise ModelError("Choose provider and model, or neither.")
    return out


def save(payload: dict) -> dict:
    runtime.save_setting("writer", clean(payload))
    return chosen()


def is_local(base_url: str) -> bool:
    """Only an address of this computer counts. Unknown is not local: never promise too much."""
    try:
        host = (urlsplit(base_url or "").hostname or "").lower()
    except ValueError:
        return False
    return host in ("localhost", "::1") or host.startswith("127.")


def runs_elsewhere(name: str) -> bool:
    """Ollama passes models named like this on to its cloud, although the address is the local one."""
    return name.lower().endswith(("-cloud", ":cloud"))


def options() -> dict:
    """Providers that are set up in this profile, with their models, from Hermes' own list."""
    facts = runtime.services().models
    rows = []
    for row in facts.providers():
        names = [m for m in facts.models(row.id) if m]
        if names:
            local = is_local(row.base_url)
            rows.append({"slug": row.id, "name": row.label or row.id, "models": names,
                         "local": [m for m in names if local and not runs_elsewhere(m)]})
    main = facts.route()
    return {"providers": rows, "main": {"provider": main.provider, "model": main.model}}


def destination() -> dict:
    """Where a reply written now goes: provider, model and whether that is on this computer (None: not known)."""
    pick, row = chosen(), None
    main = not pick["model"]
    try:
        facts = runtime.services().models
        if main:
            route = facts.route()
            pick = {"provider": str(route.provider or ""), "model": str(route.model or "")}
        row = next((r for r in facts.providers() if r.id == pick["provider"]), None)
    except Exception:  # the list of Hermes is only needed for the note about the place
        pass
    local = is_local(row.base_url) and not runs_elsewhere(pick["model"]) if row else None
    return {**pick, "label": (row.label if row else "") or pick["provider"], "local": local, "main": main}


# --------------------------------------------------------------------------------- calls

def _folder() -> Path:
    path = runtime.data_dir() / "calls"
    path.mkdir(parents=True, exist_ok=True)
    for left in path.glob("*.json"):  # of a process that was killed
        try:
            if time.time() - left.stat().st_mtime > 2 * CALL_LIMIT:
                left.unlink()
        except OSError:
            pass
    return path


def _process(call_id: str) -> str:
    """Run the command of this plugin in a new Hermes process and return what it printed."""
    env = {**os.environ, "HERMES_HOME": str(runtime.services().profile_home), "PYTHONUTF8": "1",
           "PYTHONPATH": os.pathsep.join(p for p in sys.path if p)}
    done = subprocess.run([sys.executable, "-P", "-m", "hermes_cli.main", *COMMAND.split(), call_id], env=env,
                          stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=CALL_LIMIT,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return done.stdout


def complete(messages: list[dict], *, run=_process, **options) -> str:
    """Like ``services.llm.complete``, with the model that is chosen right now.

    The mail goes to the new process in a file, because other programs can see arguments and Hermes may run the
    plugin without its input. The file is gone as soon as it was read."""
    call_id, label = uuid.uuid4().hex, _label()
    path = _folder() / f"{call_id}.json"
    try:
        drafts.write_json(path, {"messages": messages, "options": options})
        printed = run(call_id)
    except subprocess.TimeoutExpired:
        raise ModelError(f"{label} did not answer in time.") from None
    finally:
        drafts.patient(lambda: path.unlink(missing_ok=True))
    lines = [line for line in printed.splitlines() if line.startswith(MARK)]
    if not lines:
        raise ModelError("Hermes could not start the model call.")
    result = json.loads(lines[-1][len(MARK):])
    if "text" not in result:
        raise ModelError(f"{label} did not answer: {result.get('error') or 'unknown error'}")
    return result["text"]


def _label() -> str:
    pick = chosen()
    return f"{pick['model']} ({pick['provider']})" if pick["model"] else "The main model of Hermes"


def answer(call_id: str, llm_complete) -> str:
    """The other end of ``complete``: one call in this process, the result as one line."""
    try:
        if not drafts.valid_id(call_id):
            raise ModelError("This command is only for the Brieftaube page.")
        path = _folder() / f"{call_id}.json"
        call = drafts.read_json(path)
        drafts.patient(lambda: path.unlink(missing_ok=True))
        out = {"text": llm_complete(call["messages"], **call["options"])}
    except Exception as exc:
        out = {"error": " ".join((str(exc) or type(exc).__name__).split())[:MAX_ERROR]}
    return MARK + json.dumps(out)


# ------------------------------------------------------------------------------- try-out

_tests: dict[str, dict] = {}  # by profile, so two profiles in one process do not see each other's
_tests_lock = threading.Lock()


def _spawn(job) -> None:
    threading.Thread(target=contextvars.copy_context().run, args=(job,), name="brieftaube-model", daemon=True).start()


def _profile() -> str:
    return str(runtime.data_dir())


def sample_case(language: str) -> dict:
    """An invented mail with the real shop facts and rules, so the answer shows what customers would get."""
    subject, text = SAMPLES.get(language, SAMPLES["en"])
    settings = runtime.settings()
    signature = replies.load_signature(settings, runtime.data_dir())
    return cases.build_case({"from_name": text.rsplit("\n", 1)[-1], "from_addr": "kim@example.com",
                             "subject": subject, "text": text}, settings, None, signature=signature["enabled"])


def start_test(language: str = "en", *, call=None, spawn=_spawn) -> dict:
    """Let the chosen model answer the invented mail. Returns at once; ``test_state`` has the result."""
    key, case = _profile(), sample_case(language)
    with _tests_lock:
        if _tests.get(key, {}).get("state") == "running":
            return dict(_tests[key])
        started = time.monotonic()
        base = {**chosen(), "mail": case["mail"]["text_without_quotes"]}
        _tests[key] = {**base, "state": "running"}

    def job():
        try:
            out = writer.write(case, call or complete, may_skip=False)
            result = {"state": "done", **out, "unsupported": writer.unsupported(out, case)}
        except Exception as exc:
            result = {"state": "failed", "error": str(exc) or type(exc).__name__}
        with _tests_lock:
            _tests[key] = {**base, **result, "seconds": round(time.monotonic() - started)}
    try:
        spawn(job)
    except Exception:
        with _tests_lock:
            _tests.pop(key, None)
        raise
    return test_state()


def test_state() -> dict:
    with _tests_lock:
        return dict(_tests.get(_profile()) or {"state": "none"})
