import pytest

from brieftaube import classify as words
from brieftaube.classify import classify


@pytest.mark.parametrize("subject, text, expected", [
    ("Wo bleibt mein Paket?", "Hallo, meine Bestellung ist noch nicht angekommen.", "order_status"),
    ("Order", "Where is my order? It has not arrived yet and I have no tracking number.", "order_status"),
    ("Zahlung", "Kann ich auch per Überweisung bezahlen?", "payment"),
    ("Payment", "Can I pay by bank transfer? Which payment method do you accept?", "payment"),
    ("Umtausch", "Das Shirt ist zu klein, ich möchte es umtauschen.", "return_exchange"),
    ("Return", "I want to send it back and get a refund.", "return_exchange"),
    ("Frage zur Größe", "Welche Größe soll ich nehmen? Fällt das Shirt klein aus?", "size_fit"),
    ("Sizing", "Which size should I take, does it run small?", "size_fit"),
    ("Storno", "Bitte stornieren Sie meine Bestellung.", "cancel_change"),
    ("Cancel", "Please cancel my order, wrong address.", "cancel_change"),
    ("Material", "Aus welchem Material ist der Hoodie, Baumwolle?", "product_question"),
    ("Question", "Is the hoodie made of cotton? Do you have it in black?", "product_question"),
    ("Hallo", "Schönen Gruß und frohe Feiertage!", "other"),
])
def test_categories(subject, text, expected):
    assert classify(subject, text)["primary"] == expected


def test_klarna_question_is_payment_with_sub_intent():
    res = classify("Frage", "Kann ich mit Klarna zahlen?")
    assert res["primary"] == "payment" and "payment.klarna" in res["sub_intents"]


def test_klarna_even_without_other_payment_words():
    res = classify("Hoodie", "Geht Klarna?")
    assert res["primary"] == "payment" and res["sub_intents"] == ["payment.klarna"]


@pytest.mark.parametrize("headers, sender", [
    ({"list_unsubscribe": "<mailto:x@example.org>"}, "shop@example.org"),
    ({"list_id": "news.example.org"}, "shop@example.org"),
    ({"auto_submitted": "auto-generated"}, "shop@example.org"),
    ({"precedence": "bulk"}, "shop@example.org"),
    ({}, "noreply@example.org"),
    ({}, "Newsletter <newsletter@example.org>"),
    ({}, "mailer-daemon@example.org"),
])
def test_newsletter_and_system_mails(headers, sender):
    res = classify("Ihre Bestellung", "Wo ist meine Bestellung?", headers, sender)
    assert res["primary"] == "not_customer" and res["not_customer_reasons"]


def test_auto_submitted_no_is_customer():
    assert classify("Lieferung", "Mein Paket ist nicht angekommen", {"auto_submitted": "no"},
                    "kunde@example.org")["primary"] == "order_status"


def test_configured_not_customer_sender():
    settings = {"classifier": {"not_customer_senders": ["@partner.example"]}}
    assert classify("x", "Wo ist meine Bestellung?", {}, "a@partner.example", settings)["primary"] == "not_customer"


def test_extra_keywords_are_plain_words():
    settings = {"classifier": {"keywords": {"order_status": {"sendungsstatus?": 5}}}}
    assert classify("", "sendungsstatus? bitte", settings=settings)["primary"] == "order_status"
    # "?" is taken literally, not as a regex: "sendungsstatu" alone does not match
    assert classify("", "sendungsstatu bitte", settings=settings)["primary"] == "other"


def test_two_concerns_give_primary_and_secondary():
    res = classify("Umtausch", "Wo ist mein Paket? Es ist noch nicht angekommen. Außerdem möchte ich umtauschen.")
    assert {res["primary"], *res["secondary"]} >= {"order_status", "return_exchange"}
    assert 0.35 <= res["confidence"] <= 0.95


def test_subject_weighs_more():
    a = classify("Umtausch", "Paket")
    b = classify("Paket", "Umtausch")
    assert a["primary"] == "return_exchange" and b["primary"] in ("return_exchange", "other")
    assert a["confidence"] >= b["confidence"]


def test_own_words_with_and_without_weight():
    settings = {"classifier": {"keywords": {"order_status": ["Wo steckt", {"päckchen": 3}], "payment": "kaputt", "nix": ["x"]}}}
    assert classify("Frage", "Wo steckt das?", settings=settings)["primary"] == "order_status"
    assert classify("Frage", "Mein Päckchen?", settings=settings)["matched_words"] == [["order_status", "Päckchen"]]


