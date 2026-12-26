import pytest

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
