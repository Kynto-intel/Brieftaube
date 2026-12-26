"""The automatic run: look for new mails, write a draft for each customer mail, never send anything.

A Hermes job without AI (created by the page, dashboard/plugin_api.py) starts ``hermes brieftaube check`` every few minutes. Nothing new means no model
call. Only mails that arrive after switching the automation on are handled (``min_uid``).

State (``plugin-data/.../automation/state.json``): mailbox position, open tries, the last results and
the last run. The page and the run both write it, so every change happens under a short lock.
"""

from __future__ import annotations

import json
import os
import time
import uuid
from pathlib import Path

from . import drafts, mailcore, prepare, runtime, writer

FOLDER = "INBOX"
MINUTES = (5, 10, 15, 30, 60)
DEFAULT_MINUTES = 15
MAX_PER_RUN = 5
# A failed call (network, limit) costs 1 point, an unusable answer 4. At 12 the mail is given up.
GIVE_UP = 12
BAD_ANSWER = 4
LOG_SIZE = 40
RUN_STALE = 20 * 60
JOB_NAME = "Brieftaube: Mails prüfen"


class AutomationError(Exception):
    """Something the user has to know or fix."""


class Busy(AutomationError):
    """Another run is still going."""


# --------------------------------------------------------------------------------- state

def _dir() -> Path:
    path = runtime.data_dir() / "automation"
    path.mkdir(parents=True, exist_ok=True)
    return path


def read_state() -> dict:
    try:
        state = json.loads((_dir() / "state.json").read_text(encoding="utf-8"))
        return state if isinstance(state, dict) else {}
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        raise AutomationError(f"The automation state is unreadable: {exc}") from None


def update_state(change) -> dict:
    with drafts.file_lock(_dir() / ".state.lock"):
        state = read_state()
        change(state)
        tmp = _dir() / f".state.{uuid.uuid4().hex}.tmp"
        tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, _dir() / "state.json")
        return state


def config() -> dict:
    raw = runtime.setting("automation")
    raw = raw if isinstance(raw, dict) else {}
    minutes = raw.get("minutes")
    return {"enabled": raw.get("enabled") is True, "minutes": minutes if minutes in MINUTES else DEFAULT_MINUTES}


def running() -> bool:
    try:
        return time.time() - (_dir() / ".run.lock").stat().st_mtime < RUN_STALE
    except FileNotFoundError:
        return False


# ----------------------------------------------------------------------------------- run

def _log(state: dict, mail: dict, outcome: str, reason: str = "") -> None:
    entry = {"uid": str(mail.get("uid")), "folder": str(mail.get("folder") or FOLDER), "outcome": outcome,
             "from": mail.get("from_addr") or "", "subject": mail.get("subject") or "",
             "reason": reason, "at": drafts._iso(time.time())}
    old = [e for e in state.get("log") or [] if (e.get("uid"), e.get("folder")) != (entry["uid"], entry["folder"])]
    state["log"] = [entry, *old][:LOG_SIZE]


def handle_mail(mail: dict, folder: str, complete, store, shopify_factory, requested: bool) -> dict:
    """One mail: {"outcome": drafted | skipped | exists, "reason", "draft_id"}.
    Raises on anything that may work on the next try. ``requested``: the user asked for this mail."""
    ready = prepare.prepare(mail, folder, store, shopify_factory)
    case = ready["case"]
    if ready["existing"]:
        return {"outcome": "exists"}
    own = str(mailcore.config().get("address") or "").casefold()
    if own and str(mail.get("from_addr") or "").casefold() == own and not requested:
        return {"outcome": "skipped", "reason": "own_address"}
    if case["classification"]["primary"] == "not_customer" and not requested:
        return {"outcome": "skipped", "reason": "newsletter_or_system"}
    problem = ready["setup_error"] or (case.get("lookup") or {}).get("error")
    if problem:  # without order data the reply would be wrong, so better none yet
        raise AutomationError("Shopify: " + str(problem))
    out = writer.write(case, complete, may_skip=not requested)
    if "skip" in out:
        return {"outcome": "skipped", "reason": out["skip"]}
    stored = store.get_case(ready["case_id"])
    reply = stored["reply"]
    try:
        draft = store.create_unique(
            to=reply["to"], subject=reply["subject"], body=out["reply"], in_reply_to=reply["in_reply_to"],
            references=reply["references"], source=reply["source"], case_id=ready["case_id"],
            case_summary={**stored["summary"], "unsupported": writer.unsupported(out["reply"], case)},
            origin="auto")
    except drafts.DraftExists:
        return {"outcome": "exists"}
    return {"outcome": "drafted", "draft_id": draft["id"]}


