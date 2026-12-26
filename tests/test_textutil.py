from brieftaube.textutil import guess_language, strip_quotes


def test_german_reply_header():
    text = (
        "Hallo, wo bleibt meine Bestellung?\n\nViele Grüße\nMax\n\n"
        "Am 12.03.2026 um 10:15 schrieb Beispiel Shop <shop@example.com>:\n"
        "> Danke für deine Bestellung #1001\n"
    )
    assert strip_quotes(text) == "Hallo, wo bleibt meine Bestellung?\n\nViele Grüße\nMax"


def test_german_reply_header_wrapped_over_two_lines():
    text = "Neue Frage.\n\nAm Di., 12. März 2026 um 10:15 Uhr schrieb Beispiel Shop\n<shop@example.com>:\nalter Text\n"
    assert strip_quotes(text) == "Neue Frage."


def test_english_reply_header():
    text = "Where is my order?\n\nOn Tue, 12 Mar 2026 at 10:15, Shop <shop@example.com> wrote:\n> old\n"
    assert strip_quotes(text) == "Where is my order?"


def test_original_message_separator():
    text = "Bitte stornieren.\n\n-----Original Message-----\nFrom: x\nold text"
    assert strip_quotes(text) == "Bitte stornieren."
    text = "Bitte stornieren.\n\n-----Ursprüngliche Nachricht-----\nVon: x\nalt"
    assert strip_quotes(text) == "Bitte stornieren."


def test_outlook_header_block():
    text = "Danke!\n\nVon: Shop <shop@example.com>\nGesendet: Montag, 1. Dezember 2026 10:00\nAn: kunde@example.com\nalt"
    assert strip_quotes(text) == "Danke!"


def test_quote_lines_removed_inline():
    text = "> Zitat oben\nMeine Antwort\n> noch ein Zitat\nEnde"
    assert strip_quotes(text) == "Meine Antwort\nEnde"


def test_mail_starting_with_marker_keeps_text():
    text = "-----Original Message-----\nnur weitergeleitet"
    assert "weitergeleitet" in strip_quotes(text)


def test_empty():
    assert strip_quotes("") == ""
    assert strip_quotes(None) == ""


def test_language():
    assert guess_language("Hallo, wo ist meine Bestellung? Vielen Dank und Grüße") == "de"
    assert guess_language("Hello, where is my order? Thank you and kind regards") == "en"
    assert guess_language("12345") == "unknown"
