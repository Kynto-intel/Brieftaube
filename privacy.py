"""What happens to the data of one mail: the details on the page, and a log of when a mail went to a model.

The details are built with the same functions as a real reply, so they show what the model gets and not a description
of it. The log holds no content and no address: a key made from the Message-ID, the time, the model and a fingerprint
of the data. The fingerprint tells whether it was the same as what the page shows now.
"""

from __future__ import annotations

import hashlib
import json
import time

from . import classify, drafts, mailcore, model, prepare, replies, runtime, shopify_client, textutil, writer

LOG_DAYS = 365
MAX_CALLS = 20  # per mail, the newest


# ----------------------------------------------------------------------------------- log

def _path():
    return runtime.data_dir() / "privacy.json"


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:32]


def _key(mail: dict) -> str:
    """The Message-ID stays the same when the mail is moved to another folder, the uid does not."""
    return _hash(str(mail.get("message_id") or "") or json.dumps([mail.get(k) for k in ("folder", "uid", "date")]))


def _change(change) -> dict:
    with drafts.file_lock(runtime.data_dir() / ".privacy.lock"):
        try:
            log = drafts.read_json(_path())
        except FileNotFoundError:
            log = {"since": time.time(), "mails": {}}
        oldest = time.time() - LOG_DAYS * 86400
        log["since"] = max(log["since"], oldest)
        kept = {key: [c for c in calls if c["at"] >= oldest] for key, calls in log["mails"].items()}
        log["mails"] = {key: calls for key, calls in kept.items() if calls}
        change(log["mails"])
        drafts.write_json(_path(), log)
        return log


def record(mail: dict, via: str, content: str = "", hint: bool = False) -> None:
    """Note that this mail goes to a model now. ``via``: page, auto or chat. In the chat the plugin does not know
    the model. Raises if the log cannot be written: then nothing is sent, so the log never says too little."""
    where = model.destination() if via != "chat" else {}
    call = {"at": time.time(), "via": via, "hint": hint, "fingerprint": _hash(content) if content else "",
            **{k: where.get(k) for k in ("provider", "model", "label", "local", "main")}}

    def add(mails):
        mails[_key(mail)] = [*mails.get(_key(mail), []), call][-MAX_CALLS:]
    _change(add)


def logged(complete, mail: dict, via: str, note: str = ""):
    """``complete`` with an entry in the log before each call."""
    def call(messages, **options):
        record(mail, via, messages[1]["content"], bool(note))
        return complete(messages, **options)
    return call


# ------------------------------------------------------------------------------- details

def describe(mail: dict, shopify_factory=prepare.shopify) -> dict:
    """Everything the page shows for one mail. Looks up the order like a reply would, but calls no model."""
    case, setup_error = prepare.build(mail, shopify_factory)
    system, user = (m["content"] for m in writer.messages(case, may_skip=False))
    log = _change(lambda mails: None)
    lookup, text = case["lookup"], case["mail"]["text_without_quotes"]
    sorted_as = classify.classify(mail.get("subject"), text, mail.get("headers"), mail.get("from_addr"),
                                  runtime.settings())
    address, sender = str(mail.get("from_addr") or ""), str(mail.get("from_name") or "").strip()
    return {
        "log": {"since": drafts._iso(log["since"]),
                "calls": [{**{k: v for k, v in c.items() if k != "fingerprint"}, "at": drafts._iso(c["at"]),
                           "same": c["fingerprint"] == _hash(user) if c["fingerprint"] else None}
                          for c in reversed(log["mails"].get(_key(mail), []))]},
        "sorting": {**{k: sorted_as[k] for k in ("primary", "secondary", "confidence", "sub_intents")},
                    "words": sorted_as["matched_words"], "reasons": sorted_as.get("not_customer_reasons") or []},
        "topic_names": replies.topic_names(runtime.settings()),
        "mail_server": mailcore.config().get("imap_host") or "",
        "shop": {"domain": runtime.env_value(shopify_client.ENV_KEYS["domain"]), "test": bool(case.get("test")),
                 **{k: lookup.get(k) for k in ("method", "ownership", "searched_numbers", "not_found_numbers",
                                               "withheld_numbers")},
                 "error": setup_error or lookup.get("error") or ""},
        "model": model.destination(),
        "data": user,
        "name_from": case["customer_name_from"],
        "sender_name": sender if sender and sender.casefold() not in user.casefold() else "",
        "instructions": system,
        "address": address,
        "address_in_data": bool(address) and address.casefold() in user.casefold(),
        "quotes_removed": "".join(textutil.strip_quotes(mail.get("text")).split()) != "".join((mail.get("text") or "").split()),
    }
