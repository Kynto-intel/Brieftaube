"""Own rules with keywords, and the logo loaded from an address."""

import base64

import pytest

from brieftaube import cases, logo, replies
from test_cases_tools import mail

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")


def rule(**extra):
    return {"id": "abcdef012345", "name": "Geschenk", "keywords": ["geschenk"], "text": "R", "enabled": True, **extra}


def matched(subject, text, *rules):
    return cases.build_case(mail(subject, text), {"custom_rules": list(rules)}, None)["reply_rules"]["custom"]


def test_keyword_finds_word_starts_only():
    assert matched("Frage", "Gibt es eine Geschenkbox?", rule()) == {"Geschenk": "R"}
    assert matched("GESCHENK", "Hallo", rule()) == {"Geschenk": "R"}
    assert matched("Frage", "Das Werbegeschenk", rule()) == {}
    assert matched("Frage", "Ein Mal am\nTag", rule(keywords=["mal am tag"])) == {"Geschenk": "R"}


def test_disabled_and_newsletter_get_no_rule():
    assert matched("Geschenk", "x", rule(enabled=False)) == {}
    case = cases.build_case(mail("Geschenk", "x", headers={"list_id": "<x>"}), {"custom_rules": [rule()]}, None)
    assert case["reply_rules"]["custom"] == {}


def test_quoted_history_does_not_trigger():
    assert matched("Frage", "Danke!\n\nAm 1.12. schrieb Shop:\n> Geschenk", rule()) == {}


def test_card_names_the_rule():
    case = cases.build_case(mail("Geschenk", "x"), {"custom_rules": [rule()]}, None)
    assert cases.case_summary(case)["custom_rules"] == ["Geschenk"]


@pytest.mark.parametrize("bad", [
    [rule(name=" ")], [rule(keywords=[])], [rule(keywords="a, b")], [rule(text="")], [rule(), rule()],
    [rule(text="x" * 2001)], "x", [rule(name=f"n{i}") for i in range(31)], ["x"],
])
def test_bad_rules_are_refused(bad):
    with pytest.raises(replies.ReplySettingsError):
        replies.clean_custom(bad)


def test_regex_signs_in_keywords_are_plain_text():
    assert matched("Frage", "Was kostet das?", rule(keywords=[".*"  "x"])) == {}


def test_broken_entries_in_config_are_ignored():
    assert replies.custom_rules({"custom_rules": [5, rule(), {"name": "x"}]}) == [rule()]


# ---------------------------------------------------------------------------------- logo

def getter(pages):
    def get(url):
        if url not in pages:
            raise replies.ReplySettingsError("logo_url: 404")
        data = pages[url]
        return (data, "text/html" if isinstance(data, bytes) and data.startswith(b"<") else "image/png", url)
    return get


def test_image_address():
    got = logo.fetch("https://example.com/l.png", getter({"https://example.com/l.png": PNG}))
    assert got["logo"].startswith("data:image/png;base64,") and got["logo_url"] == "https://example.com/l.png"


def test_shop_page_and_shopify_width():
    html = b'<html><img src="/x.png"><img class="header__heading-logo" src="//shop.example/cdn/shop/files/Logo.png?v=1&width=50"></html>'
    got = logo.fetch("shop.example", getter({
        "https://shop.example": html, "https://shop.example/cdn/shop/files/Logo.png?v=1&width=600": PNG}))
    # the page, not the image: "reload" must find a new logo of the shop
    assert got["logo_url"] == "https://shop.example" and got["logo"].startswith("data:image/png")


def test_logo_from_page_data():
    html = b'<script type="application/ld+json">{"@type":"Organization","logo":"https://e.example/l.png"}</script>'
    assert logo.fetch("https://e.example", getter({"https://e.example": html, "https://e.example/l.png": PNG}))["logo"]


@pytest.mark.parametrize("address", ["", "http://example.com/x.png", "ftp://x", "https://a b", "javascript:alert(1)"])
def test_bad_addresses(address):
    with pytest.raises(replies.ReplySettingsError):
        logo.fetch(address, getter({}))


def test_not_an_image_and_too_large():
    for data in (b"RIFFxxxxWEBP", PNG[:-20], b"\x00" * 600_000):
        with pytest.raises(replies.ReplySettingsError):
            logo.fetch("https://example.com/l.png", getter({"https://example.com/l.png": data}))


@pytest.mark.parametrize("ip", ["127.0.0.1", "10.0.0.5", "192.168.1.1", "169.254.169.254", "::1"])
def test_private_hosts_are_refused(monkeypatch, ip):
    monkeypatch.setattr(logo.socket, "getaddrinfo", lambda *a: [(0, 0, 0, "", (ip, 443))])
    with pytest.raises(replies.ReplySettingsError):
        logo._get("https://intern.example/l.png")
