"""Reply rules, order stages, signature text and logo."""

import base64
import re
import struct
import zlib
from datetime import datetime, timezone

import pytest

from brieftaube import cases, classify, mailcore, replies

NOW = datetime(2026, 12, 25, 12, tzinfo=timezone.utc)
CFG = {"address": "shop@example.com"}


def png(width=20, height=10):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    raw = b"".join(b"\x00" + b"\x10\x20\x30" * width for _ in range(height))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def jpeg(width=30, height=20):
    app0 = b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    sof = b"\xff\xc0" + struct.pack(">HBHHB", 11, 8, height, width, 1) + b"\x01\x11\x00"
    return b"\xff\xd8" + app0 + sof + b"\xff\xd9"


def data_url(data, kind="png"):
    return f"data:image/{kind};base64," + base64.b64encode(data).decode()


def order(**extra):
    base = {"name": "#1", "created_at": "2026-12-20T10:00:00Z", "cancelled_at": None, "financial_status": "PAID",
            "fulfillment_status": "UNFULFILLED", "fulfillments": []}
    return {**base, **extra}


def shipped(when, delivered=None):
    return {"fulfillment_status": "FULFILLED",
            "fulfillments": [{"status": "SUCCESS", "created_at": when, "delivered_at": delivered}]}


# ------------------------------------------------------------------ stages

@pytest.mark.parametrize("data,stage,days", [
    (order(), "unshipped", 5),
    (order(financial_status="PENDING"), "unpaid", 5),
    (order(cancelled_at="2026-12-21T10:00:00Z"), "cancelled", None),
    (order(financial_status="REFUNDED"), "refunded", None),
    (order(fulfillment_status="PARTIALLY_FULFILLED"), "partly_shipped", 5),
    (order(**shipped("2026-12-22T10:00:00Z")), "shipped", 3),
    (order(financial_status="PENDING", **shipped("2026-12-22T10:00:00Z")), "shipped", 3),
    (order(**shipped("2026-12-22T10:00:00Z", "2026-12-24T10:00:00Z")), "delivered", 1),
    (order(created_at="kaputt"), "unshipped", None),
])
def test_order_stage(data, stage, days):
    res = replies.order_stage(data, {}, NOW)
    assert (res["stage"], res["days_in_stage"], res["late"]) == (stage, days, False)


def test_late_only_with_configured_days():
    old = order(created_at="2026-12-01T10:00:00Z")
    assert not replies.order_stage(old, {"ship_days": None}, NOW)["late"]
    assert replies.order_stage(old, {"ship_days": 23}, NOW)["late"]
    assert not replies.order_stage(old, {"ship_days": 24}, NOW)["late"]
    assert not replies.order_stage({**old, "financial_status": "PENDING"}, {"ship_days": 2}, NOW)["late"]
    sent = order(**shipped("2026-12-10T10:00:00Z"))
    assert replies.order_stage(sent, {"ship_days": 1, "transit_days": 10}, NOW)["late"]
    assert not replies.order_stage(sent, {"ship_days": 1, "transit_days": None}, NOW)["late"]
    arrived = order(**shipped("2026-12-01T10:00:00Z", "2026-12-04T10:00:00Z"))
    assert not replies.order_stage(arrived, {"transit_days": 1}, NOW)["late"]


# ------------------------------------------------------------------- rules

ALL = {"reply_style_notes": " Kurz. ", "topic_rules": {k: f"R-{k}" for k in replies.TOPIC_RULES}}


def _rules(primary, secondary=(), orders=(), method="order_number", settings=ALL):
    return replies.rules_for_case(settings, {"primary": primary, "secondary": list(secondary)}, list(orders), method)


def test_only_rules_of_the_topic():
    assert _rules("payment") == {"general": "Kurz.", "topics": {"payment": "R-payment"}, "custom": {}}
    assert list(_rules("size_fit", ["payment"])["topics"]) == ["size_fit", "payment"]
    assert _rules("not_customer")["topics"] == {}
    assert _rules("payment", settings={}) == {"general": "", "topics": {}, "custom": {}}


def test_order_status_rules_follow_the_stage():
    assert list(_rules("order_status", orders=[{"stage": "unpaid"}])["topics"]) == ["order_status_unpaid"]
    assert list(_rules("order_status", orders=[{"stage": "shipped"}])["topics"]) == ["order_status_shipped"]
    assert list(_rules("order_status", orders=[{"stage": "shipped", "late": True}])["topics"]) == ["order_status_late"]
    assert _rules("order_status", orders=[{"stage": "delivered"}])["topics"] == {}
    assert _rules("order_status")["topics"] == {}
    no_late = {"topic_rules": {"order_status_shipped": "S"}}
    assert _rules("order_status", orders=[{"stage": "shipped", "late": True}], settings=no_late)["topics"] == {
        "order_status_shipped": "S"}