def _next(position: dict, state: dict) -> tuple[list[tuple[str, str, bool]], int]:
    """(work of this run, how many mails wait for the next one). Requests of the user come first."""
    work = [(str(r["uid"]), str(r.get("folder") or FOLDER), True) for r in state.get("requests") or []]
    done, tries = state.get("done") or {}, state.get("tries") or {}
    fresh = [u for u in position["uids"] if u not in done and (u, FOLDER, True) not in work]
    fresh.sort(key=lambda u: (tries.get(u, 0), int(u)))
    room = max(0, MAX_PER_RUN - len(work))
    return work[:MAX_PER_RUN] + [(u, FOLDER, False) for u in fresh[:room]], len(fresh[room:])


def check(complete, *, mail=mailcore, store=None, shopify_factory=prepare.shopify) -> dict:
    """One complete run. Returns the summary that is also stored as ``last_run``."""
    store = store or drafts.default_store()
    try:
        with drafts.file_lock(_dir() / ".run.lock", stale=RUN_STALE, wait=0) as beat:
            return _check(complete, mail, store, shopify_factory, beat)
    except drafts.LockBusy:
        raise Busy("Another run is still going.") from None


def _check(complete, mail, store, shopify_factory, beat) -> dict:
    run = {"started_at": drafts._iso(time.time()), "finished_at": None, "ok": True, "error": "", "drafted": 0,
           "skipped": 0, "failed": 0, "waiting": 0}
    try:
        state = read_state()
        if not config()["enabled"] and not state.get("requests"):
            return {**run, "off": True}
        position = {"uids": []}
        if config()["enabled"]:
            position = mail.position(FOLDER, state.get("min_uid"))
            if state.get("min_uid") is None or position["uidvalidity"] != state.get("uidvalidity"):
                # First run or the provider renumbered the mailbox: start at the newest mail.
                reset = state.get("min_uid") is not None
                state = update_state(lambda s: _set_position(s, position))
                position = {**position, "uids": []}
                run["note"] = "mailbox_renumbered" if reset else "started"
        work, run["waiting"] = _next(position, state)
        for uid, folder, requested in work:
            beat()
            _one(uid, folder, requested, run, complete, mail, store, shopify_factory)
        if config()["enabled"]:
            update_state(lambda s: _advance(s, position))
    except Exception as exc:
        run["ok"], run["error"] = False, str(exc)[:300]
    run["finished_at"] = drafts._iso(time.time())
    update_state(lambda s: s.__setitem__("last_run", run))
    return run


def _one(uid, folder, requested, run, complete, mail, store, shopify_factory) -> None:
    item = {"uid": uid, "folder": folder}
    key = uid if folder == FOLDER else f"{folder}/{uid}"
    try:
        item = mail.read_mail(uid=uid, folder=folder, mark_seen=False)
        res = handle_mail(item, folder, complete, store, shopify_factory, requested)
    except Exception as exc:
        reason = str(exc)[:300]
        points = BAD_ANSWER if isinstance(exc, writer.BadOutput) else 1

        def failed(s):
            tries = s.setdefault("tries", {})
            tries[key] = tries.get(key, 0) + points
            if requested or tries[key] >= GIVE_UP:  # a request is not repeated in the background
                _finish(s, key, uid, folder)
                _log(s, item, "failed", reason)
        update_state(failed)
        run["failed"] += 1
        run["ok"], run["error"] = False, reason
        return

    def finished(s):
        _finish(s, key, uid, folder)
        if res["outcome"] != "exists" or requested:
            _log(s, item, res["outcome"], res.get("reason", ""))
    update_state(finished)
    if res["outcome"] in ("drafted", "skipped"):
        run[res["outcome"]] += 1


def _finish(state: dict, key: str, uid: str, folder: str) -> None:
    (state.get("tries") or {}).pop(key, None)
    if folder == FOLDER:
        state.setdefault("done", {})[uid] = 1
    state["requests"] = [r for r in state.get("requests") or []
                         if (str(r.get("uid")), str(r.get("folder") or FOLDER)) != (uid, folder)]


