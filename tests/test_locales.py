import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _keys(d, prefix=""):
    out = set()
    for k, v in d.items():
        out |= _keys(v, f"{prefix}{k}.") if isinstance(v, dict) else {prefix + k}
    return out


def _flat(d, prefix=""):
    out = {}
    for k, v in d.items():
        if isinstance(v, dict):
            out.update(_flat(v, f"{prefix}{k}."))
        else:
            out[prefix + k] = v
    return out


def test_locales_have_same_keys_and_placeholders():
    en = json.loads((ROOT / "locales" / "en.json").read_text(encoding="utf-8"))
    de = json.loads((ROOT / "locales" / "de.json").read_text(encoding="utf-8"))
    assert _keys(en) == _keys(de)
    fe, fd = _flat(en), _flat(de)
    for key in fe:
        assert set(re.findall(r"\{(\w+)\}", fe[key])) == set(re.findall(r"\{(\w+)\}", fd[key])), key


def test_german_texts_have_no_dashes_or_banned_words():
    de = _flat(json.loads((ROOT / "locales" / "de.json").read_text(encoding="utf-8")))
    for key, text in de.items():
        assert "–" not in text and "—" not in text, key
        assert not re.search(r"\b(print on demand|pod)\b", text, re.I), key


def test_plugin_js_embeds_current_locales():
    res = subprocess.run([sys.executable, str(ROOT / "scripts" / "sync_locales.py"), "--check"],
                         capture_output=True, text=True)
    assert res.returncode == 0, res.stdout + res.stderr


def test_every_used_key_exists():
    js = (ROOT / "desktop" / "plugin.js").read_text(encoding="utf-8")
    en = _keys(json.loads((ROOT / "locales" / "en.json").read_text(encoding="utf-8")))
    used = set(re.findall(r"""\bt\(\s*["']([a-z_]+(?:\.[a-z0-9_]+)+)["']""", js))
    assert used, "no t('...') calls found"
    missing = sorted(k for k in used if k not in en)
    assert not missing, missing


def test_dynamic_rule_and_tab_keys_exist():
    from brieftaube import classify, contacts, replies

    en = _keys(json.loads((ROOT / "locales" / "en.json").read_text(encoding="utf-8")))
    js = (ROOT / "desktop" / "plugin.js").read_text(encoding="utf-8")
    for key in replies.TOPIC_RULES:
        label = f"replies.rule_{key}" if key in replies.ORDER_RULES else f"categories.{key}"
        assert label in en and f"'{key}'" in js, key
    assert {f"tabs.{x}" for x in ("mailbox", "drafts", "customers", "writing", "topics", "signature", "setup")} <= en
    assert {f"categories.{c}" for c in classify.CATEGORIES} <= en
    stages = {"unpaid", "unshipped", "partly_shipped", "shipped", "delivered", "cancelled", "refunded"}
    source = (ROOT / "replies.py").read_text(encoding="utf-8")
    assert set(re.findall(r'"?stage"?(?:: |, days, limit = |, limit = )"(\w+)"', source)) <= stages
    assert {f"customers.stage_{s}" for s in stages} | {f"customers.status_{s}" for s in contacts.STATUSES} <= en
    assert {f"customers.filter_{f}" for f in ("open", "complaint", "many", "all")} <= en
    assert {"photos.heic", "photos.type", "photos.size"} <= en
