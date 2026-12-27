"""Agent tool handlers. Every handler returns a JSON string and never raises."""

from __future__ import annotations

import json

from . import cases, drafts, mailcore, prepare, privacy, runtime, shopify_client


def _out(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False)


def _err(e) -> str:
    return _out({"error": str(e)})


def _shopify():
    return prepare.shopify()


def list_mails(args: dict, **kwargs) -> str:
    try:
        res = mailcore.list_mails(
            folder=str(args.get("folder") or "INBOX"),
            limit=max(1, min(int(args.get("limit") or 20), 100)),
            offset=max(0, int(args.get("offset") or 0)),
            unread_only=bool(args.get("unread_only")),
        )
        lines = [f"Folder {res['folder']}: {res['total']} mails, {res['unread']} unread."]
        for mail in res["mails"]:
            flag = "" if mail["seen"] else "[NEW] "
            date = (mail.get("date") or "")[:16].replace("T", " ")
            sender = mail["from_name"] or mail["from_addr"] or "?"
            lines.append(f"{flag}uid={mail['uid']} | {date} | {sender} | {mail['subject']}")
        return _out({"result": "\n".join(lines)})
    except Exception as e:
        return _err(e)


def read_mail(args: dict, **kwargs) -> str:
    try:
        max_chars = max(500, min(int(args.get("max_chars") or 6000), 60000))
        res = mailcore.read_mail(
            uid=str(args.get("uid") or ""),
            folder=str(args.get("folder") or "INBOX"),
            mark_seen=bool(args.get("mark_seen", True)),
        )
        text = res.get("text") or ""
        if len(text) > max_chars:
            text = text[:max_chars] + f"\n\n[... shortened to {max_chars} characters]"
        sender = f"{res['from_name']} <{res['from_addr']}>" if res["from_name"] else res["from_addr"]
        parts = [f"Subject: {res['subject']}", f"From: {sender}", f"To: {res['to']}",
                 f"Date: {res['date']}"]
        if res.get("cc"):
            parts.append(f"Cc: {res['cc']}")
        if res.get("attachments"):
            parts.append("Attachments: " + ", ".join(
                f"{a['name']} ({a['type']}, {a['size']} bytes)" for a in res["attachments"]))
        parts += ["", text]
        privacy.record(res, "chat")
        return _out({"result": "\n".join(parts), "uid": res["uid"], "folder": res["folder"]})
    except Exception as e:
        return _err(e)


def triage(args: dict, **kwargs) -> str:
    try:
        settings = runtime.settings()
        mails = mailcore.fetch_messages(
            folder=str(args.get("folder") or "INBOX"),
            unread_only=not bool(args.get("include_read")),
            limit=max(1, min(int(args.get("limit") or 20), 50)),
        )
        folder = str(args.get("folder") or "INBOX")
        known = drafts.default_store().source_status()
        entries = []
        for mail in mails:
            entry = cases.triage_entry(mail, settings)
            entry["draft"] = known.get((str(mail.get("uid")), str(mail.get("folder") or folder)))
            entries.append(entry)
        unread_only = not bool(args.get("include_read"))
        what = "unread mails" if unread_only else "mails"
        checked = (f"Checked live: folder {folder} of the connected mailbox (this is the shop's real "
                   f"mail account). Found {len(entries)} {what}.")
        if not entries:
            checked += (" There is nothing new to answer. This is a real result, not a connection problem. "
                        "Mails that were already read are not listed; call again with include_read=true "
                        "to see them.")
        return _out({
            "summary": checked,
            "count": len(entries),
            "mails": entries,
            "next_step": ("Call brieftaube_prepare_reply(uid) for each customer mail you answer. Skip mails "
                          "whose 'draft' is set: a draft already exists (draft), is being sent (sending) "
                          "or was sent (sent)."),
        })
    except Exception as e:
        return _err(e)


def prepare_reply(args: dict, **kwargs) -> str:
    try:
        folder = str(args.get("folder") or "INBOX")
        mail = mailcore.read_mail(uid=str(args.get("uid") or ""), folder=folder, mark_seen=False)
        ready = prepare.prepare(mail, folder, drafts.default_store(), _shopify)
        case = ready["case"]
        if ready["existing"]:
            case["notes"].append(f"A draft for this mail already exists (status: {ready['existing']}). Do not "
                                 "create another one unless the user asks (then use replace_existing=true).")
        privacy.record(mail, "chat")
        return _out({"case_id": ready["case_id"], **case})
    except Exception as e:
        return _err(e)


def create_draft(args: dict, **kwargs) -> str:
    try:
        store = drafts.default_store()
        body = str(args.get("body") or "")
        if not body.strip():
            return _err("The draft body is empty.")
        case_id = str(args.get("case_id") or "").strip()
        replace = args.get("replace_existing") is True
        if case_id:
            case = store.get_case(case_id)
            if not case:
                return _err("Unknown case_id. Call brieftaube_prepare_reply first.")
            reply = case["reply"]
            draft = store.create_unique(
                replace_existing=replace,
                to=reply["to"],
                subject=str(args.get("subject") or "").strip() or reply["subject"],
                body=body,
                in_reply_to=reply.get("in_reply_to", ""),
                references=reply.get("references", ""),
                source=reply.get("source"),
                case_id=case_id,
                case_summary=case.get("summary"),
            )
        else:
            to = str(args.get("to") or "").strip()
            subject = str(args.get("subject") or "").strip()
            if not to or "@" not in to or not subject:
                return _err("Without case_id, 'to' (an e-mail address) and 'subject' are required.")
            draft = store.create_unique(replace_existing=replace, to=to, subject=subject, body=body)
        return _out({
            "result": (
                "Draft stored, nothing was sent. Put the directive below unchanged on its own line "
                "in your next chat answer (no code block). The user reviews, edits and sends it there."
            ),
            "draft_id": draft["id"],
            "directive": f'::brieftaube-mail-draft{{id="{draft["id"]}"}}',
        })
    except drafts.DraftExists as e:
        old = e.draft
        res = {
            "result": (
                f"No new draft was created: this mail already has one (status: {old['status']}). Do not try "
                "again. Tell the user. Only if the user asks in this chat for a new or changed draft, call "
                "again with replace_existing=true."
            ),
            "existing_draft_id": old["id"],
            "status": old["status"],
        }
        if old["status"] == "draft":
            res["result"] += " To show the existing card, put the directive below on its own line."
            res["directive"] = f'::brieftaube-mail-draft{{id="{old["id"]}"}}'
        return _out(res)
    except Exception as e:
        return _err(e)


def delete_mail(args: dict, **kwargs) -> str:
    try:
        uid = str(args.get("uid") or "")
        res = mailcore.move_mail_to_trash(uid=uid, folder=str(args.get("folder") or "INBOX"))
        res["result"] = f"Mail {uid} was moved to {res['trash']}."
        return _out(res)
    except Exception as e:
        return _err(e)


def mail_status(args: dict, **kwargs) -> str:
    try:
        res = mailcore.status()
        shop = "set up" if shopify_client.configured(runtime.env_value) else "not set up"
        return _out({"result": (
            f"Brieftaube connected: {res['address']} via {res['imap_host']}. {res['folders']} "
            f"folders, inbox: {res['inbox_total']} mails, {res['inbox_unread']} unread. "
            f"Shopify: {shop}."
        )})
    except Exception as e:
        return _err(e)