def test_email_lookup_uses_newest_order_only():
    orders = [{"stage": "unshipped"}, {"stage": "shipped", "late": True}]
    assert list(_rules("order_status", orders=orders, method="email")["topics"]) == ["order_status_unshipped"]


def test_broken_settings_do_not_raise():
    bad = {"reply_style_notes": 5, "topic_rules": ["x"], "order_deadlines": {"ship_days": "bald"}, "signature": "x"}
    assert _rules("payment", settings=bad) == {"general": "", "topics": {}, "custom": {}}
    assert replies.order_deadlines(bad) == {"ship_days": None, "transit_days": None}


def test_clean_topics():
    rules, days = replies.clean_topics({"topic_rules": {"payment": " a\r\nb\x00 ", "fremd": "x"},
                                        "order_deadlines": {"ship_days": "7", "transit_days": ""}})
    assert rules["payment"] == "a\nb" and "fremd" not in rules and set(rules) == set(replies.TOPIC_RULES)
    assert days == {"ship_days": 7, "transit_days": None}
    for value in ("0", "-1", "1.5", "366", "x", True):
        with pytest.raises(replies.ReplySettingsError):
            replies.clean_topics({"order_deadlines": {"ship_days": value}})
    with pytest.raises(replies.ReplySettingsError):
        replies.clean_topics({"topic_rules": {"payment": "x" * (replies.RULE_MAX + 1)}})


# ---------------------------------------------------------------- classify

@pytest.mark.parametrize("subject,text", [
    ("Shirt kaputt", "Der Hoodie kam beschädigt an."),
    ("Bestellung", "Ihr habt mir das falsche Motiv geschickt."),
    ("Falsch", "Ich habe die falsche Größe bekommen."),
    ("Order", "I received the wrong shirt."),
    ("Defekt", "Das Shirt ist defekt, ich möchte einen Umtausch."),
])
def test_damaged_or_wrong(subject, text):
    assert classify.classify(subject, text)["primary"] == "damaged_wrong"


def test_wrong_size_ordered_is_not_damage():
    res = classify.classify("Umtausch", "Ich habe die falsche Größe bestellt und möchte umtauschen.")
    assert res["primary"] == "return_exchange"


def test_every_customer_category_has_a_rule_field():
    for cat in classify.CATEGORIES:
        if cat not in ("order_status", "not_customer"):
            assert cat in replies.TOPIC_RULES


# --------------------------------------------------------------- signature

def _save(tmp_path, settings, **payload):
    replies.save_signature(payload, tmp_path, settings.__setitem__)
    return replies.load_signature(settings, tmp_path)


def test_signature_roundtrip_keep_and_remove_logo(tmp_path):
    settings = {}
    sig = _save(tmp_path, settings, enabled=True, text="Viele Grüße\nShop", logo=data_url(png()), logo_width="120")
    assert sig["enabled"] and sig["logo"] == png() and sig["logo_type"] == "png" and sig["logo_width"] == 120
    kept = _save(tmp_path, settings, enabled=True, text="Neu", logo_width=120)
    assert kept["logo"] == png() and kept["fingerprint"] != sig["fingerprint"]
    replaced = _save(tmp_path, settings, enabled=True, text="Neu", logo=data_url(jpeg(), "jpeg"))
    assert replaced["logo_type"] == "jpeg"
    gone = _save(tmp_path, settings, enabled=True, text="Neu", logo=None)
    assert gone["logo"] is None and gone["enabled"]
    off = _save(tmp_path, settings, enabled=False, text="Neu")
    assert not off["enabled"] and off["fingerprint"] == "" and off["text"] == "Neu"


