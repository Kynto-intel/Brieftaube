"""Brieftaube backend: REST routes for the desktop UI, mounted at /api/plugins/brieftaube/*.

Hermes builds the router once (``dashboard_backend``) and hands over the services of the profile each
request is for. It loads this file as a stand-alone module, so the plugin package next to it is imported here,
see ``_package``. IMAP, SMTP and Shopify calls run in a worker thread to keep the event loop free.
"""

from __future__ import annotations

import asyncio
import importlib
import importlib.util
import json
import re
import sys
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends

_ROOT = Path(__file__).resolve().parent.parent


def _package():
    """Load the package under a new name each time. After an update Hermes loads this file again while it keeps
    running, but leaves the package in ``sys.modules``: with a fixed name the new routes would call the old code.
    Requests that are still being served keep their own complete copy."""
    name = f"{__name__}._pkg_{uuid.uuid4().hex[:8]}"
    spec = importlib.util.spec_from_file_location(
        name, _ROOT / "__init__.py", submodule_search_locations=[str(_ROOT)]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return name


_PKG = _package()
mailcore = importlib.import_module(f"{_PKG}.mailcore")
providers = importlib.import_module(f"{_PKG}.providers")
runtime = importlib.import_module(f"{_PKG}.runtime")
drafts = importlib.import_module(f"{_PKG}.drafts")
replies = importlib.import_module(f"{_PKG}.replies")
classify = importlib.import_module(f"{_PKG}.classify")
shopify_client = importlib.import_module(f"{_PKG}.shopify_client")
automation = importlib.import_module(f"{_PKG}.automation")
rewrite = importlib.import_module(f"{_PKG}.rewrite")
model = importlib.import_module(f"{_PKG}.model")
writer = importlib.import_module(f"{_PKG}.writer")
privacy = importlib.import_module(f"{_PKG}.privacy")
contacts = importlib.import_module(f"{_PKG}.contacts")
logo = importlib.import_module(f"{_PKG}.logo")

_routes = APIRouter()


class _Backend:
    """What Hermes loads: the routes, each bound to the profile of its request."""

    def build_router(self, dashboard) -> APIRouter:
        async def bind_profile():
            try:
                # In a thread, because Hermes may ask another process for the services.
                runtime.bind(await asyncio.to_thread(lambda: dashboard.services))
            except RuntimeError:  # not active in this profile: the route itself reports it
                runtime.bind(None)

        router = APIRouter(dependencies=[Depends(bind_profile)])
        router.include_router(_routes)
        return router


dashboard_backend = _Backend()


async def _run(fn, *args, **kwargs):
    return await asyncio.to_thread(fn, *args, **kwargs)


def _fail(e) -> dict:
    return {"ok": False, "error": str(e)}


def _store():
    return drafts.default_store()


def _signature() -> dict:
    return replies.load_signature(runtime.settings(), runtime.data_dir())


def _seen_signature(payload: dict) -> dict:
    """The stored signature, if it is the one the user saw in the preview. The UI sends its fingerprint
    (empty: none was shown); a missing key means an older UI and is not checked."""
    sig = _signature()
    if "signature" in payload and str(payload["signature"] or "") != sig["fingerprint"]:
        raise ValueError("The signature was changed in the meantime. Check the preview and send again.")
    return sig


# -------------------------------------------------------------------------------- mailbox

@_routes.get("/status")
async def get_status():
    try:
        return await _run(mailcore.status)
    except Exception as e:
        return _fail(e)


@_routes.get("/folders")
async def get_folders():
    try:
        return await _run(mailcore.list_folders)
    except Exception as e:
        return _fail(e)


@_routes.get("/mails")
async def get_mails(folder: str = "INBOX", limit: int = 30, offset: int = 0, unread: bool = False):
    try:
        return await _run(mailcore.list_mails, folder, limit, offset, unread)
    except Exception as e:
        return _fail(e)


@_routes.get("/mail/{uid}")
async def get_mail(uid: str, folder: str = "INBOX", mark_seen: bool = True):
    try:
        return await _run(mailcore.read_mail, uid, folder, mark_seen, True)
    except Exception as e:
        return _fail(e)


def _privacy(uid: str, folder: str) -> dict:
    return {"ok": True, **privacy.describe(mailcore.read_mail(uid, folder, mark_seen=False))}


@_routes.get("/mail/{uid}/privacy")
async def get_mail_privacy(uid: str, folder: str = "INBOX"):
    """What the plugin does with this mail and what a model gets. Asks Shopify, but no model."""
    try:
        return await _run(_privacy, uid, folder)
    except Exception as e:
        return _fail(e)


@_routes.get("/mail/{uid}/image/{index}")
async def get_mail_image(uid: str, index: int, folder: str = "INBOX"):
    """One picture of a mail, loaded when the user wants to see it."""
    try:
        return await _run(mailcore.mail_image, uid, folder, index)
    except Exception as e:
        return _fail(e)


@_routes.delete("/mail/{uid}")
async def delete_mail(uid: str, folder: str = "INBOX"):
    try:
        return await _run(mailcore.move_mail_to_trash, uid, folder)
    except Exception as e:
        return _fail(e)


@_routes.post("/send")
async def post_send(body: dict):
    """Manual compose form of the mailbox page (the user clicks Send there themselves)."""
    try:
        payload = body or {}
        signature = await _run(_seen_signature, payload)
        result = await _run(
            mailcore.send_mail,
            payload.get("to"), payload.get("subject"), payload.get("body") or "",
            payload.get("in_reply_to") or None, payload.get("references") or None, signature,
        )
        uid = str(payload.get("reply_uid") or "")
        if result.get("ok") and uid.isdigit():
            result["answered"] = await _run(
                mailcore.mark_answered, mailcore.config(), uid, payload.get("reply_folder") or "INBOX")
        return result
    except Exception as e:
        return _fail(e)


# ---------------------------------------------------------------------------------- setup

def _setup_state() -> dict:
    get = runtime.env_value
    mail = {field: get(env) for field, env in providers.ENV_KEYS.items() if field != "password"}
    mail["password_saved"] = bool(get(providers.ENV_KEYS["password"]))
    shop = {
        "domain": get(shopify_client.ENV_KEYS["domain"]),
        "client_id": get(shopify_client.ENV_KEYS["client_id"]),
        "client_secret_saved": bool(get(shopify_client.ENV_KEYS["client_secret"])),
    }
    return {"ok": True, "mail": mail, "shopify": shop, "shop_facts": _shop_facts_state(),
            "owner_addresses": _owner_addresses_state(),
            "providers": providers.preset_list()}


SHOP_FACT_LIMITS = {"payment_methods": (20, 80), "payment_methods_not_offered": (20, 80), "extra_facts": (20, 300)}


def _clean_list(value, max_items: int, max_len: int, field: str) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        value = value.split("\n")
    if not isinstance(value, list):
        raise ValueError(f"{field}: expected a list")
    out: list[str] = []
    for item in value:
        text = " ".join(str(item or "").split())
        if not text:
            continue
        if len(text) > max_len:
            raise ValueError(f"{field}: entries can be at most {max_len} characters")
        if text.lower() not in (x.lower() for x in out):
            out.append(text)
    if len(out) > max_items:
        raise ValueError(f"{field}: at most {max_items} entries")
    return out


def _shop_facts_state() -> dict:
    facts = runtime.setting("shop_facts") or {}
    facts = facts if isinstance(facts, dict) else {}
    out = {}
    for key, (items, length) in SHOP_FACT_LIMITS.items():
        try:
            out[key] = _clean_list(facts.get(key), 1000, 10_000, key)
        except ValueError:
            out[key] = []
    return out


def _save_shop_facts(payload: dict) -> dict:
    try:
        facts = {key: _clean_list(payload.get(key), items, length, key)
                 for key, (items, length) in SHOP_FACT_LIMITS.items()}
    except ValueError as e:
        return _fail(e)
    offered = {x.lower() for x in facts["payment_methods"]}
    both = [x for x in facts["payment_methods_not_offered"] if x.lower() in offered]
    if both:
        return _fail("Listed as offered and as not offered: " + ", ".join(both))
    runtime.save_setting("shop_facts", facts)
    return {"ok": True, "shop_facts": facts}


def _owner_addresses_state() -> list[str]:
    try:
        return _clean_list(runtime.setting("owner_addresses"), 1000, 10_000, "owner_addresses")
    except ValueError:
        return []


def _save_owner_addresses(payload: dict) -> dict:
    try:
        addresses = _clean_list(payload.get("owner_addresses"), 5, 254, "owner_addresses")
    except ValueError as e:
        return _fail(e)
    bad = [a for a in addresses if not re.fullmatch(r"[^@\s<>,;*]+@[^@\s<>,;*]+\.[^@\s<>,;*.]+", a)]
    if bad:
        return _fail("Not a complete e-mail address: " + ", ".join(bad))
    runtime.save_setting("owner_addresses", addresses)
    return {"ok": True, "owner_addresses": addresses}


def _suggest_payment_methods() -> dict:
    if not shopify_client.configured(runtime.env_value):
        return _fail("Shopify is not set up.")
    try:
        client = _shop_client({}, persistent=True)
        gateways = client.recent_payment_gateways(50)
    except shopify_client.ShopifyError as e:
        return _fail(e)
    return {"ok": True, "gateways": gateways, "orders_checked": 50}


@_routes.post("/setup/shop_facts/save")
async def post_shop_facts_save(body: dict):
    try:
        return await _run(_save_shop_facts, body or {})
    except Exception as e:
        return _fail(e)


@_routes.post("/setup/owner_addresses/save")
async def post_owner_addresses_save(body: dict):
    try:
        return await _run(_save_owner_addresses, body or {})
    except Exception as e:
        return _fail(e)


@_routes.post("/setup/shop_facts/suggest")
async def post_shop_facts_suggest():
    try:
        return await _run(_suggest_payment_methods)
    except Exception as e:
        return _fail(e)


@_routes.get("/setup")
async def get_setup():
    try:
        return await _run(_setup_state)
    except Exception as e:
        return _fail(e)


# ------------------------------------------------------------------ reply rules, signature

def _replies_state() -> dict:
    settings = runtime.settings()
    general = settings.get("reply_style_notes")
    return {
        "ok": True,
        "general": general.strip() if isinstance(general, str) else "",
        "topic_rules": replies.topic_rules(settings),
        "custom_rules": replies.custom_rules(settings),
        "topic_names": replies.topic_names(settings),
        "keywords": classify.own_words(settings),
        "builtin_words": classify.builtin_words(),
        "ignored_words": classify.ignored_words(settings),
        "instructions": writer.INSTRUCTIONS,
        "order_deadlines": replies.order_deadlines(settings),
        "signature": _signature_form(settings),
    }


def _signature_form(settings: dict) -> dict:
    """Stored values for the form; ``enabled`` as effective (on and with a text)."""
    form = replies.public_signature(replies.load_signature(settings, runtime.data_dir()))
    stored = settings.get("signature")
    try:
        form["logo_url"] = replies.clean_logo_url(stored.get("logo_url") if isinstance(stored, dict) else "")
    except replies.ReplySettingsError:
        form["logo_url"] = ""
    form["shop_url"] = runtime.env_value(shopify_client.ENV_KEYS["domain"])  # suggestion for the logo address
    return form


def _save_general(payload: dict) -> dict:
    text = replies.clean_general(payload.get("general"))
    runtime.save_setting("reply_style_notes", text)
    return {"ok": True, "general": text}


def _save_topic(payload: dict) -> dict:
    for key, value in replies.clean_topic(payload, runtime.settings()).items():
        runtime.save_setting(key, value)
    return _replies_state()


def _save_custom(payload: dict) -> dict:
    rules = replies.clean_custom(payload.get("custom_rules"))
    runtime.save_setting("custom_rules", rules)
    return {"ok": True, "custom_rules": rules}


def _save_signature(payload: dict) -> dict:
    replies.save_signature(payload, runtime.data_dir(), runtime.save_setting)
    return {"ok": True, "signature": _signature_form(runtime.settings())}


@_routes.get("/replies")
async def get_replies():
    try:
        return await _run(_replies_state)
    except Exception as e:
        return _fail(e)


@_routes.get("/signature")
async def get_signature():
    try:
        return {"ok": True, "signature": await _run(lambda: replies.public_signature(_signature()))}
    except Exception as e:
        return _fail(e)


@_routes.post("/replies/general/save")
async def post_general_save(body: dict):
    try:
        return await _run(_save_general, body or {})
    except Exception as e:
        return _fail(e)


@_routes.post("/replies/topic/save")
async def post_topic_save(body: dict):
    try:
        return await _run(_save_topic, body or {})
    except Exception as e:
        return _fail(e)


@_routes.post("/replies/custom/save")
async def post_custom_save(body: dict):
    try:
        return await _run(_save_custom, body or {})
    except Exception as e:
        return _fail(e)


@_routes.post("/replies/signature/fetch_logo")
async def post_fetch_logo(body: dict):
    """Only loads the image for the preview; it is stored when the user saves the signature."""
    try:
        return {"ok": True, **await _run(logo.fetch, (body or {}).get("url"))}
    except Exception as e:
        return _fail(e)


@_routes.post("/replies/signature/save")
async def post_signature_save(body: dict):
    try:
        return await _run(_save_signature, body or {})
    except Exception as e:
        return _fail(e)


def _mail_values(payload: dict) -> dict:
    """Form values; an empty password means "use the stored one"."""
    values = {field: payload.get(field) for field in providers.ENV_KEYS}
    if not values.get("password"):
        values["password"] = runtime.env_value(providers.ENV_KEYS["password"])
    if (values.get("provider") or "") != "custom":
        # A preset decides servers and ports; stale custom values must not override it.
        for field in ("imap_host", "imap_port", "smtp_host", "smtp_port", "smtp_security"):
            values[field] = None
    return values


def _test_mail(payload: dict) -> dict:
    try:
        cfg = providers.resolve(_mail_values(payload))
    except providers.MailConfigError as e:
        return _fail(e)
    return mailcore.test_connection(cfg)


def _save_mail(payload: dict) -> dict:
    values = _mail_values(payload)
    try:
        cfg = providers.resolve(values)
    except providers.MailConfigError as e:
        return _fail(e)
    missing = [f for f in providers.missing_fields(cfg) if f != "password" or not values.get("password")]
    if missing:
        return _fail("Missing: " + ", ".join(missing))
    runtime.save_env(providers.ENV_KEYS["provider"], cfg["provider"])
    runtime.save_env(providers.ENV_KEYS["address"], cfg["address"])
    if payload.get("password"):
        runtime.save_env(providers.ENV_KEYS["password"], str(payload["password"]))
    for field in ("imap_host", "imap_port", "smtp_host", "smtp_port", "smtp_security"):
        # Custom servers are stored; with a preset, old custom values are cleared.
        value = str(cfg[field]) if cfg["provider"] == "custom" else ""
        if value or runtime.env_value(providers.ENV_KEYS[field]):
            runtime.save_env(providers.ENV_KEYS[field], value)
    return {"ok": True}


@_routes.post("/setup/mail/test")
async def post_mail_test(body: dict):
    try:
        return await _run(_test_mail, body or {})
    except Exception as e:
        return _fail(e)


@_routes.post("/setup/mail/save")
async def post_mail_save(body: dict):
    try:
        return await _run(_save_mail, body or {})
    except Exception as e:
        return _fail(e)


def _shop_client(payload: dict, persistent: bool):
    get = runtime.env_value
    domain = payload.get("domain") or get(shopify_client.ENV_KEYS["domain"])
    client_id = payload.get("client_id") or get(shopify_client.ENV_KEYS["client_id"])
    secret = payload.get("client_secret") or get(shopify_client.ENV_KEYS["client_secret"])
    store = None if persistent else shopify_client.MemoryTokenStore()
    if persistent:
        try:
            store = shopify_client.StateTokenStore()
        except Exception:
            store = shopify_client.MemoryTokenStore()
    return shopify_client.ShopifyClient(
        domain, client_id, secret,
        api_version=runtime.setting("shopify_api_version") or shopify_client.DEFAULT_API_VERSION,
        token_store=store,
    )


def _test_shop(payload: dict) -> dict:
    try:
        client = _shop_client(payload, persistent=False)
        name = client.shop_name()
        info = client.token_info()
        return {"ok": True, "shop_name": name, "scope": info.get("scope", ""),
                "expires_in_minutes": info.get("expires_in_minutes")}
    except shopify_client.ShopifyError as e:
        return {"ok": False, "error": str(e), "code": e.code}


def _save_shop(payload: dict) -> dict:
    try:
        domain = shopify_client.normalize_domain(payload.get("domain"))
    except shopify_client.ShopifyError as e:
        return _fail(e)
    client_id = str(payload.get("client_id") or "").strip()
    if not client_id:
        return _fail("Client ID is required.")
    if not (payload.get("client_secret") or runtime.env_value(shopify_client.ENV_KEYS["client_secret"])):
        return _fail("Client secret is required.")
    runtime.save_env(shopify_client.ENV_KEYS["domain"], domain)
    runtime.save_env(shopify_client.ENV_KEYS["client_id"], client_id)
    if payload.get("client_secret"):
        runtime.save_env(shopify_client.ENV_KEYS["client_secret"], str(payload["client_secret"]).strip())
    return {"ok": True}


@_routes.post("/setup/shopify/test")
async def post_shop_test(body: dict):
    try:
        return await _run(_test_shop, body or {})
    except Exception as e:
        return _fail(e)


@_routes.post("/setup/shopify/save")
async def post_shop_save(body: dict):
    try:
        return await _run(_save_shop, body or {})
    except Exception as e:
        return _fail(e)


# ----------------------------------------------------------------------------- automation

SCRIPT_NAME = "brieftaube_check.py"
SCRIPT = '''"""Created by the Brieftaube plugin: looks for new customer mails and stores reply drafts.
Sends nothing. Switch it off on the Brieftaube page (Setup > Automation)."""
import runpy
import sys

sys.argv = ["hermes", "brieftaube", "check"]
runpy.run_module("hermes_cli.main", run_name="__main__", alter_sys=True)
'''


class HermesJobs:
    """The scheduled job of this profile.

    The SDK schedules only jobs that start an AI agent, and it cannot start one now. This job must cost
    nothing while there is no new mail, so creating and starting it uses the cron tool of Hermes itself.
    Everything else goes through ``services.cron``."""

    def _native(self, action: str, **kwargs) -> dict:
        from tools.cronjob_tools import cronjob

        reply = json.loads(cronjob(action, **kwargs))
        if not isinstance(reply, dict) or reply.get("error") or reply.get("success") is False:
            raise automation.AutomationError(f"Hermes job: {(reply or {}).get('error') or 'unknown error'}")
        return reply

    def get(self, job_id: str):
        return runtime.services().cron.get(job_id) if job_id else None

    def ensure(self, job_id: str, minutes: int) -> str:
        script = Path(runtime.services().profile_home) / "scripts" / SCRIPT_NAME
        script.parent.mkdir(parents=True, exist_ok=True)
        if not script.is_file() or script.read_text(encoding="utf-8") != SCRIPT:
            script.write_text(SCRIPT, encoding="utf-8")
        schedule = f"every {minutes}m"
        if self.get(job_id):
            runtime.services().cron.update(job_id, schedule=schedule)
            return job_id
        reply = self._native("create", schedule=schedule, name=automation.JOB_NAME, script=SCRIPT_NAME,
                             no_agent=True, deliver="local", _owner_plugin=runtime.PLUGIN_ID)
        return str(reply["job_id"])

    def remove(self, job_id: str) -> None:
        if self.get(job_id):
            runtime.services().cron.remove(job_id)

    def run(self, job_id: str) -> None:
        self._native("run", job_id=job_id)


@_routes.get("/automation")
async def get_automation():
    try:
        return {"ok": True, **await _run(automation.status, HermesJobs())}
    except Exception as e:
        return _fail(e)


@_routes.post("/automation/save")
async def post_automation_save(body: dict):
    try:
        return {"ok": True, **await _run(automation.save, body or {}, HermesJobs())}
    except Exception as e:
        return _fail(e)


@_routes.post("/automation/run")
async def post_automation_run(body: dict):
    """Check now, or write a draft for one mail (``uid``). The job starts within about a minute."""
    try:
        payload = body or {}
        return {"ok": True, **await _run(automation.request, HermesJobs(), payload.get("uid"), payload.get("folder") or "INBOX")}
    except Exception as e:
        return _fail(e)


# ---------------------------------------------------------------------------------- model

@_routes.get("/model")
async def get_model():
    try:
        return {"ok": True, **await _run(model.chosen)}
    except Exception as e:
        return _fail(e)


@_routes.get("/model/options")
async def get_model_options():
    try:
        return {"ok": True, **await _run(model.options)}
    except Exception as e:
        return _fail(e)


@_routes.post("/model/save")
async def post_model_save(body: dict):
    try:
        return {"ok": True, **await _run(model.save, body or {})}
    except Exception as e:
        return _fail(e)


@_routes.post("/model/test")
async def post_model_test(body: dict | None = None):
    """Let the chosen model answer an invented mail; the page asks for the result until it is there."""
    try:
        return {"ok": True, **await _run(model.start_test, str((body or {}).get("language") or "en"))}
    except Exception as e:
        return _fail(e)


@_routes.get("/model/test")
async def get_model_test():
    try:
        return {"ok": True, **await _run(model.test_state)}
    except Exception as e:
        return _fail(e)


# ------------------------------------------------------------------------------- customers

def _contacts(data: dict) -> dict:
    return {"ok": True, **data, "topic_names": replies.topic_names(runtime.settings())}


@_routes.get("/contacts")
async def get_contacts():
    try:
        return await _run(lambda: _contacts(contacts.overview()))
    except Exception as e:
        return _fail(e)


@_routes.post("/contacts/sync")
async def post_contacts_sync(body: dict | None = None):
    """Read new mails into the customer files. ``start`` is the user's yes to have such files at all."""
    try:
        first = (body or {}).get("start") is True
        return await _run(lambda: _contacts(contacts.start_sync(first)))
    except Exception as e:
        return _fail(e)


@_routes.post("/contacts/delete_all")
async def post_contacts_delete_all():
    try:
        await _run(contacts.delete_all)
        return await _run(lambda: _contacts(contacts.overview()))
    except Exception as e:
        return _fail(e)


@_routes.get("/contacts/{contact}")
async def get_contact(contact: str):
    try:
        return await _run(lambda: _contacts({"contact": contacts.details(contact)}))
    except Exception as e:
        return _fail(e)


@_routes.get("/contacts/{contact}/mails")
async def get_contact_mails(contact: str):
    try:
        return {"ok": True, **await _run(contacts.mails_of, contact)}
    except Exception as e:
        return _fail(e)


@_routes.get("/contacts/{contact}/orders")
async def get_contact_orders(contact: str):
    try:
        return {"ok": True, **await _run(contacts.orders_of, contact)}
    except Exception as e:
        return _fail(e)


@_routes.get("/contacts/{contact}/mails/{mail_id}/image/{index}")
async def get_contact_image(contact: str, mail_id: str, index: int):
    try:
        return await _run(contacts.picture, contact, mail_id, index)
    except Exception as e:
        return _fail(e)


@_routes.post("/contacts/{contact}/save")
async def post_contact_save(contact: str, body: dict):
    try:
        return await _run(lambda: _contacts({"contact": contacts.save(contact, body or {})}))
    except Exception as e:
        return _fail(e)


@_routes.post("/contacts/{contact}/delete")
async def post_contact_delete(contact: str):
    try:
        await _run(contacts.delete, contact)
        return {"ok": True}
    except Exception as e:
        return _fail(e)


# --------------------------------------------------------------------------------- drafts

def _needs_check(draft: dict) -> bool:
    return bool(replies.CHECK_MARK.search(f"{draft.get('subject')}\n{draft.get('body')}"))


def _draft_rows() -> dict:
    rows = [{**{k: d.get(k) for k in ("id", "status", "to", "subject", "created_at", "updated_at", "sent_at")},
             "category": (d.get("case_summary") or {}).get("category"), "auto": d.get("origin") == "auto",
             "test": bool(drafts.test_recipient(d)), "rewriting": drafts.is_rewriting(d),
             "error": bool(d.get("error") or drafts.rewrite_error(d)), "needs_check": _needs_check(d)} for d in _store().list()]
    return {"ok": True, "drafts": rows, "topic_names": replies.topic_names(runtime.settings())}


@_routes.get("/drafts")
async def get_drafts():
    try:
        return await _run(_draft_rows)
    except Exception as e:
        return _fail(e)


def _public(draft: dict) -> dict:
    keys = ("id", "status", "to", "subject", "body", "case_summary", "created_at", "updated_at",
            "sent_at", "error", "after_send")
    out = {k: draft.get(k) for k in keys}
    out["needs_check"] = draft.get("status") == "draft" and _needs_check(draft)
    out["checks"] = replies.open_checks(draft.get("body")) if draft.get("status") == "draft" else []
    out["source"] = draft.get("source")
    out["test"] = bool(drafts.test_recipient(draft))
    out["topic_names"] = replies.topic_names(runtime.settings())
    out["rewriting"] = drafts.is_rewriting(draft)
    out["rewrite_error"] = drafts.rewrite_error(draft)
    out["can_rewrite"] = draft.get("status") in ("draft", "discarded") and bool((draft.get("source") or {}).get("uid"))
    out["has_previous"] = draft.get("status") == "draft" and bool(draft.get("previous_body"))
    if draft.get("status") == "sent":
        out["signature"] = draft.get("signature")  # what really went out: {text, logo: bool}
    else:
        out["signature"] = replies.public_signature(_signature())
    return {"ok": True, "draft": out}


@_routes.get("/draft/{draft_id}")
async def get_draft(draft_id: str):
    try:
        return await _run(lambda: _public(_store().get(draft_id)))
    except Exception as e:
        return _fail(e)


def _original(draft_id: str) -> dict:
    """The mail a draft answers: the copy in the customer file, or else from the mailbox."""
    draft = _store().get(draft_id)
    source, copy = draft.get("source") or {}, contacts.kept(draft)
    if copy:
        return {"ok": True, **{k: v for k, v in copy.items() if k != "raw"}}
    return mailcore.read_mail(source.get("uid"), source.get("folder") or "INBOX", mark_seen=False)


def _original_image(draft_id: str, index: int) -> dict:
    draft = _store().get(draft_id)
    source, copy = draft.get("source") or {}, contacts.kept(draft)
    return mailcore.picture(copy["raw"], index) if copy else mailcore.mail_image(source.get("uid"), source.get("folder") or "INBOX", index)


@_routes.get("/draft/{draft_id}/original")
async def get_draft_original(draft_id: str):
    try:
        return await _run(_original, draft_id)
    except Exception as e:
        return _fail(e)


@_routes.get("/draft/{draft_id}/original/image/{index}")
async def get_draft_original_image(draft_id: str, index: int):
    try:
        return await _run(_original_image, draft_id, index)
    except Exception as e:
        return _fail(e)


@_routes.put("/draft/{draft_id}")
async def put_draft(draft_id: str, body: dict):
    try:
        payload = body or {}
        return await _run(lambda: _public(_store().update(
            draft_id, to=payload.get("to"), subject=payload.get("subject"), body=payload.get("body"))))
    except Exception as e:
        return _fail(e)


@_routes.post("/draft/{draft_id}/discard")
async def post_discard(draft_id: str):
    try:
        return await _run(lambda: _public(_store().discard(draft_id)))
    except Exception as e:
        return _fail(e)


@_routes.post("/drafts/delete")
async def post_drafts_delete(body: dict):
    """Delete exactly the drafts the user confirmed (``ids``), so one that arrives meanwhile is not lost."""
    try:
        ids = (body or {}).get("ids")
        if not isinstance(ids, list) or not ids or not all(drafts.valid_id(x) for x in ids):
            raise ValueError("ids: a list of draft ids is needed")
        return {"ok": True, **await _run(lambda: _store().delete(ids))}
    except Exception as e:
        return _fail(e)


def _numbers(body: dict | None) -> list[str]:
    """Withheld orders the user has just assigned to the customer; the draft decides which of them count."""
    raw = (body or {}).get("confirm_orders")
    return [str(n) for n in raw] if isinstance(raw, list) else []


@_routes.post("/draft/{draft_id}/rewrite")
async def post_rewrite(draft_id: str, body: dict | None = None):
    """Start a new version and return at once; the page asks for the draft until ``rewriting`` is false."""
    try:
        return await _run(lambda: _public(rewrite.start(
            draft_id, (body or {}).get("note"), complete=model.complete, confirm=_numbers(body),
            answers=(body or {}).get("answers") or [])))
    except Exception as e:
        return _fail(e)


def _drop_check(draft_id: str, mark: str) -> dict:
    store = _store()
    return store.update(draft_id, body=replies.drop_check(store.get(draft_id)["body"], mark))


@_routes.post("/draft/{draft_id}/drop_check")
async def post_drop_check(draft_id: str, body: dict):
    """Take out one mark the user has dealt with. Sends nothing."""
    try:
        return await _run(lambda: _public(_drop_check(draft_id, (body or {}).get("mark"))))
    except Exception as e:
        return _fail(e)


@_routes.post("/draft/{draft_id}/previous")
async def post_previous(draft_id: str):
    try:
        return await _run(lambda: _public(_store().swap_previous(draft_id)))
    except Exception as e:
        return _fail(e)


@_routes.post("/mail/{uid}/suggest")
async def post_suggest(uid: str, folder: str = "INBOX", body: dict | None = None):
    """Write the first draft for one mail, or return the open one it already has. ``answered``: a reply was sent,
    so the page asks first; ``again`` in the body is the user's yes."""
    again = (body or {}).get("again") is True
    try:
        return await _run(lambda: _public(rewrite.suggest(uid, folder, complete=model.complete, again=again)))
    except drafts.DraftExists as e:
        if e.draft["status"] == "sent":
            return {"ok": True, "answered": True, "sent_id": "" if e.draft.get("deleted") else e.draft["id"]}
        return {**_public(e.draft), "existed": True}
    except Exception as e:
        return _fail(e)


def send_draft(draft_id: str, store=None, mail=None, seen: dict | None = None) -> dict:
    """Send a stored draft exactly once, then file it in Sent and flag the original as answered."""
    store = store or _store()
    mail = mail or mailcore
    signature = _seen_signature(seen or {})  # before begin_send: a refusal leaves the draft untouched
    if _needs_check(store.get(draft_id)):
        raise ValueError("The draft still contains a mark for missing information. Complete it first.")
    draft = store.begin_send(draft_id)  # raises unless status == "draft"
    try:
        cfg = mail.config()
        msg = mail.build_message(cfg, draft["to"], draft["subject"], draft["body"],
                                 draft.get("in_reply_to"), draft.get("references"), signature)
    except Exception as e:
        store.fail_send(draft_id, str(e))
        raise
    try:
        mail.send_message(cfg, msg)
    except Exception as e:
        # The server did not take the mail: back to "draft" so the user can retry.
        store.fail_send(draft_id, str(e))
        raise
    after = {"sent_copy": mail.save_to_sent(cfg, msg)}
    source = draft.get("source") or {}
    if str(source.get("uid") or "").isdigit():
        after["answered"] = mail.mark_answered(cfg, source["uid"], source.get("folder") or "INBOX")
    used = {"text": signature["text"], "logo": bool(signature["logo"])} if signature["enabled"] else None
    return store.finish_send(draft_id, after, used)


@_routes.post("/draft/{draft_id}/send")
async def post_draft_send(draft_id: str, body: dict | None = None):
    try:
        return await _run(lambda: _public(send_draft(draft_id, seen=body or {})))
    except Exception as e:
        return _fail(e)
