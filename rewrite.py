"""Write a draft again, or the first one for a mail, right when the user asks for it on the page.

A model needs longer than a page request may take, so the work runs in a thread and the draft itself carries
the state ("rewrite"). Like everything else here it only ever stores a draft.
"""

from __future__ import annotations

import contextvars
import threading

from . import cases, contacts, drafts, mailcore, prepare, privacy, replies, runtime, writer

MAX_NOTE = 500


def _spawn(job) -> None:
    # The copied context keeps the services of the profile this request belongs to.
    threading.Thread(target=contextvars.copy_context().run, args=(job,), name="brieftaube-rewrite", daemon=True).start()


def clean_note(value) -> str:
    note = " ".join(str(value or "").split())
    if len(note) > MAX_NOTE:
        raise drafts.DraftError(f"The hint can be at most {MAX_NOTE} characters.")
    return note


def start(draft_id: str, note="", *, complete, confirm=(), answers=(), store=None, spawn=_spawn, mail=mailcore,
          shopify_factory=prepare.shopify) -> dict:
    """Begin a new version of a draft and return at once. The old text stays until the new one is there.
    ``confirm``: withheld orders the user says belong to this customer. ``answers``: open points the user has checked."""
    store = store or drafts.default_store()
    note = clean_note(note)
    draft = store.begin_rewrite(draft_id, replies.clean_answers(answers, store.get(draft_id)))
    token = draft["rewrite"]["token"]

    def job():
        try:
            _write(store, draft, token, note, complete, mail, shopify_factory, confirm)
        except Exception as exc:
            store.fail_rewrite(draft_id, token, str(exc) or type(exc).__name__)
    try:
        spawn(job)
    except Exception as exc:
        store.fail_rewrite(draft_id, token, str(exc))
        raise
    return store.get(draft_id)


def _write(store, draft, token, note, complete, mail, shopify_factory, confirm=()) -> None:
    source = draft["source"]
    # The copy first: the mail may have been deleted in the mailbox in the meantime.
    original = contacts.kept(draft) or mail.read_mail(uid=source["uid"], folder=source.get("folder") or "INBOX", mark_seen=False)
    if draft.get("in_reply_to") and (original.get("message_id") or "") != draft["in_reply_to"]:
        raise drafts.DraftError("The original mail is no longer in this folder.")  # the server renumbered it
    if confirm:
        store.confirm_orders(draft["id"], confirm, original)
    contacts.refresh()
    ready = prepare.prepare(original, source.get("folder") or "INBOX", store, shopify_factory, history=True)
    prepare.require_order_data(ready)
    case = ready["case"]
    answers = draft.get("answers") or []
    hint = " ".join([note, *(a["answer"] for a in answers)]).strip()
    out = writer.write(case, privacy.logged(complete, original, "page", hint), may_skip=False, note=note, answers=answers)
    summary = {**cases.case_summary(case), "unsupported": writer.unsupported(out, case, hint)}
    store.finish_rewrite(draft["id"], token, body=out["reply"], subject=out["subject"], case_id=ready["case_id"], case_summary=summary)


def suggest(uid, folder="INBOX", *, complete, again=False, store=None, spawn=_spawn, mail=mailcore,
            shopify_factory=prepare.shopify) -> dict:
    """First draft for one mail. Raises DraftExists if the mail already has one. A mail that was answered gets
    another draft only with ``again``, or if it is a test: then the reply cannot reach a customer."""
    store = store or drafts.default_store()
    original = mail.read_mail(uid=uid, folder=folder, mark_seen=False)
    reply = cases.reply_context(original)
    test = cases.test_mark(original, runtime.settings()) or None
    draft = store.create_unique(
        after_sent=again or bool(test), to=reply["to"], subject=reply["subject"], body="", in_reply_to=reply["in_reply_to"],
        references=reply["references"], source=reply["source"],
        case_summary=test)
    return start(draft["id"], complete=complete, store=store, spawn=spawn, mail=mail, shopify_factory=shopify_factory)
