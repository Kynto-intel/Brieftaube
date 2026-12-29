"""From one mail to a stored case: shared by the agent tool and the automatic run."""

from __future__ import annotations

from . import cases, contacts, drafts, replies, runtime, shopify_client


def shopify():
    """Shopify client from the profile .env, or None when not set up."""
    return shopify_client.from_env(runtime.env_value, api_version=runtime.setting("shopify_api_version"))


def require_order_data(ready: dict) -> None:
    """Without order data the reply would be wrong, so better none yet."""
    problem = ready["setup_error"] or (ready["case"].get("lookup") or {}).get("error")
    if problem:
        raise shopify_client.ShopifyError("Shopify: " + str(problem))


def build(mail: dict, shopify_factory=shopify, store=None, history: bool = False) -> tuple[dict, str]:
    """(case, setup_error) for one mail. Stores nothing. ``history``: with the earlier mails of the same case, for the
    model that writes the reply. The tools of the chat do not ask for it."""
    settings = runtime.settings()
    client, setup_error = None, ""
    try:
        client = shopify_factory()
    except shopify_client.ShopifyError as e:
        setup_error = str(e)
    signature = replies.load_signature(settings, runtime.data_dir())
    case = cases.build_case(mail, settings, client, signature=signature["enabled"],
                            confirmed=(store or drafts.default_store()).confirmed_orders(mail))
    if setup_error:
        case["notes"].append("Shopify setup error: " + setup_error)
    if history and case["classification"]["primary"] != "not_customer":
        try:
            earlier = contacts.history(mail)
        except Exception as e:  # a reply without the history is better than none
            earlier = []
            case["notes"].append("Earlier mails could not be loaded: " + str(e)[:200])
        if earlier:
            case["history"] = earlier
    return case, setup_error


def prepare(mail: dict, folder: str, store, shopify_factory=shopify, history: bool = False) -> dict:
    """{case_id, case, existing, setup_error}. ``existing``: status of a draft this mail already has."""
    case, setup_error = build(mail, shopify_factory, store, history)
    existing = store.source_status().get((str(mail.get("uid")), str(mail.get("folder") or folder)))
    store.cleanup()
    case_id = store.save_case({"reply": cases.reply_context(mail), "summary": cases.case_summary(case)})
    return {"case_id": case_id, "case": case, "existing": existing, "setup_error": setup_error}