@pytest.mark.parametrize("payload", [
    {"enabled": True, "text": "  "},
    {"enabled": True, "text": "x", "logo_width": 5},
    {"enabled": True, "text": "x", "logo_width": "abc"},
    {"enabled": True, "text": "x" * (replies.SIGNATURE_MAX + 1)},
    {"enabled": True, "text": "x", "logo": "kein base64!"},
    {"enabled": True, "text": "x", "logo": data_url(b"<svg xmlns='http://www.w3.org/2000/svg'/>", "svg+xml")},
    {"enabled": True, "text": "x", "logo": data_url(b"GIF89a" + b"0" * 60, "png")},
    {"enabled": True, "text": "x", "logo": data_url(png()[:-12])},
    {"enabled": True, "text": "x", "logo": data_url(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDRIEND")},
    {"enabled": True, "text": "x", "logo": data_url(b"\xff\xd8\xff\xe0\x00\x00\xff\xd9")},
    {"enabled": True, "text": "x", "logo": data_url(png() + b"0" * replies.LOGO_MAX_BYTES)},
])
def test_bad_signature_changes_nothing(tmp_path, payload):
    settings = {}
    _save(tmp_path, settings, enabled=True, text="Alt", logo=data_url(png()))
    before = dict(settings)
    with pytest.raises(replies.ReplySettingsError):
        replies.save_signature(payload, tmp_path, settings.__setitem__)
    assert settings == before and replies.load_signature(settings, tmp_path)["logo"] == png()


def test_oversized_dimensions_refused():
    big = bytearray(png())
    big[16:20] = struct.pack(">I", 5000)
    with pytest.raises(replies.ReplySettingsError):
        replies.decode_logo(data_url(bytes(big)))


def test_text_to_html_escapes_and_links_only_http():
    out = replies.text_to_html('<script>x</script> "a" & b\nhttps://t.example/?a=1&b=2. javascript:alert(1)')
    assert "<script>" not in out and "&lt;script&gt;" in out and "<br>" in out
    assert '<a href="https://t.example/?a=1&amp;b=2">https://t.example/?a=1&amp;b=2</a>.' in out
    assert 'href="javascript' not in out


def test_signature_links_only_web_and_mail_addresses():
    text = ("Beste Grüße\nDr.med Kim z.B. Muster\nMusterstraße 12\n12345 Berlin\nTel. 030 123456\n"
            "E-Mail: info@shop.example.de\nShop: shop-x.de, www.shop.club\nImpressum: Shop.de/Impressum.\n"
            "https://t.example/?a=1&b=2 <b>")
    out = replies.signature_html(text)
    links = re.findall(r'<a href="([^"]*)">([^<]*)</a>', out)
    assert links == [("mailto:info@shop.example.de", "info@shop.example.de"), ("https://shop-x.de", "shop-x.de"),
                     ("https://www.shop.club", "www.shop.club"), ("https://Shop.de/Impressum", "Shop.de/Impressum"),
                     ("https://t.example/?a=1&amp;b=2", "https://t.example/?a=1&amp;b=2")]
    # the whole address is in one plain part, so a link the mail program adds there inherits the look of the text
    plain = re.findall(r'<span class="bt-plain">(.*?)</span>', out, re.S)
    assert any("Musterstraße 12<br>\n12345 Berlin" in p and "030 123456" in p for p in plain)
    assert "&lt;b&gt;" in out and not any("<a" in p for p in plain)
    assert not re.search("[\u200b-\u200d\u2060\ufeff]", out)  # spam filters count invisible characters
    assert ".bt-plain a" in replies.html_body("Hallo", {"text": text, "logo_width": 160}, None)


def test_mail_without_signature_stays_plain():
    for sig in (None, {"enabled": False, "text": "x", "logo": None}):
        msg = mailcore.build_message(CFG, "a@example.org", "S", "Hallo", signature=sig)
        assert msg.get_content_type() == "text/plain" and msg.get_content() == "Hallo\n"


def test_mail_with_signature_and_logo(tmp_path):
    from email import policy
    from email.parser import BytesParser

    sig = _save(tmp_path, {}, enabled=True, text="Viele Grüße\nShop", logo=data_url(png()), logo_width=120)
    msg = mailcore.build_message(CFG, "a@example.org", "S", "Hallo <b>\nZeile 2", "<m@x>", "<m@x>", sig)
    again = BytesParser(policy=policy.default).parsebytes(msg.as_bytes(policy=policy.SMTP))
    assert again.get_content_type() == "multipart/alternative" and again["In-Reply-To"] == "<m@x>"
    plain, related = list(again.iter_parts())
    assert plain.get_content().replace("\r\n", "\n") == "Hallo <b>\nZeile 2\n\nViele Grüße\nShop\n"
    assert related.get_content_type() == "multipart/related"
    page, image = list(related.iter_parts())
    body = page.get_content()
    assert "Hallo &lt;b&gt;" in body and "Viele Grüße<br>" in body and 'width="120"' in body
    assert f'src="cid:{image["Content-ID"][1:-1]}"' in body and "http" not in body
    assert image.get_content() == png() and image.get_content_disposition() == "inline"


def test_mail_with_text_signature_only(tmp_path):
    sig = _save(tmp_path, {}, enabled=True, text="Gruß")
    msg = mailcore.build_message(CFG, "a@example.org", "S", "Hallo", signature=sig)
    assert [p.get_content_type() for p in msg.iter_parts()] == ["text/plain", "text/html"]
    assert "<img" not in msg.get_payload()[1].get_content()


def test_case_tells_the_agent_about_the_signature():
    m = {"uid": "1", "subject": "Zahlung", "text": "Welche Zahlungsart?", "from_addr": "a@example.org"}
    assert cases.build_case(m, {}, None)["signature"] == {"appended_automatically": False}
    assert cases.build_case(m, {}, None, signature=True)["signature"] == {"appended_automatically": True}