def _set_position(state: dict, position: dict) -> None:
    state.update({"uidvalidity": position["uidvalidity"], "min_uid": position["max_uid"], "done": {}, "tries": {}})


def _advance(state: dict, position: dict) -> None:
    """Move the start mark past everything finished, so the bookkeeping stays small."""
    done = state.get("done") or {}
    still_open = [int(u) for u in position["uids"] if u not in done]
    mark = min(still_open) - 1 if still_open else position.get("max_uid", 0)
    state["min_uid"] = max(int(state.get("min_uid") or 0), mark)
    state["done"] = {u: 1 for u in done if int(u) > state["min_uid"]}
    alive = {str(u) for u in still_open}
    state["tries"] = {u: n for u, n in (state.get("tries") or {}).items() if u in alive}


# ------------------------------------------------------------------------- switch and job

def clean_model(payload: dict) -> dict:
    """{"provider", "model"}; both empty means: the model Hermes uses."""
    out = {}
    for key in ("provider", "model"):
        value = str(payload.get(key) or "").strip()
        if len(value) > 200 or any(c.isspace() or ord(c) < 32 for c in value):
            raise AutomationError(f"{key}: not a valid name")
        out[key] = value
    if bool(out["provider"]) != bool(out["model"]):
        raise AutomationError("Choose provider and model, or neither.")
    return out


def save(payload: dict, jobs, mail=mailcore) -> dict:
    """Store switch, interval and model. Switching on marks the newest mail as the starting point.
    ``jobs``: the scheduled job of this profile (get, ensure, remove, run)."""
    minutes = payload.get("minutes")
    if minutes not in MINUTES or isinstance(minutes, bool):
        raise AutomationError("minutes: one of " + ", ".join(map(str, MINUTES)))
    enabled = payload.get("enabled") is True
    model = clean_model(payload)
    before, state = config(), read_state()
    if enabled:
        if not before["enabled"] or state.get("min_uid") is None:
            position = mail.position(FOLDER, None)  # fails here if the mailbox does not work
            update_state(lambda s: _set_position(s, position))
        job_id = jobs.ensure(state.get("job_id") or "", minutes)
        update_state(lambda s: s.__setitem__("job_id", job_id))
    else:
        jobs.remove(state.get("job_id") or "")
        update_state(lambda s: s.update({"job_id": "", "requests": []}))
    runtime.save_setting("writer", model)
    runtime.save_setting("automation", {"enabled": enabled, "minutes": minutes})
    return status(jobs)


def status(jobs) -> dict:
    state, cfg = read_state(), config()
    try:
        job = jobs.get(state.get("job_id") or "")
    except Exception:
        job = None
    stored = runtime.setting("writer")
    stored = stored if isinstance(stored, dict) else {}
    return {
        **cfg, "choices": list(MINUTES), "running": running(),
        "job_active": bool(job and job.state not in ("paused", "completed")),
        "next_run_at": job.next_run_at if job else None,
        "provider": str(stored.get("provider") or ""), "model": str(stored.get("model") or ""),
        "last_run": state.get("last_run"), "log": state.get("log") or [],
        "requested": [str(r.get("uid")) for r in state.get("requests") or []],
    }


def request(jobs, uid=None, folder: str = FOLDER) -> dict:
    """Run now. With ``uid``: write a draft for this mail, also if it was skipped or is older."""
    job_id = read_state().get("job_id") or ""
    if not config()["enabled"] or not jobs.get(job_id):
        raise AutomationError("The automation is off.")
    if uid is not None:
        uid, folder = mailcore._check_uid(uid), str(folder or FOLDER)
        known = drafts.default_store().source_status().get((uid, folder))
        if known:
            raise AutomationError(f"This mail already has a draft (status: {known}).")

        def add(s):
            entry = {"uid": uid, "folder": folder}
            waiting = [r for r in s.get("requests") or [] if r != entry]
            if len(waiting) >= MAX_PER_RUN:
                raise AutomationError("Too many requests are waiting already.")
            s["requests"] = [*waiting, entry]
        update_state(add)
    jobs.run(job_id)
    return status(jobs)


# ------------------------------------------------------------------------------- command

def cli_run(complete) -> str:
    """One run for the scheduled job. Returns what went wrong, or an empty text."""
    try:
        return check(complete)["error"]
    except Busy:
        return ""