def test_words_from_the_form():
    stored = {"classifier": {"keywords": {"payment": {"skonto": 2, "weg": 3}}, "other_key": 1}}
    new = words.clean_words({"payment": "Skonto, Straßengeld ,skonto\nzweites wort", "not_customer_senders": "@Lieferant.de"}, stored)
    assert new["keywords"]["payment"] == [{"skonto": 2.0}, "straßengeld", "zweites wort"]
    assert new["not_customer_senders"] == ["@lieferant.de"] and new["other_key"] == 1
    assert words.own_words({"classifier": new})["payment"] == ["skonto", "straßengeld", "zweites wort"]
    # Hermes merges objects into the stored ones: every value must be a list, or deleted words come back.
    assert all(isinstance(v, list) for v in new["keywords"].values()) and set(new["keywords"]) == set(words.KEYWORDS)


@pytest.mark.parametrize("bad", [{"payment": "ab"}, {"payment": "x" * 61}, {"payment": [f"wort{i}" for i in range(51)]},
                                 {"not_customer_senders": "kunde"}, []])
def test_bad_words_are_refused(bad):
    with pytest.raises(words.WordError):
        words.clean_words(bad, {})


def test_broken_settings_do_not_break_the_page():
    for broken in ({}, {"classifier": None}, {"classifier": {"keywords": ["x"], "not_customer_senders": "x"}}):
        assert not any(words.own_words(broken).values())
        assert not any(words.ignored_words(broken).values())


def test_all_builtin_words_are_shown_readable():
    shown = words.builtin_words()
    for cat, patterns in words.KEYWORDS.items():
        assert [w["id"] for w in shown[cat]] == list(patterns)
    assert [w["id"] for w in shown[words.SENDERS]] == list(words.SYSTEM_SENDERS)
    texts = [w["text"] for group in shown.values() for w in group]
    assert not [text for text in texts if not text.strip() or any(c in text for c in "\\|?[]*+^$")]
    for pattern, text in (("liefer(zeit|status)", "lieferzeit/lieferstatus"), ("size( chart)?", "size (chart)"),
                          (r"\bfit(s)?\b", "fit(s)"), ("(got|sent) (me )?wrong", "got/sent (me) wrong"), ("colou?r", "colo(u)r")):
        assert words.readable(pattern) == text


def test_builtin_words_can_be_switched_off():
    def off(**ignored):
        return {"classifier": {"ignored_words": ignored}}
    assert classify("Frage", "Farbe?")["primary"] == "product_question"
    assert classify("Frage", "Farbe?", settings=off(product_question=["farbe"]))["primary"] == "other"
    assert classify("Frage", "Farbe?", settings=off(payment=["farbe"]))["primary"] == "product_question"
    assert classify("Hoodie", "Geht Klarna?", settings=off(payment=["klarna"]))["primary"] == "other"
    news = {"from_addr": "news@example.org"}
    assert classify("x", "y", **news)["primary"] == "not_customer"
    assert classify("x", "y", **news, settings=off(not_customer_senders=["news"]))["primary"] == "other"
    assert classify("x", "y", from_addr="newsletter@example.org", settings=off(not_customer_senders=["news"]))["primary"] == "not_customer"


def test_switched_off_words_survive_saving_another_topic():
    stored = {"classifier": words.clean_words({}, {}, {"payment": ["raten", "fremd"]})}
    new = words.clean_words({"size_fit": "oversize"}, stored, {"size_fit": ["xl"]})
    assert new["ignored_words"]["payment"] == ["raten"] and new["keywords"]["size_fit"] == ["oversize"]
    assert set(new["ignored_words"]) == {*words.KEYWORDS, words.SENDERS}  # complete, because Hermes merges


@pytest.mark.parametrize("text", [
    "Mein Shirt hat ein Loch an der Naht. Muss ich es zurückschicken?", "Der Druck blättert ab, ich will es zurückschicken.",
    "Das Shirt kam defekt an. Umtausch oder Rücksendung, Erstattung wäre auch ok.", "Die Naht ist offen, kann ich umtauschen?",
    "My shirt has a hole. Do I have to send it back?",
])
def test_damage_wins_over_sending_back(text):
    assert classify("", text)["primary"] == "damaged_wrong"


@pytest.mark.parametrize("text", ["Das Shirt ist zu klein, ich möchte es zurückschicken.", "Wie läuft die Rückgabe ab?"])
def test_plain_return_stays_a_return(text):
    assert classify("", text)["primary"] == "return_exchange"
