import { createElement as h, Fragment, useCallback, useEffect, useRef, useState } from 'react'
import { host, ROUTES_AREA, SIDEBAR_NAV_AREA, TRANSCRIPT_DIRECTIVE_AREA, usePluginI18n } from '@hermes/plugin-sdk'

const PLUGIN_ID = 'brieftaube'
const DEV_DASHBOARD_URL = 'https://dev.shopify.com/dashboard'

// Generated from locales/*.json by scripts/sync_locales.py. Do not edit by hand.
const LOCALES = /* LOCALES:BEGIN */{
  "de": {
    "auto": {
      "intro": "Brieftaube schaut selbst ins Postfach und schreibt für neue Kundenmails einen Entwurf. Gesendet wird nie automatisch, das machst immer du.",
      "minutes": "Nachsehen alle",
      "minutes_option": "{count} Minuten",
      "now_off": "Die Automatik ist aus.",
      "now_on": "Die Automatik ist an. Neue Kundenmails bekommen ab jetzt einen Entwurf. Gesendet wird nur, wenn du klickst.",
      "old_job": "Wenn du noch einen älteren Hermes-Auftrag für Mailentwürfe hast, schalte ihn aus. Sonst arbeiten beide.",
      "saved_off": "Gespeichert. Die Automatik ist aus.",
      "saved_on": "Gespeichert. Die Automatik ist an.",
      "start_hint": "Es zählen nur Mails, die nach dem Einschalten ankommen. Ältere Mails bleiben unberührt.",
      "title": "Automatik"
    },
    "card": {
      "answered_failed": "Originalmail nicht als beantwortet markiert: {error}",
      "answered_ok": "Originalmail als beantwortet markiert.",
      "assign": "Gehört zu dieser Person",
      "assign_hint": "Kennst du die Person oder passt der Name in Shopify? Dann ordne die Bestellung zu. Die Antwort wird mit den Bestelldaten neu geschrieben, gesendet wird nichts. War das ein Test von dir, trag deine Adresse in der Einrichtung als Admin-Mail ein.",
      "body": "Nachricht",
      "cancel": "Abbrechen",
      "check_answer": "Deine Angabe",
      "check_apply": "Mit diesen Angaben neu schreiben",
      "check_drop": "Erledigt, Hinweis entfernen",
      "check_dropped": "Hinweis entfernt. Prüfe den Entwurf vor dem Senden.",
      "check_no": "Nein",
      "check_yes": "Ja",
      "checks_hint": "Beantworte, was du weißt. Danach wird die Antwort passend neu geschrieben. Gesendet wird dabei nichts.",
      "checks_title": "Das musst du noch klären",
      "click_to_edit": "Zum Bearbeiten klicken",
      "concern": "Anliegen",
      "confirm_send": "Bestätigen & senden",
      "confirmed": "Die Bestellung läuft auf eine andere Adresse. Du hast sie dieser Person zugeordnet.",
      "custom_rules": "Eigene Regeln",
      "discard": "Verwerfen",
      "discarded_notice": "Entwurf verworfen.",
      "edit": "Bearbeiten",
      "invalid": "Bitte Empfänger-Adresse und Betreff prüfen.",
      "klarna": "Frage zu Klarna",
      "last_error": "Letzter Versuch fehlgeschlagen: {error}",
      "late_transit": "Bestellung {number} ist seit {days} Tagen unterwegs. Bitte nachsehen.",
      "late_unshipped": "Bestellung {number} wurde vor {days} Tagen aufgegeben und ist noch nicht vollständig versendet. Bitte nachsehen.",
      "legacy": "Ältere Entwurfskarte: nur lesbar. Lass dir einen neuen Entwurf erstellen, um ihn zu senden.",
      "load_failed": "Der Mailentwurf konnte nicht geladen werden.",
      "loading": "Entwurf wird geladen…",
      "lookup": "Suchweg",
      "lookup_email": "per E-Mail-Adresse",
      "lookup_none": "nichts gefunden",
      "lookup_order_number": "per Bestellnummer",
      "lookup_unavailable": "Shopify nicht eingerichtet",
      "mismatch_warning": "Bestellung {numbers} läuft auf eine andere E-Mail-Adresse. Viele bestellen mit einer zweiten Adresse, es kann aber auch jemand Fremdes fragen. Deshalb nutzt die KI noch keine Bestelldaten und fragt freundlich nach der Adresse der Bestellung.",
      "named": "Die Person schreibt von einer anderen Adresse, hat in der Mail aber die Adresse der Bestellung genannt.",
      "needs_check": "In der Antwort fehlt noch eine Angabe. Suche die Stelle „[bitte prüfen“, trage sie über Bearbeiten ein und speichere. Erst dann kannst du senden.",
      "none": "keine",
      "not_found": "In Shopify nicht gefunden: {numbers}",
      "order": "Bestellung",
      "previous": "Andere Fassung",
      "previous_notice": "Die andere Fassung ist wieder da. Mit demselben Knopf wechselst du zurück.",
      "review": "Vor dem Senden prüfen",
      "rewrite": "Neu schreiben",
      "rewrite_failed": "Neu schreiben hat nicht geklappt: {error}",
      "rewrite_now": "Jetzt neu schreiben",
      "rewriting": "Eine neue Fassung wird geschrieben. Das dauert meist unter einer Minute, bei langsamen Modellen länger. Bis dahin bleibt der alte Text stehen.",
      "rewriting_short": "Wird geschrieben…",
      "save_edits": "Änderungen speichern",
      "save_hint": "Strg + Enter speichert.",
      "saved_notice": "Änderungen gespeichert. Prüfe den Entwurf vor dem Senden.",
      "sending": "Wird gesendet…",
      "sent_copy_failed": "Nicht in Gesendet abgelegt: {error}",
      "sent_copy_ok": "Kopie in {folder} abgelegt.",
      "sent_copy_provider": "Der Anbieter legt die Kopie selbst in Gesendet ab.",
      "sent_notice": "Mail an {to} gesendet.",
      "signature": "Diese Signatur wird beim Senden angehängt:",
      "signature_changed": "Nicht gesendet: Die Signatur wurde inzwischen geändert. Prüf die neue Fassung und sende noch einmal.",
      "signature_logo": "Dazu das Logo.",
      "signature_sent": "Gesendet mit dieser Signatur:",
      "status_discarded": "Verworfen",
      "status_sending": "Wird gesendet…",
      "status_sent": "Gesendet",
      "stuck_sending": "Der Versand wurde gestartet, aber nicht bestätigt. Prüfe zuerst den Ordner Gesendet.",
      "subject": "Betreff",
      "test": "Test",
      "test_note": "Diese Mail kommt von deiner Admin-Adresse. Die Antwort ist so geschrieben, als wärst du der Kunde, und kann nur an {to} gehen.",
      "title": "E-Mail-Entwurf",
      "to": "An",
      "unsupported": "Bitte prüfen, das steht weder in der Mail noch in der Bestellung oder deinen Angaben: {list}",
      "unverified_warning": "Bestellung {numbers} konnte dem Absender nicht zugeordnet werden, weil Shopify keine E-Mail-Adresse dazu nennt. Deshalb nutzt die KI noch keine Bestelldaten.",
      "wish": "Was soll anders werden? (freiwillig)",
      "wish_example": "z. B. kürzer und lockerer",
      "writing": "Die Antwort wird geschrieben. Das dauert meist unter einer Minute, bei langsamen Modellen länger."
    },
    "categories": {
      "cancel_change": "Stornieren / Ändern",
      "damaged_wrong": "Beschädigt / falsch geliefert",
      "not_customer": "Newsletter / System",
      "order_status": "Wo ist meine Bestellung",
      "other": "Sonstiges",
      "payment": "Zahlung",
      "product_question": "Frage zum Produkt",
      "return_exchange": "Umtausch / Rückgabe",
      "size_fit": "Größe"
    },
    "customers": {
      "case_dates": "{first} bis {last}",
      "cases": "Fälle",
      "cases_many": "{count} Fälle",
      "delete": "Akte löschen",
      "delete_all": "Alle Akten löschen",
      "delete_all_ask": "Alle Akten mit Notizen und gespeicherten Mails endgültig löschen und die Kundenliste ausschalten? In deinem Postfach ändert sich nichts.",
      "delete_ask": "Akte mit allen gespeicherten Mails endgültig löschen? In deinem Postfach ändert sich nichts. Schreibt der Kunde wieder, entsteht eine neue Akte.",
      "deleted": "Akte gelöscht.",
      "delivered": "zugestellt am {date}",
      "empty": "Hier ist niemand.",
      "filter_all": "Alle",
      "filter_complaint": "Reklamation",
      "filter_many": "Mehrfach",
      "filter_open": "Offen",
      "from_customer": "Kunde",
      "from_shop": "Du",
      "history": "Verlauf",
      "history_loading": "Mails werden geladen…",
      "history_older": "{count} ältere Mails werden nicht gezeigt.",
      "last": "Zuletzt gelesen: {time}",
      "last_error": "Beim Lesen gab es einen Fehler: {error}",
      "late": "dauert zu lange",
      "load_failed": "Das konnte nicht geladen werden: {error}",
      "mails_many": "{count} Mails",
      "mails_one": "1 Mail",
      "missing": "Diese Mail ist weder gespeichert noch im Postfach.",
      "note": "Deine Notiz",
      "note_hint": "Nur für dich. Die KI bekommt Notiz und Ergebnis nie.",
      "ordered": "bestellt am {date}",
      "orders": "Bestellungen",
      "orders_loading": "Bestellungen werden geladen…",
      "orders_none": "Zu dieser Mailadresse gibt es keine Bestellung.",
      "orders_off": "Shopify ist nicht eingerichtet.",
      "orders_recent": "Shopify zeigt dieser App nur Bestellungen der letzten 60 Tage. Ältere fehlen hier. Dafür braucht die App das Recht read_all_orders.",
      "orders_withheld": "{numbers} läuft auf eine andere Mailadresse. Die Daten bleiben deshalb verborgen.",
      "outcome": "Ergebnis",
      "outcome_example": "z. B. Ersatz in XL geschickt",
      "refresh": "Aktualisieren",
      "running": "Das Postfach wird gelesen…",
      "saved": "Gespeichert.",
      "search": "Name oder Mailadresse suchen",
      "select": "Kunden auswählen, um die Akte zu öffnen.",
      "stage_cancelled": "Storniert",
      "stage_delivered": "Zugestellt",
      "stage_partly_shipped": "Teilweise versendet",
      "stage_refunded": "Erstattet",
      "stage_shipped": "Versendet",
      "stage_unpaid": "Nicht bezahlt",
      "stage_unshipped": "Noch nicht versendet",
      "start": "Kundenliste anlegen",
      "start_deleted": "Ein Fall wird mit seinen Mails 12 Monate nach der letzten Mail gelöscht. Die Liste geht an keine KI. Schreibt die KI eine Antwort, bekommt sie höchstens die letzten 3 Mails desselben Falls.",
      "start_intro": "Brieftaube geht Posteingang, Papierkorb und Gesendet der letzten 12 Monate durch und legt für jeden Kunden, der dir geschrieben hat, eine Akte an. Als Kunde zählt, wer mit seiner Mailadresse bestellt hat oder eine echte Bestellnummer nennt. Das wird in Shopify geprüft. Von allen anderen wird nichts gespeichert, ihre Mails bleiben im Postfach. Das kann beim ersten Mal ein paar Minuten dauern. An deinen Mails ändert sich nichts.",
      "start_stored": "Auf diesem Rechner gespeichert werden Name, Mailadresse, Thema, Bestellnummer, Status, deine Notizen und eine Kopie jeder Mail mit Fotos. Löschst du eine Mail in deinem Postfach, bleibt sie hier erhalten. Bestelldaten werden nur beim Öffnen geladen.",
      "start_title": "Kundenliste anlegen",
      "status": "Status",
      "status_done": "Erledigt",
      "status_open": "Offen",
      "status_waiting": "Wartet auf Kunde",
      "topic": "Thema",
      "tracking": "Sendung {number}"
    },
    "drafts": {
      "auto": "automatisch",
      "check": "Angabe fehlt",
      "delete": "Endgültig löschen",
      "delete_all": "Alle löschen ({count})",
      "delete_ask_many": "Alle {count} Entwürfe endgültig löschen? Das lässt sich nicht rückgängig machen.",
      "delete_ask_one": "Diesen Entwurf endgültig löschen? Das lässt sich nicht rückgängig machen.",
      "delete_kept": "Was gerade gesendet wird, ist noch da.",
      "delete_label": "Entwurf an {to} löschen",
      "deleted_many": "{count} Entwürfe gelöscht.",
      "deleted_one": "Entwurf gelöscht.",
      "discarded": "Verworfen",
      "empty_discarded": "Nichts verworfen.",
      "empty_log": "Noch keine Einträge.",
      "empty_open": "Keine offenen Entwürfe.",
      "empty_sent": "Noch nichts gesendet.",
      "job_missing": "Die Automatik ist an, aber der Zeitplan dafür fehlt. Schalte sie oben rechts einmal aus und wieder ein.",
      "last": "Letzter Lauf: {time}",
      "last_counts": "{drafted} neue Entwürfe, {skipped} übersprungen, {failed} fehlgeschlagen",
      "last_error": "Der letzte Lauf hatte einen Fehler: {error}",
      "log": "Verlauf",
      "never": "Noch kein Lauf.",
      "next": "Nächster Lauf: {time}",
      "off": "Die Automatik ist aus. Einschalten kannst du sie oben rechts mit dem Schalter.",
      "on": "Schaut alle {minutes} Minuten nach neuen Mails.",
      "open": "Offen",
      "open_setup": "Zur Einrichtung",
      "original": "Mail des Kunden",
      "original_missing": "Die Mail konnte nicht geladen werden: {error}",
      "outcome_drafted": "Entwurf geschrieben",
      "outcome_exists": "Hatte schon einen Entwurf",
      "outcome_failed": "Fehlgeschlagen",
      "outcome_skipped": "Übersprungen",
      "reason_newsletter_or_system": "Newsletter oder automatische Mail",
      "reason_own_address": "von deiner eigenen Shop-Adresse",
      "requested": "angefragt",
      "run": "Jetzt nachsehen",
      "run_started": "Ist angefragt. Es kann ein bis drei Minuten dauern, bis hier etwas erscheint.",
      "running": "Läuft gerade.",
      "select": "Entwurf auswählen, um ihn zu prüfen.",
      "sent": "Gesendet",
      "toast_many": "{count} neue Antwortentwürfe warten auf dich.",
      "toast_one": "Ein neuer Antwortentwurf wartet auf dich.",
      "toast_title": "Brieftaube",
      "toast_view": "Ansehen",
      "waiting": "{count} Mails kommen beim nächsten Lauf dran.",
      "write_anyway": "Trotzdem Entwurf schreiben"
    },
    "mailbox": {
      "answer_again": "Ja, neu schreiben",
      "answered": "Diese Mail hast du schon beantwortet. Noch eine Antwort schreiben?",
      "attachments": "Anhänge: {list}",
      "back_to_message": "Zur Nachricht",
      "compose": "Schreiben",
      "discard": "Entwurf verwerfen",
      "draft_kept": "Entwurf gespeichert.",
      "empty_folder": "In diesem Ordner sind keine Mails.",
      "empty_unread": "Keine ungelesenen Mails.",
      "folders": "Ordner",
      "loading_folders": "Ordner werden geladen…",
      "loading_mail": "Mail wird geladen…",
      "loading_mails": "Mails werden geladen…",
      "mails": "Mails",
      "message": "Nachricht",
      "move_failed": "Verschieben fehlgeschlagen.",
      "moved_to_trash": "Mail wurde in den Papierkorb verschoben.",
      "new_count": "{count} neu",
      "new_message": "Neue Nachricht",
      "newer": "Neuere",
      "no_mails": "0 Mails",
      "no_subject": "(kein Betreff)",
      "not_set_up": "Das Postfach ist noch nicht eingerichtet. Öffne den Reiter Einrichtung.",
      "older": "Ältere",
      "original": "Ursprüngliche Nachricht",
      "range": "{from} bis {to} von {total}",
      "refresh": "Aktualisieren",
      "reply": "Antworten",
      "reply_title": "Antworten",
      "resume": "Entwurf fortsetzen",
      "resume_reply": "Antwort fortsetzen",
      "select_mail": "Mail auswählen, um sie zu lesen.",
      "send": "Senden",
      "send_failed": "Versand fehlgeschlagen.",
      "sent": "Mail an {to} gesendet.",
      "show_sent": "Gesendete Antwort ansehen",
      "subject": "Betreff",
      "suggest": "Antwort vorschlagen",
      "suggest_exists": "Für diese Mail gibt es schon einen Entwurf. Du findest ihn im Reiter Entwürfe.",
      "summary": "{total} Mails in {folder}",
      "to": "Empfänger",
      "trash_label": "Mail von {sender} in den Papierkorb verschieben",
      "trash_title": "In den Papierkorb verschieben",
      "unknown": "Unbekannt",
      "unread": "{count} ungelesen",
      "unread_only": "Ungelesen"
    },
    "model": {
      "default_model": "Wie in Hermes eingestellt",
      "failed": "Die Modellliste konnte nicht geladen werden: {error}",
      "hermes_first": "Die Wahl gilt sofort. Nur wenn du in den Hermes-Einstellungen selbst ein Modell für „Brieftaube“ gewählt hast, geht das vor.",
      "intro": "Dieses Modell schreibt die Entwürfe in Brieftaube, auf der Seite und in der Automatik. Es bekommt nur die Mail, die gefundene Bestellung und deine passenden Regeln. Im Chat schreibt weiter das Modell des Chats.",
      "loading": "Modelle werden geladen…",
      "local": "Läuft auf diesem Rechner. Die Mail verlässt ihn zum Schreiben nicht.",
      "main": "Es schreibt das Hauptmodell von Hermes. Antwortet es nicht, darf Hermes sein Ersatzmodell nehmen. Die Mail geht dann auch an dessen Anbieter.",
      "missing": "Diesen Anbieter findet Hermes gerade nicht. Prüfe ihn in den Hermes-Einstellungen oder wähle einen anderen.",
      "model": "Modell",
      "no_fallback": "Antwortet das Modell nicht, bekommst du eine Meldung. An ein anderes Modell geht die Mail nicht.",
      "provider": "Anbieter",
      "remote": "Die Mail verlässt diesen Rechner und geht zum Schreiben an {provider}.",
      "sample_language": "de",
      "save_first": "Zum Testen erst speichern.",
      "saved": "Gespeichert. Gilt ab der nächsten Antwort.",
      "test": "Modell testen",
      "test_failed": "Nach {seconds} Sekunden ohne Antwort: {error}",
      "test_hint": "Der Test schickt eine erfundene Kundenmail mit deinen Shop-Angaben und Regeln. Es entsteht kein Entwurf.",
      "test_mail": "Erfundene Mail",
      "test_reply": "Antwort nach {seconds} Sekunden",
      "testing": "Modell schreibt…",
      "title": "KI-Modell"
    },
    "nav": {
      "label": "Brieftaube"
    },
    "page": {
      "title": "Brieftaube"
    },
    "photos": {
      "alt": "Foto aus der Mail: {name}",
      "failed": "{name} konnte nicht geladen werden: {error}",
      "heic": "{name}: Dieses iPhone-Format (HEIC) kann die App nicht anzeigen. Öffne die Mail in deinem Postfach.",
      "loading": "Fotos werden geladen…",
      "show_many": "{count} Fotos anzeigen",
      "show_one": "Foto anzeigen",
      "size": "{name}: Das Bild ist zu groß für die Vorschau.",
      "type": "{name}: Das ist kein Bild, das hier gezeigt werden kann.",
      "zoom": "Zum Vergrößern klicken"
    },
    "privacy": {
      "address_inside": "Achtung: Die Mailadresse des Absenders steht in den Daten und geht deshalb mit ({address}).",
      "also": "Außerdem",
      "attachments": "Anhänge",
      "attachments_what": "nur die Namen: {list}",
      "away": "verlässt diesen Rechner",
      "changed": "mit einem anderen Stand der Daten als unten",
      "chat": "Im Chat gilt das nicht: Lässt du dort eine Mail lesen oder beantworten, bekommt das Modell des Chats auch die Absenderadresse, und bei Listen Absender und Betreff mehrerer Mails. Das Protokoll merkt sich gelesene und vorbereitete Mails, Listen nicht.",
      "concern": "Anliegen",
      "confirmed": "Die Bestellung läuft auf eine andere Adresse. Du hast sie dieser Person zugeordnet.",
      "customer_name": "Name",
      "date": "Datum",
      "empty": "leer",
      "exact": "Genaue Daten ansehen ({count} Zeichen)",
      "exact_note": "Das ist der ganze Inhalt der Anfrage, nur mit Zeilenumbrüchen. Ein Hinweis bei „Neu schreiben“ kommt noch dazu.",
      "failed": "Das konnte nicht zusammengestellt werden: {error}",
      "fetched": "Geholte Daten",
      "found": "Gefunden",
      "found_none": "keine Bestellung",
      "gets": "Das bekommt die KI",
      "gets_when": "Erst wenn eine Antwort geschrieben wird. Das Ansehen hier schickt nichts an eine KI.",
      "here": "auf diesem Rechner",
      "history": "Vorgeschichte",
      "history_what": "{count} frühere Mails desselben Falls, gekürzt und ohne Zitate. Du siehst sie unten in den genauen Daten.",
      "instructions": "Feste Anweisungen ansehen",
      "loading": "Wird zusammengestellt…",
      "log": "Bisher an eine KI gegangen",
      "log_none": "Noch nicht. Das Protokoll läuft seit {date}, frühere Anfragen stehen nicht darin.",
      "mail_server": "Mailserver",
      "mail_server_what": "{host}: die ganze Mail mit Anhängen. Die Anhänge werden nicht ausgewertet.",
      "main_model": "Hauptmodell von Hermes",
      "model": "Modell",
      "name_mail": "steht in der Mail",
      "name_none": "keiner gefunden, die KI grüßt ohne Namen",
      "name_order": "aus der Bestellung",
      "name_sender": "Name des Absenders, sonst war keiner zu finden",
      "named": "Die Bestellung läuft auf eine andere Adresse. Nummer und Adresse der Bestellung stehen aber beide in der Mail, deshalb zählt sie als eigene.",
      "no_words": "keinem bekannten Wort",
      "not": "Das bekommt sie nicht",
      "not_address": "Mailadresse des Absenders ({address})",
      "not_attachments": "Inhalt der Anhänge",
      "not_order": "Die Mailadresse aus der Bestellung",
      "not_quotes": "Den zitierten älteren Verlauf unter der Mail",
      "not_secrets": "Passwörter und Zugangsdaten",
      "not_sender": "Den Namen im Mailkonto des Absenders ({name})",
      "not_withheld": "Die Daten der Bestellung {numbers}. Sie erfährt nur, dass die Nummer nicht zum Absender passt",
      "orders": "Bestellung",
      "orders_none": "keine Bestelldaten",
      "orders_what": "{names} mit Datum, Zahlung, Betrag, Artikeln, Versand mit Sendungsnummer, Erstattungen und Lieferland",
      "own_rules": "Eigene Regeln",
      "plugin_adds": "Vom Plugin",
      "plugin_adds_what": "Sprache, Einordnung und Ergebnis der Bestellsuche",
      "reason_auto_submitted": "automatisch verschickt",
      "reason_configured_sender": "Absender steht in deiner Ausschlussliste",
      "reason_list_header": "Kennzeichen eines Newsletters",
      "reason_precedence_bulk": "Massenmail",
      "reason_system_sender": "Absender ist eine Systemadresse",
      "same": "genau die Daten von unten",
      "shop": "Shopify",
      "shop_both": "{shop}: gesucht nach {numbers}, dann nach der Absenderadresse",
      "shop_email": "{shop}: gesucht nach der Absenderadresse",
      "shop_error": "Shopify meldet einen Fehler: {error} Solange das so ist, schreibt das Plugin keine Antwort und die KI bekommt nichts.",
      "shop_number": "{shop}: gesucht nach {numbers}",
      "shop_off": "nicht eingerichtet, nichts abgefragt",
      "shop_skipped": "nicht gefragt, weil es keine Kundenmail ist",
      "shop_what": "Abgefragt werden Nummer, Datum, Zahlung, Betrag, Artikel, Versand mit Sendungsnummer, Lieferland, Erstattungen sowie Name und Mailadresse der Bestellung. Keine Straße, kein Telefon.",
      "skipped": "Die Automatik lässt solche Mails aus. An die KI geht sie nur, wenn du selbst auf „Antwort vorschlagen“ klickst.",
      "sorted": "So eingeordnet",
      "sorted_note": "Das macht das Plugin selbst mit festen Wortlisten, ohne KI.",
      "subject": "Betreff",
      "sure": "Sicherheit",
      "test": "Testmail: Die Prüfung, ob die Bestellung zum Absender gehört, wird übersprungen.",
      "text": "Text",
      "text_warning": "Nennt der Kunde im Text Adresse oder Telefon, geht das mit.",
      "text_what": "{count} Zeichen, so wie der Kunde ihn geschrieben hat",
      "title": "Datenschutz: Was passiert mit dieser Mail?",
      "unknown_place": "Ort unbekannt",
      "via_auto": "über die Automatik",
      "via_chat": "im Chat, an das Modell des Chats",
      "via_page": "über die Seite",
      "with_hint": "mit deinem Hinweis",
      "withheld": "{numbers} gefunden, aber zurückgehalten: gehört nicht nachweislich zum Absender",
      "words": "Erkannt an",
      "yours": "Von dir",
      "yours_what": "Shop-Angaben und passende Schreibregeln ({count})"
    },
    "replies": {
      "always_more": "Dazu kommen die Mail, die Bestellung und deine Shop-Angaben. Was genau, siehst du im Postfach bei jeder Mail unter „Datenschutz“.",
      "always_title": "Was die KI bei jeder Antwort zusätzlich bekommt",
      "custom_add": "Neue Regel",
      "custom_delete": "Regel löschen",
      "custom_delete_ask": "Regel endgültig löschen?",
      "custom_deleted": "Regel gelöscht.",
      "custom_enabled": "Regel ist an",
      "custom_intro": "Die KI bekommt diesen Text, wenn eines deiner Erkennungswörter im Betreff oder Text der Mail steht. Er kommt zur Regel des Themas dazu.",
      "custom_keywords": "Deine Wörter, mit Komma getrennt",
      "custom_keywords_hint": "Es zählt der Wortanfang: „Geschenk“ findet auch „Geschenkbox“.",
      "custom_name": "Name",
      "custom_none": "Noch keine. Unten kannst du eine anlegen.",
      "custom_text": "Was soll die KI dann schreiben oder beachten?",
      "custom_title": "Eigene Regeln",
      "custom_unnamed": "Neue Regel ohne Namen",
      "custom_unsaved": "Noch nicht gespeichert.",
      "days_hint": "Gezählt werden Kalendertage. Leer heißt: keine Prüfung. Ist eine Bestellung zu spät, bekommst du zusätzlich einen Hinweis auf der Karte.",
      "empty_hint": "Leere Felder bedeuten: keine Regel. Zum Löschen das Feld leeren und speichern.",
      "fixed_hint": "Sie sind fest eingebaut, damit die KI nichts erfindet und keine fremden Bestelldaten verrät. Deine Regeln kommen dazu.",
      "fixed_note": "Fest eingebaut, nur zum Lesen",
      "fixed_title": "Feste Anweisungen",
      "general_intro": "Wie die KI grundsätzlich schreiben soll. Das gilt für jede Antwort, die sie zu einer Kundenmail vorbereitet.",
      "general_label": "Deine Regeln, zum Beispiel Anrede, Ton, Länge und was sie nie schreiben soll",
      "general_title": "Allgemeine Schreibregeln",
      "load_failed": "Die Regeln konnten nicht geladen werden: {error}",
      "name_hint": "Nur für dich: So heißt das Thema hier, im Postfach und auf den Entwürfen. Leer heißt wieder wie vorher.",
      "no_rule": "Noch keine Regel",
      "order_intro": "Hier zählt der Stand der Bestellung in Shopify. Die KI bekommt nur das Feld, das dazu passt, und zwar genau so, wie du es schreibst.",
      "other_intro": "Hier landet jede Mail, die zu keinem Thema passt. Deshalb gibt es hier keine Erkennungswörter.",
      "rule_intro": "Dein Text geht genau so an die KI, wenn eine Mail zu diesem Thema gehört. Schreib hinein, was in deinem Shop wirklich gilt.",
      "rule_off": "Ausgeschaltet",
      "rule_order_status_late": "Dauert zu lange",
      "rule_order_status_shipped": "Versendet",
      "rule_order_status_unpaid": "Noch nicht bezahlt",
      "rule_order_status_unshipped": "Bezahlt, noch nicht versendet",
      "rule_title": "Das bekommt die KI",
      "saved": "Gespeichert. Gilt ab der nächsten Antwort.",
      "senders_builtin": "Fest eingebaut ({count}), jeweils der Teil vor dem @. Ein Klick schaltet ihn aus oder wieder an:",
      "senders_own": "Deine Absender, mit Komma getrennt",
      "ship_days": "Zu lange, wenn nach so vielen Tagen noch nicht versendet",
      "skipped_intro": "Für diese Mails schreibt die Automatik keine Antwort, die KI bekommt sie nur, wenn du selbst auf „Antwort vorschlagen“ klickst. Erkannt werden sie auch an technischen Kennzeichen in der Mail, die fest eingebaut sind:",
      "skipped_title": "Wird ausgelassen",
      "topics_title": "Themen",
      "transit_days": "Zu lange, wenn so viele Tage nach dem Versand noch unterwegs",
      "words_builtin": "Fest eingebaut ({count}). Ein Klick schaltet ein Wort aus oder wieder an:",
      "words_builtin_hint": "Ein Schrägstrich heißt „oder“, was in Klammern steht, kann fehlen. Durchgestrichen heißt aus.",
      "words_hint": "Es zählt der Wortanfang: „Sendung“ findet auch „Sendungsnummer“. Ein eigenes Wort zählt stark.",
      "words_own": "Deine Wörter, mit Komma getrennt",
      "words_senders": "Absender, die nie Kunden sind",
      "words_senders_hint": "Eine Adresse oder ein Teil davon, zum Beispiel „@lieferant.de“. Vorsicht mit „@gmail.com“: Das träfe auch Kunden.",
      "words_title": "Erkennungswörter"
    },
    "roles": {
      "all": "Alle Mails",
      "archive": "Archiv",
      "drafts": "Entwürfe",
      "inbox": "Posteingang",
      "junk": "Spam",
      "sent": "Gesendet",
      "trash": "Papierkorb"
    },
    "setup": {
      "address": "E-Mail-Adresse",
      "app_password_hint": "{provider} braucht ein App-Passwort statt deines normalen Passworts (in den Sicherheitseinstellungen deines Kontos anlegen).",
      "client_id": "Client ID",
      "client_secret": "Client secret",
      "domain": "Shop-Domain (dein-shop.myshopify.com)",
      "extra_facts": "Weitere Angaben, die die KI nennen darf",
      "facts_intro": "Die KI bekommt sie bei jeder Antwort, nennt nur diese Angaben und rät nie. Ein Eintrag pro Zeile.",
      "facts_saved": "Gespeichert. Die KI nutzt es ab der nächsten Antwort.",
      "facts_title": "Zahlungsarten und Shop-Angaben",
      "group_ai": "KI",
      "group_connect": "Verbindungen",
      "group_test": "Zum Testen",
      "imap_enable_hint": "Schalte zuerst IMAP in den Postfach-Einstellungen von {provider} ein.",
      "imap_failed": "IMAP: {error}",
      "imap_host": "IMAP-Server",
      "imap_ok": "IMAP-Anmeldung funktioniert.",
      "imap_port": "IMAP-Port",
      "loading": "Einstellungen werden geladen…",
      "mail_intro": "Wähle deinen Anbieter und melde dich mit deiner Mailadresse an. Passwörter werden in der Profil-.env gespeichert und nie wieder angezeigt.",
      "mail_title": "Mailkonto",
      "not_offered": "Zahlungsarten, die du nicht anbietest (z. B. Klarna)",
      "note_empty": "Noch keine Angaben",
      "note_facts": "Angaben: {count}",
      "note_missing": "Noch nicht eingerichtet",
      "note_off": "Aus",
      "note_on": "An",
      "outlook_note": "Outlook und Microsoft 365 brauchen eine OAuth-Anmeldung und werden noch nicht unterstützt.",
      "owner_intro": "Schreib von einer dieser Adressen an deinen Shop und nenne die Nummer einer echten Bestellung. Brieftaube erkennt den Test, nutzt die Bestellung und schreibt die Antwort so, als wärst du der Kunde. Diese Antwort kann nur an deine Admin-Adresse gehen, nie an den echten Kunden. Leer heißt: Testmodus aus.",
      "owner_label": "Deine Admin-Adressen (eine pro Zeile)",
      "owner_saved_off": "Gespeichert. Der Testmodus ist aus.",
      "owner_saved_on": "Gespeichert. Der Testmodus ist an.",
      "owner_title": "Testmodus mit deiner Admin-Mail",
      "owner_warning": "Trag nur Adressen ein, die dir allein gehören. Sie bekommen auf Nachfrage die Daten jeder Bestellung.",
      "password": "Passwort",
      "password_saved": "Gespeichert. Leer lassen, um es zu behalten.",
      "payment_methods": "Zahlungsarten, die du anbietest",
      "provider": "Anbieter",
      "restart_note": "Die Agent-Tools lesen die neuen Werte beim nächsten Aufruf. Falls noch alte Werte genutzt werden, Hermes neu starten.",
      "save": "Speichern",
      "saved": "Gespeichert.",
      "saving": "Wird gespeichert…",
      "secret_saved": "Gespeichert. Leer lassen, um es zu behalten.",
      "shop_intro": "Mit Shopify sucht Brieftaube die Bestellung heraus, um die es in der Mail geht (nur lesend). Ohne Shopify ist Brieftaube ein reines Postfach.",
      "shop_ok": "Verbunden mit {shop}. Token noch {minutes} Minuten gültig.",
      "shop_open_dashboard": "Dev Dashboard öffnen",
      "shop_scope": "Erteilte Rechte: {scope}",
      "shop_step1": "Öffne das Shopify Dev Dashboard (dieselbe Organisation wie dein Shop) und lege eine App an.",
      "shop_step2": "Gib ihr das Recht read_orders (read_all_orders nur, wenn du Bestellungen älter als 60 Tage brauchst).",
      "shop_step3": "Unter Settings > Access requests > Protected customer data die Kundendaten und die Felder Email (nötig, um Bestellungen dem Absender zuzuordnen) und Name (für die Anrede) freischalten.",
      "shop_step4": "Eine Version veröffentlichen und die App im Shop installieren.",
      "shop_step5": "Client ID und Client secret aus den App-Einstellungen unten eintragen, testen und speichern.",
      "shop_steps_title": "So legst du die App an",
      "shop_test": "Shopify testen",
      "shop_title": "Shopify (optional)",
      "smtp_failed": "SMTP: {error}",
      "smtp_host": "SMTP-Server",
      "smtp_ok": "SMTP-Anmeldung funktioniert.",
      "smtp_port": "SMTP-Port",
      "smtp_security": "SMTP-Verschlüsselung",
      "ssl": "SSL/TLS",
      "starttls": "STARTTLS",
      "suggest": "Vorschlag aus Shopify",
      "suggest_add": "+ {name} ({orders} Bestellungen)",
      "suggest_intro": "Zahlungsarten aus deinen letzten {count} Bestellungen. Shopify liefert keine Liste der eingeschalteten Zahlungsarten. Prüf sie also und ergänze, was fehlt.",
      "suggest_needs_shop": "Richte zuerst Shopify ein und speichere es, dann gibt es einen Vorschlag.",
      "suggest_none": "In den letzten Bestellungen wurden keine Zahlungsarten gefunden.",
      "test": "Verbindung testen",
      "testing": "Wird getestet…"
    },
    "signature": {
      "enabled": "Signatur an jede Mail aus Brieftaube anhängen",
      "intro": "Das Plugin hängt die Signatur beim Senden an, nicht die KI. Schreib auch die Grußformel hinein, zum Beispiel „Viele Grüße“, denn die KI lässt sie dann weg.",
      "logo": "Logo",
      "logo_choose": "Logo auswählen",
      "logo_fetch": "Laden",
      "logo_fetched": "Geladen. Speichere noch, damit es gilt.",
      "logo_hint": "PNG oder JPG, höchstens 500 KB. Manche Mailprogramme zeigen Bilder erst nach einem Klick, der Text ist immer da.",
      "logo_loading": "Lädt…",
      "logo_none": "Kein Logo",
      "logo_note": "{width} Pixel breit",
      "logo_read": "Die Datei konnte nicht gelesen werden.",
      "logo_reload": "Neu laden",
      "logo_remove": "Logo entfernen",
      "logo_replace": "Logo ersetzen",
      "logo_size": "Die Datei ist größer als 500 KB.",
      "logo_type": "Nur PNG oder JPG ist möglich.",
      "logo_url": "Logo von einer Adresse laden (Bild oder Shopseite)",
      "logo_url_hint": "Das Bild wird auf deinem Rechner gespeichert. Ändert sich das Logo im Shop, klicke auf Neu laden.",
      "pixels": "Pixel breit",
      "preview": "Vorschau",
      "preview_intro": "So endet deine Mail. Die Vorschau zeigt auch, was noch nicht gespeichert ist.",
      "preview_mail": "Hier steht deine Antwort.",
      "preview_off": "Die Signatur ist aus. So würde sie aussehen.",
      "saved_off": "Gespeichert. Die Signatur ist aus.",
      "saved_on": "Gespeichert. Die Signatur wird ab jetzt angehängt.",
      "text": "Text der Signatur",
      "text_needed": "Bitte schreib einen Text, solange die Signatur an ist. Viele Mailprogramme blenden Bilder aus.",
      "title": "Signatur",
      "width": "Größe des Logos",
      "width_range": "Die Breite muss zwischen 40 und 600 liegen."
    },
    "tabs": {
      "customers": "Kunden",
      "drafts": "Entwürfe",
      "mailbox": "Postfach",
      "setup": "Einrichtung",
      "signature": "Signatur",
      "topics": "Themen",
      "writing": "Schreibregeln"
    }
  },
  "en": {
    "auto": {
      "intro": "Brieftaube checks the mailbox itself and writes a draft for new customer mails. Nothing is ever sent automatically, that is always up to you.",
      "minutes": "Check every",
      "minutes_option": "{count} minutes",
      "now_off": "The automation is off.",
      "now_on": "The automation is on. New customer mails get a draft from now on. Nothing is sent unless you click.",
      "old_job": "If you still have an older Hermes job for mail drafts, switch it off. Otherwise both will work.",
      "saved_off": "Saved. The automation is off.",
      "saved_on": "Saved. The automation is on.",
      "start_hint": "Only mails that arrive after switching on count. Older mails stay untouched.",
      "title": "Automation"
    },
    "card": {
      "answered_failed": "Original mail not marked as answered: {error}",
      "answered_ok": "Original mail marked as answered.",
      "assign": "Belongs to this person",
      "assign_hint": "Do you know the person, or does the name in Shopify match? Then assign the order. The reply is written again with the order data, nothing is sent. If this was a test of yours, enter your address as admin address in the setup.",
      "body": "Message",
      "cancel": "Cancel",
      "check_answer": "Your answer",
      "check_apply": "Write again with these answers",
      "check_drop": "Done, remove this note",
      "check_dropped": "Note removed. Check the draft before you send it.",
      "check_no": "No",
      "check_yes": "Yes",
      "checks_hint": "Answer what you know. The reply is then written again to fit. Nothing is sent.",
      "checks_title": "You still have to settle this",
      "click_to_edit": "Click to edit",
      "concern": "Concern",
      "confirm_send": "Confirm & send",
      "confirmed": "The order belongs to a different address. You assigned it to this person.",
      "custom_rules": "Own rules",
      "discard": "Discard",
      "discarded_notice": "Draft discarded.",
      "edit": "Edit",
      "invalid": "Please check recipient and subject.",
      "klarna": "Klarna question",
      "last_error": "Last attempt failed: {error}",
      "late_transit": "Order {number} has been in transit for {days} days. Please check.",
      "late_unshipped": "Order {number} was placed {days} days ago and is not fully shipped yet. Please check.",
      "legacy": "Older draft card: read only. Ask for a new draft to send it.",
      "load_failed": "The mail draft could not be loaded.",
      "loading": "Loading draft…",
      "lookup": "Lookup",
      "lookup_email": "by e-mail address",
      "lookup_none": "nothing found",
      "lookup_order_number": "by order number",
      "lookup_unavailable": "Shopify not set up",
      "mismatch_warning": "Order {numbers} belongs to a different e-mail address. Many people order with a second address, but it may also be a stranger asking. So the AI uses no order data yet and kindly asks for the address of the order.",
      "named": "The person writes from another address, but named the address of the order in the mail.",
      "needs_check": "A detail is still missing in this reply. Find “[bitte prüfen” or “[please check”, fill it in with Edit and save. You can send after that.",
      "none": "none",
      "not_found": "Not found in Shopify: {numbers}",
      "order": "Order",
      "previous": "Other version",
      "previous_notice": "The other version is back. The same button switches again.",
      "review": "Check before sending",
      "rewrite": "Write again",
      "rewrite_failed": "Writing again did not work: {error}",
      "rewrite_now": "Write again now",
      "rewriting": "A new version is being written. This usually takes less than a minute, longer with slow models. The old text stays until then.",
      "rewriting_short": "Writing…",
      "save_edits": "Save changes",
      "save_hint": "Ctrl + Enter saves.",
      "saved_notice": "Changes saved. Check the draft before sending.",
      "sending": "Sending…",
      "sent_copy_failed": "Not stored in Sent: {error}",
      "sent_copy_ok": "Copy stored in {folder}.",
      "sent_copy_provider": "The provider stores the copy in Sent itself.",
      "sent_notice": "Mail to {to} sent.",
      "signature": "This signature is appended on sending:",
      "signature_changed": "Not sent: the signature was changed in the meantime. Check the new version and send again.",
      "signature_logo": "Plus the logo.",
      "signature_sent": "Sent with this signature:",
      "status_discarded": "Discarded",
      "status_sending": "Sending…",
      "status_sent": "Sent",
      "stuck_sending": "Sending started but was not confirmed. Check the Sent folder before doing anything else.",
      "subject": "Subject",
      "test": "Test",
      "test_note": "This mail comes from your admin address. The reply is written as if you were the customer and can only go to {to}.",
      "title": "Mail draft",
      "to": "To",
      "unsupported": "Please check, this is not in the mail, the order or your details: {list}",
      "unverified_warning": "Order {numbers} could not be matched to the sender, because Shopify gives no e-mail address for it. So the AI uses no order data yet.",
      "wish": "What should be different? (optional)",
      "wish_example": "e.g. shorter and more casual",
      "writing": "The reply is being written. This usually takes less than a minute, longer with slow models."
    },
    "categories": {
      "cancel_change": "Cancel / change",
      "damaged_wrong": "Damaged / wrong item",
      "not_customer": "Newsletter / system",
      "order_status": "Where is my order",
      "other": "Other",
      "payment": "Payment",
      "product_question": "Product question",
      "return_exchange": "Return / exchange",
      "size_fit": "Size"
    },
    "customers": {
      "case_dates": "{first} to {last}",
      "cases": "Cases",
      "cases_many": "{count} cases",
      "delete": "Delete file",
      "delete_all": "Delete all files",
      "delete_all_ask": "Delete all files with notes and stored mails for good and switch the customer list off? Nothing changes in your mailbox.",
      "delete_ask": "Delete this file with all stored mails for good? Nothing changes in your mailbox. If the customer writes again, a new file is created.",
      "deleted": "File deleted.",
      "delivered": "delivered on {date}",
      "empty": "Nobody here.",
      "filter_all": "All",
      "filter_complaint": "Complaint",
      "filter_many": "Repeated",
      "filter_open": "Open",
      "from_customer": "Customer",
      "from_shop": "You",
      "history": "History",
      "history_loading": "Loading mails…",
      "history_older": "{count} older mails are not shown.",
      "last": "Last read: {time}",
      "last_error": "There was an error while reading: {error}",
      "late": "takes too long",
      "load_failed": "This could not be loaded: {error}",
      "mails_many": "{count} mails",
      "mails_one": "1 mail",
      "missing": "This mail is neither stored nor in the mailbox.",
      "note": "Your note",
      "note_hint": "Only for you. The AI never gets the note or the outcome.",
      "ordered": "ordered on {date}",
      "orders": "Orders",
      "orders_loading": "Loading orders…",
      "orders_none": "There is no order for this mail address.",
      "orders_off": "Shopify is not set up.",
      "orders_recent": "Shopify shows this app only orders of the last 60 days. Older ones are missing here. For them the app needs the scope read_all_orders.",
      "orders_withheld": "{numbers} runs on another mail address, so its data stay hidden.",
      "outcome": "Outcome",
      "outcome_example": "e.g. sent a replacement in XL",
      "refresh": "Refresh",
      "running": "Reading the mailbox…",
      "saved": "Saved.",
      "search": "Search name or mail address",
      "select": "Select a customer to open the file.",
      "stage_cancelled": "Cancelled",
      "stage_delivered": "Delivered",
      "stage_partly_shipped": "Partly shipped",
      "stage_refunded": "Refunded",
      "stage_shipped": "Shipped",
      "stage_unpaid": "Not paid",
      "stage_unshipped": "Not shipped yet",
      "start": "Create the customer list",
      "start_deleted": "A case is deleted with its mails 12 months after the last mail. The list goes to no AI. When the AI writes a reply, it gets at most the last 3 mails of the same case.",
      "start_intro": "Brieftaube goes through the inbox, the trash and the Sent folder of the last 12 months and creates a file for each customer who wrote to you. A customer is who ordered with that mail address or names a real order number. This is looked up in Shopify. Nothing is stored about anyone else, their mails stay in the mailbox. The first time this can take a few minutes. Your mails are not changed.",
      "start_stored": "Stored on this computer are name, mail address, topic, order number, status, your notes and a copy of each mail with its photos. If you delete a mail in your mailbox, it stays here. Order data are only loaded when you open a file.",
      "start_title": "Create the customer list",
      "status": "Status",
      "status_done": "Done",
      "status_open": "Open",
      "status_waiting": "Waiting for customer",
      "topic": "Topic",
      "tracking": "Parcel {number}"
    },
    "drafts": {
      "auto": "automatic",
      "check": "detail missing",
      "delete": "Delete for good",
      "delete_all": "Delete all ({count})",
      "delete_ask_many": "Delete all {count} drafts for good? This cannot be undone.",
      "delete_ask_one": "Delete this draft for good? This cannot be undone.",
      "delete_kept": "What is being sent right now is still there.",
      "delete_label": "Delete draft to {to}",
      "deleted_many": "{count} drafts deleted.",
      "deleted_one": "Draft deleted.",
      "discarded": "Discarded",
      "empty_discarded": "Nothing discarded.",
      "empty_log": "No entries yet.",
      "empty_open": "No open drafts.",
      "empty_sent": "Nothing sent yet.",
      "job_missing": "The automation is on, but its schedule is missing. Turn it off and on again with the switch at the top right.",
      "last": "Last run: {time}",
      "last_counts": "{drafted} new drafts, {skipped} skipped, {failed} failed",
      "last_error": "The last run had an error: {error}",
      "log": "History",
      "never": "No run yet.",
      "next": "Next run: {time}",
      "off": "The automation is off. Turn it on with the switch at the top right.",
      "on": "Checks for new mails every {minutes} minutes.",
      "open": "Open",
      "open_setup": "Open setup",
      "original": "Customer mail",
      "original_missing": "The mail could not be loaded: {error}",
      "outcome_drafted": "Draft written",
      "outcome_exists": "Already had a draft",
      "outcome_failed": "Failed",
      "outcome_skipped": "Skipped",
      "reason_newsletter_or_system": "newsletter or automatic mail",
      "reason_own_address": "from your own shop address",
      "requested": "requested",
      "run": "Check now",
      "run_started": "Requested. It can take one to three minutes until something appears here.",
      "running": "Running now.",
      "select": "Select a draft to review it.",
      "sent": "Sent",
      "toast_many": "{count} new reply drafts are waiting for you.",
      "toast_one": "A new reply draft is waiting for you.",
      "toast_title": "Brieftaube",
      "toast_view": "View",
      "waiting": "{count} mails follow in the next run.",
      "write_anyway": "Write a draft anyway"
    },
    "mailbox": {
      "answer_again": "Yes, write again",
      "answered": "You already answered this mail. Write another reply?",
      "attachments": "Attachments: {list}",
      "back_to_message": "Back to message",
      "compose": "Write",
      "discard": "Discard draft",
      "draft_kept": "Draft kept.",
      "empty_folder": "This folder is empty.",
      "empty_unread": "No unread mails.",
      "folders": "Folders",
      "loading_folders": "Loading folders…",
      "loading_mail": "Loading mail…",
      "loading_mails": "Loading mails…",
      "mails": "Mails",
      "message": "Message",
      "move_failed": "Moving failed.",
      "moved_to_trash": "Mail was moved to the trash.",
      "new_count": "{count} new",
      "new_message": "New message",
      "newer": "Newer",
      "no_mails": "0 mails",
      "no_subject": "(no subject)",
      "not_set_up": "The mailbox is not set up yet. Open the Setup tab.",
      "older": "Older",
      "original": "Original message",
      "range": "{from}–{to} of {total}",
      "refresh": "Refresh",
      "reply": "Reply",
      "reply_title": "Reply",
      "resume": "Continue draft",
      "resume_reply": "Continue reply",
      "select_mail": "Select a mail to read it.",
      "send": "Send",
      "send_failed": "Sending failed.",
      "sent": "Mail to {to} sent.",
      "show_sent": "Show the sent reply",
      "subject": "Subject",
      "suggest": "Suggest a reply",
      "suggest_exists": "There already is a draft for this mail. You find it in the Drafts tab.",
      "summary": "{total} mails in {folder}",
      "to": "Recipient",
      "trash_label": "Move the mail from {sender} to the trash",
      "trash_title": "Move to trash",
      "unknown": "Unknown",
      "unread": "{count} unread",
      "unread_only": "Unread"
    },
    "model": {
      "default_model": "As set in Hermes",
      "failed": "The model list could not be loaded: {error}",
      "hermes_first": "The choice counts right away. Only a model you picked for \"Brieftaube\" in the Hermes settings themselves goes first.",
      "intro": "This model writes the drafts in Brieftaube, on the page and in the automation. It only gets the mail, the order that was found and your matching rules. In the chat, the model of the chat keeps writing.",
      "loading": "Loading models…",
      "local": "Runs on this computer. The mail does not leave it for writing.",
      "main": "The main model of Hermes writes. If it does not answer, Hermes may use its fallback model. The mail then goes to that provider too.",
      "missing": "Hermes cannot find this provider right now. Check it in the Hermes settings or choose another one.",
      "model": "Model",
      "no_fallback": "If the model does not answer, you get a message. The mail does not go to another model.",
      "provider": "Provider",
      "remote": "The mail leaves this computer and is sent to {provider} for writing.",
      "sample_language": "en",
      "save_first": "Save first to test.",
      "saved": "Saved. Counts from the next reply on.",
      "test": "Test the model",
      "test_failed": "No reply after {seconds} seconds: {error}",
      "test_hint": "The test sends an invented customer mail with your shop details and rules. It creates no draft.",
      "test_mail": "Invented mail",
      "test_reply": "Reply after {seconds} seconds",
      "testing": "The model is writing…",
      "title": "AI model"
    },
    "nav": {
      "label": "Brieftaube"
    },
    "page": {
      "title": "Brieftaube"
    },
    "photos": {
      "alt": "Photo from the mail: {name}",
      "failed": "{name} could not be loaded: {error}",
      "heic": "{name}: the app cannot show this iPhone format (HEIC). Open the mail in your mailbox.",
      "loading": "Loading photos…",
      "show_many": "Show {count} photos",
      "show_one": "Show photo",
      "size": "{name}: the picture is too large for the preview.",
      "type": "{name}: this is not a picture that can be shown here.",
      "zoom": "Click to enlarge"
    },
    "privacy": {
      "address_inside": "Note: the sender's mail address is part of the data and therefore goes along ({address}).",
      "also": "Also",
      "attachments": "Attachments",
      "attachments_what": "only the names: {list}",
      "away": "leaves this computer",
      "changed": "with an earlier state of the data below",
      "chat": "This does not hold for the chat: if you have a mail read or answered there, the model of the chat also gets the sender's address, and with lists the sender and subject of several mails. The log notes mails that were read or prepared, but not lists.",
      "concern": "Concern",
      "confirmed": "The order belongs to a different address. You assigned it to this person.",
      "customer_name": "Name",
      "date": "Date",
      "empty": "empty",
      "exact": "Show the exact data ({count} characters)",
      "exact_note": "This is the whole content of the request, only with line breaks. A hint given with \"Write again\" is added to it.",
      "failed": "This could not be put together: {error}",
      "fetched": "Data it loads",
      "found": "Found",
      "found_none": "no order",
      "gets": "What the AI gets",
      "gets_when": "Only when a reply is written. Looking at this sends nothing to an AI.",
      "here": "on this computer",
      "history": "Earlier mails",
      "history_what": "{count} earlier mails of the same case, shortened and without quotes. You can see them below in the exact data.",
      "instructions": "Show the fixed instructions",
      "loading": "Putting it together…",
      "log": "Sent to an AI so far",
      "log_none": "Not yet. The log started on {date}, earlier requests are not in it.",
      "mail_server": "Mail server",
      "mail_server_what": "{host}: the whole mail with attachments. The attachments are not evaluated.",
      "main_model": "main model of Hermes",
      "model": "Model",
      "name_mail": "written in the mail",
      "name_none": "none found, the AI greets without a name",
      "name_order": "from the order",
      "name_sender": "sender's name, no other one was found",
      "named": "The order belongs to a different address. But both the number and the address of the order are in the mail, so it counts as their own.",
      "no_words": "no known word",
      "not": "What it does not get",
      "not_address": "Mail address of the sender ({address})",
      "not_attachments": "Content of the attachments",
      "not_order": "The mail address of the order",
      "not_quotes": "The quoted older conversation below the mail",
      "not_secrets": "Passwords and credentials",
      "not_sender": "The name in the sender's mail account ({name})",
      "not_withheld": "The data of order {numbers}. It only learns that the number does not match the sender",
      "orders": "Order",
      "orders_none": "no order data",
      "orders_what": "{names} with date, payment, total, items, shipping with tracking number, refunds and country",
      "own_rules": "Your own rules",
      "plugin_adds": "From the plugin",
      "plugin_adds_what": "language, sorting and result of the order search",
      "reason_auto_submitted": "sent automatically",
      "reason_configured_sender": "the sender is on your exclusion list",
      "reason_list_header": "marks of a newsletter",
      "reason_precedence_bulk": "bulk mail",
      "reason_system_sender": "the sender is a system address",
      "same": "exactly the data below",
      "shop": "Shopify",
      "shop_both": "{shop}: searched for {numbers}, then for the sender's address",
      "shop_email": "{shop}: searched for the sender's address",
      "shop_error": "Shopify reports an error: {error} As long as that is so, the plugin writes no reply and the AI gets nothing.",
      "shop_number": "{shop}: searched for {numbers}",
      "shop_off": "not set up, nothing requested",
      "shop_skipped": "not asked, because this is not a customer mail",
      "shop_what": "Requested are number, date, payment, total, items, shipping with tracking number, country, refunds, and the name and mail address of the order. No street, no phone number.",
      "skipped": "The automation skips such mails. It only goes to the AI if you click \"Suggest a reply\" yourself.",
      "sorted": "Sorted as",
      "sorted_note": "The plugin does this itself with fixed word lists, without AI.",
      "subject": "Subject",
      "sure": "Certainty",
      "test": "Test mail: the check whether the order belongs to the sender is skipped.",
      "text": "Text",
      "text_warning": "If the customer mentions an address or phone number in the text, it goes along.",
      "text_what": "{count} characters, as the customer wrote it",
      "title": "Privacy: what happens to this mail?",
      "unknown_place": "place unknown",
      "via_auto": "by the automation",
      "via_chat": "in the chat, to the model of the chat",
      "via_page": "from the page",
      "with_hint": "with your hint",
      "withheld": "{numbers} found but withheld: it does not provably belong to the sender",
      "words": "Recognised by",
      "yours": "From you",
      "yours_what": "shop facts and matching writing rules ({count})"
    },
    "replies": {
      "always_more": "The mail, the order and your shop facts are added. For each mail in the mailbox, \"Privacy\" shows exactly what.",
      "always_title": "What the AI also gets for every reply",
      "custom_add": "New rule",
      "custom_delete": "Delete rule",
      "custom_delete_ask": "Delete this rule for good?",
      "custom_deleted": "Rule deleted.",
      "custom_enabled": "Rule is on",
      "custom_intro": "The AI gets this text if one of your words is in the subject or text of the mail. It is added to the rule of the topic.",
      "custom_keywords": "Your words, separated by commas",
      "custom_keywords_hint": "The start of a word counts: “gift” also finds “gifts”.",
      "custom_name": "Name",
      "custom_none": "None yet. You can create one below.",
      "custom_text": "What should the AI write or consider then?",
      "custom_title": "Own rules",
      "custom_unnamed": "New rule without a name",
      "custom_unsaved": "Not saved yet.",
      "days_hint": "Calendar days are counted. Empty means: no check. If an order is late, you also get a note on the card.",
      "empty_hint": "Empty fields mean: no rule. To delete a rule, clear the field and save.",
      "fixed_hint": "They are built in so that the AI invents nothing and gives away no order data of others. Your rules are added to them.",
      "fixed_note": "Built in, read only",
      "fixed_title": "Fixed instructions",
      "general_intro": "How the AI should write in general. Applies to every reply it prepares for a customer mail.",
      "general_label": "Your rules, for example form of address, tone, length and what it must never write",
      "general_title": "General writing rules",
      "load_failed": "The rules could not be loaded: {error}",
      "name_hint": "Only for you: the name of the topic here, in the mailbox and on the drafts. Empty means the original name.",
      "no_rule": "No rule yet",
      "order_intro": "What counts here is the state of the order in Shopify. The AI only gets the field that fits, exactly as you write it.",
      "other_intro": "Every mail that fits no topic ends up here. That is why there are no words for it.",
      "rule_intro": "Your text goes to the AI exactly like this if a mail belongs to this topic. Write what really applies in your shop.",
      "rule_off": "Switched off",
      "rule_order_status_late": "Taking too long",
      "rule_order_status_shipped": "Shipped",
      "rule_order_status_unpaid": "Not paid yet",
      "rule_order_status_unshipped": "Paid, not shipped yet",
      "rule_title": "What the AI gets",
      "saved": "Saved. Applies from the next reply.",
      "senders_builtin": "Built in ({count}), each the part before the @. A click switches it off or on again:",
      "senders_own": "Your senders, separated by commas",
      "ship_days": "Too long if not shipped after this many days",
      "skipped_intro": "The automation writes no reply to these mails and the AI only gets them if you click \"Suggest a reply\" yourself. They are also recognised by technical marks in the mail, which are built in:",
      "skipped_title": "Is skipped",
      "topics_title": "Topics",
      "transit_days": "Too long if still in transit this many days after shipping",
      "words_builtin": "Built in ({count}). A click switches a word off or on again:",
      "words_builtin_hint": "A slash means \"or\", what is in brackets may be missing. Struck through means off.",
      "words_hint": "The start of a word counts: \"parcel\" also finds \"parcels\". A word of your own counts strongly.",
      "words_own": "Your words, separated by commas",
      "words_senders": "Senders that are never customers",
      "words_senders_hint": "An address or a part of one, for example \"@supplier.com\". Careful with \"@gmail.com\": that would also hit customers.",
      "words_title": "Words for recognising"
    },
    "roles": {
      "all": "All mail",
      "archive": "Archive",
      "drafts": "Drafts",
      "inbox": "Inbox",
      "junk": "Spam",
      "sent": "Sent",
      "trash": "Trash"
    },
    "setup": {
      "address": "E-mail address",
      "app_password_hint": "{provider} needs an app password instead of your normal password (create it in your account's security settings).",
      "client_id": "Client ID",
      "client_secret": "Client secret",
      "domain": "Shop domain (your-shop.myshopify.com)",
      "extra_facts": "Other facts the agent may use",
      "facts_intro": "The AI gets them for every reply, states only these facts and never guesses. One entry per line.",
      "facts_saved": "Saved. The agent uses it from the next reply on.",
      "facts_title": "Payment methods and shop facts",
      "group_ai": "AI",
      "group_connect": "Connections",
      "group_test": "For testing",
      "imap_enable_hint": "Turn on IMAP in the {provider} mailbox settings first.",
      "imap_failed": "IMAP: {error}",
      "imap_host": "IMAP server",
      "imap_ok": "IMAP login works.",
      "imap_port": "IMAP port",
      "loading": "Loading settings…",
      "mail_intro": "Choose your provider and sign in with your mailbox address. Passwords are stored in the profile .env and are never shown again.",
      "mail_title": "Mail account",
      "not_offered": "Payment methods you do not offer (e.g. Klarna)",
      "note_empty": "No facts yet",
      "note_facts": "Facts: {count}",
      "note_missing": "Not set up yet",
      "note_off": "Off",
      "note_on": "On",
      "outlook_note": "Outlook and Microsoft 365 need OAuth sign-in and are not supported yet.",
      "owner_intro": "Write to your shop from one of these addresses and name the number of a real order. Brieftaube recognises the test, uses the order and writes the reply as if you were the customer. That reply can only go to your admin address, never to the real customer. Empty means: test mode off.",
      "owner_label": "Your admin addresses (one per line)",
      "owner_saved_off": "Saved. Test mode is off.",
      "owner_saved_on": "Saved. Test mode is on.",
      "owner_title": "Test mode with your admin address",
      "owner_warning": "Enter only addresses that belong to you alone. They get the data of any order they ask about.",
      "password": "Password",
      "password_saved": "Saved. Leave empty to keep it.",
      "payment_methods": "Payment methods you offer",
      "provider": "Provider",
      "restart_note": "The agent tools read the new values on their next call. If something still uses old values, restart Hermes.",
      "save": "Save",
      "saved": "Saved.",
      "saving": "Saving…",
      "secret_saved": "Saved. Leave empty to keep it.",
      "shop_intro": "With Shopify, Brieftaube looks up the order a customer writes about (read only). Without it, Brieftaube works as a plain mailbox.",
      "shop_ok": "Connected to {shop}. Token valid for {minutes} more minutes.",
      "shop_open_dashboard": "Open Dev Dashboard",
      "shop_scope": "Granted scopes: {scope}",
      "shop_step1": "Open the Shopify Dev Dashboard (same organization as your shop) and create an app.",
      "shop_step2": "Give it the access scope read_orders (read_all_orders only if you need orders older than 60 days).",
      "shop_step3": "Under Settings > Access requests > Protected customer data, enable customer data and the fields Email (needed to match orders to the sender) and Name (for the greeting).",
      "shop_step4": "Release a version and install the app on your shop.",
      "shop_step5": "Copy Client ID and Client secret from the app settings into the fields below, then test and save.",
      "shop_steps_title": "How to create the app",
      "shop_test": "Test Shopify",
      "shop_title": "Shopify (optional)",
      "smtp_failed": "SMTP: {error}",
      "smtp_host": "SMTP server",
      "smtp_ok": "SMTP login works.",
      "smtp_port": "SMTP port",
      "smtp_security": "SMTP encryption",
      "ssl": "SSL/TLS",
      "starttls": "STARTTLS",
      "suggest": "Suggest from Shopify",
      "suggest_add": "+ {name} ({orders} orders)",
      "suggest_intro": "Payment methods used in your last {count} orders. Shopify has no list of the methods you have switched on, so check them and add what is missing.",
      "suggest_needs_shop": "Set up and save Shopify first to get a suggestion.",
      "suggest_none": "No payment methods found in recent orders.",
      "test": "Test connection",
      "testing": "Testing…"
    },
    "signature": {
      "enabled": "Append the signature to every mail from Brieftaube",
      "intro": "The plugin appends the signature on sending, not the AI. Include the closing formula, for example \"Kind regards\", because the AI then leaves it out.",
      "logo": "Logo",
      "logo_choose": "Choose logo",
      "logo_fetch": "Load",
      "logo_fetched": "Loaded. Save to apply it.",
      "logo_hint": "PNG or JPG, at most 500 KB. Some mail programs show images only after a click, the text is always there.",
      "logo_loading": "Loading…",
      "logo_none": "No logo",
      "logo_note": "{width} pixels wide",
      "logo_read": "The file could not be read.",
      "logo_reload": "Reload",
      "logo_remove": "Remove logo",
      "logo_replace": "Replace logo",
      "logo_size": "The file is larger than 500 KB.",
      "logo_type": "Only PNG or JPG is possible.",
      "logo_url": "Load the logo from an address (image or shop page)",
      "logo_url_hint": "The image is stored on your computer. If the logo in the shop changes, click Reload.",
      "pixels": "pixels wide",
      "preview": "Preview",
      "preview_intro": "This is how your mail ends. The preview also shows what is not saved yet.",
      "preview_mail": "Your reply goes here.",
      "preview_off": "The signature is off. It would look like this.",
      "saved_off": "Saved. The signature is off.",
      "saved_on": "Saved. The signature is appended from now on.",
      "text": "Signature text",
      "text_needed": "Please enter a text while the signature is on. Many mail programs hide images.",
      "title": "Signature",
      "width": "Logo size",
      "width_range": "The width must be between 40 and 600."
    },
    "tabs": {
      "customers": "Customers",
      "drafts": "Drafts",
      "mailbox": "Mailbox",
      "setup": "Setup",
      "signature": "Signature",
      "topics": "Topics",
      "writing": "Writing rules"
    }
  }
}/* LOCALES:END */

function lookupKey(tree, key) {
  return key.split('.').reduce((node, part) => (node && typeof node === 'object' ? node[part] : undefined), tree)
}

function fmt(text, vars) {
  if (!vars) return text
  return String(text).replace(/\{(\w+)\}/g, (match, name) => (name in vars ? String(vars[name]) : match))
}

// The app's plugin i18n when the host has it, else the browser language.
function translate(hostT, key, vars) {
  let text = hostT ? hostT(key) : null
  if (!text || text === key) {
    const lang = (navigator.language || 'en').slice(0, 2)
    text = lookupKey(LOCALES[lang], key) ?? lookupKey(LOCALES.en, key) ?? key
  }
  return fmt(text, vars)
}

function useT() {
  const hostT = typeof usePluginI18n === 'function' ? usePluginI18n(PLUGIN_ID) : null
  return useCallback((key, vars) => translate(hostT, key, vars), [hostT])
}

const CARD_CSS = `
.bt-card{max-width:680px;border:1px solid var(--ui-stroke-secondary);border-left:3px solid var(--ui-accent-secondary);border-radius:8px;background:var(--ui-bg-card);padding:14px;color:var(--ui-text-primary)}
.bt-card-title{display:flex;justify-content:space-between;gap:12px;margin-bottom:10px;color:var(--ui-accent-secondary);font-weight:650}
.bt-card-facts{display:grid;grid-template-columns:max-content 1fr;gap:3px 12px;margin:0 0 10px;padding:8px 10px;border-radius:6px;background:var(--ui-bg-elevated);font-size:12px}
.bt-card-facts dt{color:var(--ui-text-tertiary)}
.bt-card-facts dd{margin:0;color:var(--ui-text-primary)}
.bt-card-warning{margin:0 0 10px;padding:8px 10px;border:1px solid var(--ui-accent-secondary);border-radius:6px;font-size:12px;font-weight:600}
.bt-card-meta{margin:5px 0;color:var(--ui-text-secondary);font-size:12px}
.bt-card-body{max-height:320px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;font:inherit;font-size:13px;line-height:1.5}
.bt-editable{cursor:text;border-radius:6px}
.bt-editable:hover{background:var(--ui-control-hover-background)}
.bt-test{margin-left:8px;border:1px solid currentColor;border-radius:999px;padding:1px 7px;font-size:11px}
.bt-card-fields{display:grid;gap:8px}
.bt-card-fields label{display:grid;gap:4px;color:var(--ui-text-secondary);font-size:12px}
.bt-input{box-sizing:border-box;width:100%;border:1px solid var(--ui-stroke-secondary);border-radius:6px;background:var(--ui-bg-elevated);color:var(--ui-text-primary);padding:8px;font:inherit}
.bt-input:focus{border-color:var(--ui-accent-secondary);outline:2px solid color-mix(in srgb,var(--ui-accent-secondary) 22%,transparent)}
textarea.bt-input{min-height:160px;resize:vertical}
textarea.bt-edit{min-height:300px;line-height:1.5}
.bt-actions{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
.bt-button{border:1px solid var(--ui-stroke-secondary);border-radius:6px;background:var(--ui-bg-secondary);color:var(--ui-text-primary);padding:7px 11px;cursor:pointer;font:inherit}
.bt-button:hover{background:var(--ui-control-hover-background)}
.bt-button:focus-visible{outline:2px solid var(--ui-accent-secondary);outline-offset:2px}
.bt-button:disabled{opacity:.45;cursor:not-allowed}
.bt-primary{border-color:var(--ui-accent-secondary);background:color-mix(in srgb,var(--ui-accent-secondary) 14%,var(--ui-bg-elevated));color:var(--ui-accent-secondary);font-weight:600}
.bt-notice{margin-top:10px;color:var(--ui-text-secondary);font-size:12px}
.bt-notice[data-error=true]{color:var(--ui-text-primary);font-weight:600}
.bt-signature{margin-top:8px;padding:10px 12px;border:1px solid var(--ui-stroke-secondary);border-radius:6px;background:#fff;color:#222;overflow:auto}
.bt-signature pre{margin:0 0 10px;white-space:pre-wrap;overflow-wrap:anywhere;font-family:Arial,Helvetica,sans-serif;font-size:13px;line-height:1.5;color:#222}
.bt-signature img{display:block}
.bt-signature-note{color:#666;font-size:12px}
.bt-checks{margin-top:10px;padding:10px 12px;border:1px solid var(--ui-accent-secondary);border-radius:6px;font-size:13px}
.bt-check-row{margin-top:10px;overflow-wrap:anywhere}
`

const DRAFT_ID_RE = /^[0-9a-f]{32}$/

function decodeLegacyDraft(encoded) {
  if (typeof encoded !== 'string' || encoded.length > 2048 || !/^[A-Za-z0-9_-]+={0,2}$/.test(encoded)) return null
  try {
    const bytes = Uint8Array.from(atob(encoded.replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0))
    const value = JSON.parse(new TextDecoder().decode(bytes))
    if (!value || typeof value !== 'object' || typeof value.to !== 'string' || typeof value.subject !== 'string' || typeof value.body !== 'string') return null
    return { to: value.to.slice(0, 320), subject: value.subject.slice(0, 500), body: value.body.slice(0, 10000) }
  } catch {
    return null
  }
}

function LegacyDraftCard({ encoded }) {
  const t = useT()
  const draft = decodeLegacyDraft(encoded)
  return h('section', { className: 'bt-card' },
    h('style', null, CARD_CSS),
    h('div', { className: 'bt-card-title' }, h('span', null, t('card.title'))),
    !draft
      ? h('div', { role: 'alert' }, t('card.load_failed'))
      : h('div', null,
        h('div', { className: 'bt-card-meta' }, `${t('card.to')}: ${draft.to}`),
        h('div', { className: 'bt-card-meta' }, `${t('card.subject')}: ${draft.subject}`),
        h('pre', { className: 'bt-card-body' }, draft.body)),
    h('div', { className: 'bt-notice' }, t('card.legacy'))
  )
}

function CaseFacts({ summary, names, t }) {
  if (!summary?.method) return null
  const methodKey = {
    order_number: 'card.lookup_order_number',
    email: 'card.lookup_email',
    unavailable: 'card.lookup_unavailable'
  }[summary.method] || 'card.lookup_none'
  const orders = (summary.orders || []).join(', ')
  const withheld = (summary.withheld_numbers || []).join(', ')
  const notFound = (summary.not_found_numbers || []).join(', ')
  const concern = summary.category ? topicName(names, summary.category, t) : t('card.none')
  const klarna = (summary.sub_intents || []).includes('payment.klarna')
  return h('div', null,
    h('dl', { className: 'bt-card-facts' },
      h('dt', null, t('card.concern')), h('dd', null, klarna ? `${concern} · ${t('card.klarna')}` : concern),
      h('dt', null, t('card.order')), h('dd', null, orders || t('card.none')),
      h('dt', null, t('card.lookup')), h('dd', null, (summary.method === 'order_number' || summary.method === 'email') && !orders && !withheld ? t('card.lookup_none') : t(methodKey)),
      summary.custom_rules?.length > 0 && h('dt', null, t('card.custom_rules')),
      summary.custom_rules?.length > 0 && h('dd', null, summary.custom_rules.join(', '))
    ),
    withheld && h('div', { className: 'bt-card-warning', role: 'alert' },
      t(summary.ownership === 'unverified' ? 'card.unverified_warning' : 'card.mismatch_warning', { numbers: withheld })),
    ['named', 'confirmed'].includes(summary.ownership) && h('div', { className: 'bt-card-meta' }, t(`card.${summary.ownership}`)),
    (summary.late_orders || []).map(o => h('div', { key: o.name, className: 'bt-card-warning', role: 'alert' },
      t(o.stage === 'shipped' ? 'card.late_transit' : 'card.late_unshipped', { number: o.name, days: o.days }))),
    notFound && h('div', { className: 'bt-card-meta' }, t('card.not_found', { numbers: notFound }))
  )
}

function afterSendNotes(after, t) {
  const notes = []
  const copy = after?.sent_copy
  if (copy?.ok && copy.folder) notes.push(t('card.sent_copy_ok', { folder: copy.folder }))
  else if (copy?.ok && copy.skipped) notes.push(t('card.sent_copy_provider'))
  else if (copy && !copy.ok) notes.push(t('card.sent_copy_failed', { error: copy.error || '?' }))
  const answered = after?.answered
  if (answered?.ok) notes.push(t('card.answered_ok'))
  else if (answered && !answered.ok) notes.push(t('card.answered_failed', { error: answered.error || '?' }))
  return notes
}

// The signature exactly as it is appended on sending. White like a mail, whatever the app theme is.
// After sending the server only reports {text, logo: true}.
// realSize: scroll instead of shrinking a logo that is wider than the block.
function SignatureBlock({ signature, before, realSize, t }) {
  return h('div', { className: 'bt-signature' },
    before && h('pre', null, before),
    signature.text && h('pre', null, signature.text),
    typeof signature.logo === 'string' && h('img', { src: signature.logo, alt: 'Logo', style: { width: signature.logo_width, maxWidth: realSize ? 'none' : '100%', height: 'auto' } }),
    signature.logo === true && h('div', { className: 'bt-signature-note' }, t('card.signature_logo')))
}

function sendError(error, t) {
  return /signature was changed/i.test(error?.message || '') ? t('card.signature_changed') : error?.message
}

// `onDraft` tells the drafts tab about every state the server reports.
function DraftCard({ id, rest, onDraft }) {
  const t = useT()
  const [draft, setDraft] = useState(null)
  const [loadError, setLoadError] = useState('')
  const [editing, setEditing] = useState(false)
  const [form, setForm] = useState(null)
  const [busy, setBusy] = useState('')
  const [notice, setNotice] = useState({ text: '', error: false })
  const [wish, setWish] = useState(null) // hint for a new version; null: field closed
  // State updates are async: two clicks in one tick would both pass a `busy` check.
  const inFlight = useRef(false)

  useEffect(() => {
    let active = true
    rest(`/draft/${id}`).then(result => {
      if (!active) return
      if (result?.ok) setDraft(result.draft)
      else setLoadError(result?.error || t('card.load_failed'))
    }).catch(error => { if (active) setLoadError(error?.message || t('card.load_failed')) })
    return () => { active = false }
  }, [id, rest])
  useEffect(() => { if (draft) onDraft?.(draft) }, [draft, onDraft])
  // A new version is written in the background: ask until it is there. Every answer is a new object, so
  // this effect runs again after each one.
  useEffect(() => {
    if (!draft?.rewriting) return
    let active = true
    const timer = setTimeout(() => rest(`/draft/${id}`).then(result => {
      if (!active) return
      if (result?.ok) setDraft(result.draft)
      else setLoadError(result?.error || t('card.load_failed'))
    }).catch(() => { if (active) setDraft({ ...draft }) }), 2000)
    return () => { active = false; clearTimeout(timer) }
  }, [draft, id, rest])

  if (loadError) return h('section', { className: 'bt-card', role: 'alert' }, h('style', null, CARD_CSS), t('card.load_failed'), h('div', { className: 'bt-notice' }, loadError))
  if (!draft) return h('section', { className: 'bt-card' }, h('style', null, CARD_CSS), t('card.loading'))

  const call = async (kind, path, options, onOk) => {
    if (inFlight.current) return
    inFlight.current = true
    setBusy(kind)
    setNotice({ text: '', error: false })
    try {
      const result = await rest(path, options)
      if (!result?.ok) throw new Error(result?.error || '?')
      setDraft(result.draft)
      onOk(result.draft)
    } catch (error) {
      setNotice({ text: sendError(error, t) || '?', error: true })
      // Reload: the server state decides what the card may offer next.
      rest(`/draft/${id}`).then(r => { if (r?.ok) setDraft(r.draft) }).catch(() => {})
    } finally {
      inFlight.current = false
      setBusy('')
    }
  }

  const save = () => {
    if (!form.to.trim() || !form.to.includes('@') || !form.subject.trim()) {
      setNotice({ text: t('card.invalid'), error: true })
      return
    }
    call('save', `/draft/${id}`, { method: 'PUT', body: form }, () => {
      setEditing(false)
      setNotice({ text: t('card.saved_notice'), error: false })
    })
  }
  const send = () => call('send', `/draft/${id}/send`, { method: 'POST', body: { signature: draft.signature?.fingerprint || '' } }, saved => {
    setNotice({ text: [t('card.sent_notice', { to: saved.to }), ...afterSendNotes(saved.after_send, t)].join(' '), error: false })
  })
  const discard = () => call('discard', `/draft/${id}/discard`, { method: 'POST', body: {} }, () => {
    setNotice({ text: t('card.discarded_notice'), error: false })
  })

  const rewrite = () => call('rewrite', `/draft/${id}/rewrite`, { method: 'POST', body: { note: wish || '' } }, () => setWish(null))
  // The user knows that a withheld order belongs to this customer: write again, now with its data.
  const assign = () => call('rewrite', `/draft/${id}/rewrite`, { method: 'POST', body: { confirm_orders: withheld } }, () => setWish(null))
  const applyAnswers = answers => call('rewrite', `/draft/${id}/rewrite`, { method: 'POST', body: { answers } }, () => setWish(null))
  const dropCheck = mark => call('drop', `/draft/${id}/drop_check`, { method: 'POST', body: { mark } }, () => {
    setNotice({ text: t('card.check_dropped'), error: false })
  })
  const previous = () => call('previous', `/draft/${id}/previous`, { method: 'POST', body: {} }, () => {
    setNotice({ text: t('card.previous_notice'), error: false })
  })
  const edit = () => {
    setForm({ to: draft.to, subject: draft.subject, body: draft.body })
    setWish(null)
    setEditing(true)
  }

  const statusLabel = {
    draft: t('card.review'), sending: t('card.status_sending'), sent: t('card.status_sent'), discarded: t('card.status_discarded')
  }[draft.status] || draft.status
  const open = draft.status === 'draft' && !draft.rewriting
  const empty = !draft.body.trim()
  const withheld = draft.case_summary?.withheld_numbers || []
  const unsupported = (draft.case_summary?.unsupported || []).filter(x => `${draft.subject}\n${draft.body}`.includes(x))

  return h('section', { className: 'bt-card' },
    h('style', null, CARD_CSS),
    h('div', { className: 'bt-card-title' }, h('span', null, t('card.title'), draft.test && h('span', { className: 'bt-test' }, t('card.test'))), h('span', null, draft.rewriting ? t('card.rewriting_short') : statusLabel)),
    draft.test && draft.status !== 'sent' && h('div', { className: 'bt-card-meta' }, t('card.test_note', { to: draft.to })),
    h(CaseFacts, { summary: draft.case_summary, names: draft.topic_names, t }),
    open && !editing && draft.can_rewrite && withheld.length > 0 && h('div', { 'data-assign': true },
      h('div', { className: 'bt-card-meta' }, t('card.assign_hint')),
      h('div', { className: 'bt-actions', style: { margin: '8px 0 12px' } },
        h('button', { className: 'bt-button', disabled: !!busy, onClick: assign }, t('card.assign')))),
    editing
      ? h('div', { className: 'bt-card-fields' },
        h('label', null, t('card.to'), h('input', { className: 'bt-input', type: 'email', value: form.to, disabled: !!draft.test, onChange: e => setForm({ ...form, to: e.target.value }) })),
        h('label', null, t('card.subject'), h('input', { className: 'bt-input', value: form.subject, onChange: e => setForm({ ...form, subject: e.target.value }) })),
        h('label', null, t('card.body'), h('textarea', {
          className: 'bt-input bt-edit', autoFocus: true, value: form.body, onChange: e => setForm({ ...form, body: e.target.value }),
          onKeyDown: e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); save() } }
        })),
        h('div', { className: 'bt-card-meta' }, t('card.save_hint')))
      : h('div', null,
        h('div', { className: 'bt-card-meta' }, `${t('card.to')}: ${draft.to}`),
        h('div', { className: 'bt-card-meta' }, `${t('card.subject')}: ${draft.subject}`),
        !empty && h('pre', { className: `bt-card-body${open ? ' bt-editable' : ''}`, title: open ? t('card.click_to_edit') : undefined, onClick: open ? () => { if (!String(window.getSelection?.() || '')) edit() } : undefined }, draft.body)),
    draft.rewriting && h('div', { className: 'bt-notice', role: 'status' }, t(empty ? 'card.writing' : 'card.rewriting')),
    draft.signature && (draft.signature.enabled || draft.status === 'sent') && h('div', null,
      h('div', { className: 'bt-card-meta' }, t(draft.status === 'sent' ? 'card.signature_sent' : 'card.signature')),
      h(SignatureBlock, { signature: draft.signature, t })),
    draft.status === 'sending' && h('div', { className: 'bt-notice', 'data-error': true, role: 'alert' }, t('card.stuck_sending')),
    open && draft.error && !notice.text && h('div', { className: 'bt-notice', 'data-error': true }, t('card.last_error', { error: draft.error })),
    open && !busy && draft.rewrite_error && h('div', { className: 'bt-notice', 'data-error': true, role: 'alert' }, t('card.rewrite_failed', { error: draft.rewrite_error })),
    // Only what is still in the text: after an edit the warning goes away by itself.
    open && unsupported.length > 0 && h('div', { className: 'bt-card-warning', style: { margin: '10px 0 0' }, role: 'alert' }, t('card.unsupported', { list: unsupported.join(', ') })),
    open && !editing && draft.checks?.length > 0 && h(OpenChecks, { key: draft.updated_at, checks: draft.checks, canAnswer: !!draft.can_rewrite, busy: !!busy, onApply: applyAnswers, onDrop: dropCheck, t }),
    open && draft.needs_check && (editing || !draft.checks?.length) && h('div', { className: 'bt-card-warning', style: { margin: '10px 0 0' }, role: 'alert' }, t('card.needs_check')),
    notice.text && h('div', { className: 'bt-notice', 'data-error': notice.error, role: notice.error ? 'alert' : 'status' }, notice.text),
    !editing && wish !== null && h('div', { className: 'bt-card-fields', style: { marginTop: 12 } },
      h('label', null, t('card.wish'), h('input', {
        className: 'bt-input', autoFocus: true, maxLength: 500, placeholder: t('card.wish_example'), value: wish, onChange: e => setWish(e.target.value),
        onKeyDown: e => { if (e.key === 'Enter') { e.preventDefault(); rewrite() } }
      }))),
    !editing && wish !== null && h('div', { className: 'bt-actions' },
      h('button', { className: 'bt-button', disabled: !!busy, onClick: () => setWish(null) }, t('card.cancel')),
      h('button', { className: 'bt-button bt-primary', disabled: !!busy, onClick: rewrite }, t('card.rewrite_now'))),
    draft.status === 'discarded' && draft.can_rewrite && wish === null && !draft.rewriting && h('div', { className: 'bt-actions' },
      h('button', { className: 'bt-button', disabled: !!busy, onClick: () => setWish('') }, t('card.rewrite'))),
    open && (editing || wish === null) && h('div', { className: 'bt-actions' },
      editing
        ? [
          h('button', { key: 'cancel', className: 'bt-button', disabled: !!busy, onClick: () => { setEditing(false); setNotice({ text: '', error: false }) } }, t('card.cancel')),
          h('button', { key: 'save', className: 'bt-button bt-primary', disabled: !!busy, onClick: save }, t('card.save_edits'))
        ]
        : [
          h('button', { key: 'edit', className: 'bt-button', disabled: !!busy, onClick: edit }, t('card.edit')),
          draft.can_rewrite && h('button', { key: 'rewrite', className: 'bt-button', disabled: !!busy, onClick: () => { setNotice({ text: '', error: false }); setWish('') } }, t('card.rewrite')),
          draft.has_previous && h('button', { key: 'previous', className: 'bt-button', disabled: !!busy, onClick: previous }, t('card.previous')),
          h('button', { key: 'discard', className: 'bt-button', disabled: !!busy, onClick: discard }, t('card.discard')),
          h('button', { key: 'send', className: 'bt-button bt-primary', disabled: !!busy || !!draft.needs_check || empty, onClick: send }, busy === 'send' ? t('card.sending') : t('card.confirm_send'))
        ])
  )
}

// What the reply still asks the shop owner. The answers are facts for a new version, a mere note can be taken out.
function OpenChecks({ checks, canAnswer, busy, onApply, onDrop, t }) {
  const [answers, setAnswers] = useState({})
  const set = (question, answer) => setAnswers(now => ({ ...now, [question]: answer }))
  const given = checks.filter(c => (answers[c.question] || '').trim()).map(c => ({ question: c.question, answer: answers[c.question].trim() }))
  return h('div', { className: 'bt-checks', 'data-checks': true },
    h('strong', null, t('card.checks_title')),
    canAnswer && h('div', { className: 'bt-card-meta' }, t('card.checks_hint')),
    checks.map(c => h('div', { key: c.question, className: 'bt-check-row' },
      h('div', null, c.question || c.mark),
      h('div', { className: 'bt-actions', style: { marginTop: 6 } },
        canAnswer && c.kind === 'yes_no' && ['check_yes', 'check_no'].map(key => h('button', {
          key, type: 'button', className: `bt-button${answers[c.question] === t(`card.${key}`) ? ' bt-primary' : ''}`, 'aria-pressed': answers[c.question] === t(`card.${key}`),
          disabled: busy, onClick: () => set(c.question, t(`card.${key}`)) }, t(`card.${key}`))),
        canAnswer && c.question && h('input', { className: 'bt-input', style: { flex: '1 1 160px', width: 'auto' }, maxLength: 300, placeholder: t('card.check_answer'), 'aria-label': `${t('card.check_answer')}: ${c.question}`,
          disabled: busy, value: answers[c.question] || '', onChange: e => set(c.question, e.target.value) }),
        c.kind === 'note' && h('button', { type: 'button', className: 'bt-button', disabled: busy, onClick: () => onDrop(c.mark) }, t('card.check_drop'))))),
    canAnswer && given.length > 0 && h('div', { className: 'bt-actions' },
      h('button', { type: 'button', className: 'bt-button bt-primary', disabled: busy, onClick: () => onApply(given) }, t('card.check_apply'))))
}

function DraftDirective({ attrs, rest }) {
  if (typeof attrs?.id === 'string' && DRAFT_ID_RE.test(attrs.id)) return h(DraftCard, { id: attrs.id, rest })
  return h(LegacyDraftCard, { encoded: attrs?.data })
}

// ------------------------------------------------------------------------------- page

const PAGE_CSS = `
.bt-page{display:flex;flex-direction:column;height:100%;min-height:0;color:var(--ui-text-primary);background:var(--ui-bg-editor)}
.bt-head{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:14px 18px;border-bottom:1px solid var(--ui-stroke-secondary);background:var(--ui-bg-chrome)}
.bt-title-block{border-left:3px solid var(--ui-accent-secondary);padding-left:10px}
.bt-head h1{margin:0;font-size:16px;font-weight:650}
.bt-muted{color:var(--ui-text-tertiary);font-size:12px}
.bt-tabs{display:flex;flex-wrap:wrap;gap:4px;margin-left:auto}
.bt-switch{display:inline-flex;align-items:center;gap:7px;flex:none;border:1px solid var(--ui-stroke-secondary);border-radius:999px;background:var(--ui-bg-quaternary);padding:4px 11px 4px 6px;color:var(--ui-text-primary);cursor:pointer;font:inherit;font-size:12px}
.bt-switch:hover:not(:disabled){border-color:var(--ui-accent-secondary)}
.bt-switch:disabled{opacity:.6;cursor:default}
.bt-switch-track{position:relative;width:28px;height:16px;border-radius:999px;background:var(--ui-text-tertiary);transition:background .15s}
.bt-switch-track::after{content:"";position:absolute;top:2px;left:2px;width:12px;height:12px;border-radius:50%;background:var(--ui-bg-editor);transition:left .15s}
.bt-switch[aria-checked=true] .bt-switch-track{background:var(--ui-accent-secondary)}
.bt-switch[aria-checked=true] .bt-switch-track::after{left:14px}
.bt-editor{flex:1;min-height:0;overflow:auto}
.bt-editor[hidden]{display:none}
.bt-tab{border:0;border-bottom:2px solid transparent;background:transparent;color:var(--ui-text-secondary);padding:6px 10px;cursor:pointer;font:inherit}
.bt-tab[data-active=true]{border-bottom-color:var(--ui-accent-secondary);color:var(--ui-accent-secondary);font-weight:600}
.bt-layout{display:grid;grid-template-columns:190px minmax(240px,320px) minmax(0,1fr);flex:1;min-height:0}
.bt-folders,.bt-list{min-height:0;overflow:auto;border-right:1px solid var(--ui-stroke-secondary)}
.bt-folders{padding:10px}
.bt-section-title{padding:7px 9px;color:var(--ui-accent-secondary);font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.09em}
.bt-folder{display:flex;width:100%;align-items:center;justify-content:space-between;gap:8px;border:0;border-radius:5px;background:transparent;color:var(--ui-text-primary);padding:8px;text-align:left;cursor:pointer;font:inherit}
.bt-folder:hover,.bt-mail:hover{background:var(--ui-control-hover-background)}
.bt-folder[data-active=true]{border-left:2px solid var(--ui-accent-secondary);background:var(--ui-row-active-background);color:var(--ui-accent-secondary);font-weight:600}
.bt-count{border-radius:999px;background:var(--ui-bg-quaternary);padding:2px 6px;color:var(--ui-text-secondary);font-size:10px;white-space:nowrap}
.bt-list{display:flex;flex-direction:column}
.bt-list-title{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:10px;border-bottom:1px solid var(--ui-stroke-secondary);background:var(--ui-bg-chrome);font-size:13px;font-weight:650}
.bt-scroll{min-height:0;flex:1;overflow:auto}
.bt-mail{display:flex;align-items:flex-start;gap:6px;border-bottom:1px solid var(--ui-stroke-quaternary);padding:9px 8px}
.bt-mail[data-active=true]{border-left:2px solid var(--ui-accent-secondary);background:var(--ui-row-active-background)}
.bt-mail-main{display:block;flex:1;min-width:0;border:0;background:transparent;color:inherit;padding:2px 4px;text-align:left;cursor:pointer;font:inherit}
.bt-mail-delete{display:grid;flex:none;width:30px;height:30px;place-items:center;border:0;border-radius:5px;background:transparent;color:var(--ui-text-tertiary);cursor:pointer}
.bt-mail-delete:hover{background:var(--ui-control-hover-background);color:var(--ui-accent-secondary)}
.bt-mail-top{display:flex;align-items:center;justify-content:space-between;gap:8px;font-size:12px}
.bt-subject{overflow:hidden;margin-top:4px;text-overflow:ellipsis;white-space:nowrap;font-size:12px}
.bt-date{margin-top:4px;color:var(--ui-text-tertiary);font-size:10px}
.bt-unread{font-weight:600}
.bt-dot{width:7px;height:7px;flex:none;border-radius:50%;background:var(--ui-accent-secondary)}
.bt-pagination{display:flex;align-items:center;justify-content:space-between;gap:5px;padding:8px;border-top:1px solid var(--ui-stroke-secondary);background:var(--ui-bg-chrome)}
.bt-detail{min-width:0;min-height:0;overflow:auto;padding:20px}
.bt-message h2{margin:0 0 8px;border-bottom:1px solid var(--ui-stroke-secondary);padding-bottom:10px;color:var(--ui-accent-secondary);font-size:18px}
.bt-message pre,.bt-reply-preview pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit;font-size:13px;line-height:1.55}
.bt-privacy{margin-bottom:14px;border:1px solid var(--ui-stroke-secondary);border-radius:6px;background:var(--ui-bg-card);font-size:12px;line-height:1.5}
.bt-privacy summary{padding:8px 10px;color:var(--ui-text-secondary);cursor:pointer}
.bt-privacy>div{padding:0 12px 12px}
.bt-privacy h3{margin:14px 0 6px;color:var(--ui-accent-secondary);font-size:12px;font-weight:650}
.bt-privacy p{margin:4px 0}
.bt-privacy ul{margin:4px 0;padding-left:18px}
.bt-privacy dd{min-width:0;overflow-wrap:anywhere}
.bt-privacy details{margin-top:8px;border:1px solid var(--ui-stroke-secondary);border-radius:6px}
.bt-privacy details pre{max-height:320px;overflow:auto;margin:0;padding:8px 10px;border-top:1px solid var(--ui-stroke-secondary);font-family:monospace;font-size:11px}
.bt-compose-layout{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:18px;min-height:0}
.bt-compose{display:flex;flex-direction:column;gap:10px;min-width:0}
.bt-compose-heading{display:flex;align-items:center;justify-content:space-between;gap:8px}
.bt-compose-heading h2{margin:0;border-left:3px solid var(--ui-accent-secondary);padding-left:9px;color:var(--ui-accent-secondary);font-size:16px}
.bt-reply-preview{min-width:0;overflow:auto;border:1px solid var(--ui-stroke-secondary);border-left:3px solid var(--ui-accent-secondary);border-radius:8px;background:var(--ui-bg-card);padding:14px 16px}
.bt-banner{padding:10px 16px;border-bottom:1px solid var(--ui-stroke-secondary);font-size:12px}
.bt-empty{padding:18px;color:var(--ui-text-tertiary);font-size:12px}
.bt-setup{display:grid;gap:14px;max-width:900px;grid-template-columns:minmax(0,1fr)}
.bt-setup section{border:1px solid var(--ui-stroke-secondary);border-radius:8px;background:var(--ui-bg-card);padding:16px}
.bt-setup h2{margin:0 0 6px;color:var(--ui-accent-secondary);font-size:15px}
.bt-setup p,.bt-setup li{color:var(--ui-text-secondary);font-size:12px;line-height:1.5}
.bt-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin-top:10px}
.bt-grid label{display:grid;gap:4px;color:var(--ui-text-secondary);font-size:12px}
.bt-grid .bt-wide{grid-column:1/-1}
.bt-status{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px 16px}
.bt-drafts{display:flex;flex-direction:column;flex:1;min-height:0}
.bt-drafts[hidden]{display:none}
.bt-drafts .bt-layout{grid-template-columns:minmax(260px,360px) minmax(0,1fr)}
.bt-panes{height:100%}
.bt-panes textarea.bt-input{min-height:78px}
.bt-save{position:sticky;bottom:-20px;border-top:1px solid var(--ui-stroke-secondary);background:var(--ui-bg-editor);padding:12px 0}
.bt-save .bt-actions{align-items:center;margin-top:0}
.bt-words{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}
.bt-word{border:1px solid var(--ui-stroke-secondary);border-radius:999px;background:var(--ui-bg-quaternary);padding:3px 9px;color:var(--ui-text-primary);cursor:pointer;font:inherit;font-size:12px}
.bt-word:hover{border-color:var(--ui-accent-secondary)}
.bt-word[aria-pressed=false]{background:transparent;color:var(--ui-text-tertiary);text-decoration:line-through}
.bt-prompt{max-height:320px;overflow:auto;margin:4px 0;border:1px solid var(--ui-stroke-secondary);border-radius:6px;padding:8px 10px;white-space:pre-wrap;overflow-wrap:anywhere;font-family:monospace;font-size:11px}
.bt-filters{display:flex;flex-wrap:wrap;gap:4px;padding:8px;border-bottom:1px solid var(--ui-stroke-secondary);background:var(--ui-bg-chrome)}
.bt-delete{display:flex;flex-wrap:wrap;align-items:center;gap:8px;padding:8px;border-bottom:1px solid var(--ui-stroke-secondary);font-size:12px}
.bt-delete span{flex:1 1 100%}
.bt-tags{display:flex;flex-wrap:wrap;gap:4px;margin-top:5px}
.bt-log{border-bottom:1px solid var(--ui-stroke-quaternary);padding:10px 12px;font-size:12px}
.bt-log .bt-actions{margin-top:6px}
.bt-review{display:grid;grid-template-columns:minmax(0,680px) minmax(0,1fr);gap:18px;align-items:start}
.bt-size{display:flex;align-items:center;gap:10px;margin-top:12px;color:var(--ui-text-secondary);font-size:12px}
.bt-size input[type=range]{flex:1;min-width:80px;accent-color:var(--ui-accent-secondary)}
.bt-size .bt-input{width:64px}
.bt-check{display:block;margin-top:10px;font-size:13px}
.bt-result{margin-top:8px;font-size:12px}
.bt-photos{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0;font-size:12px}
.bt-photo{border:1px solid var(--ui-stroke-secondary);border-radius:6px;background:transparent;padding:0;cursor:zoom-in;overflow:hidden}
.bt-photo img{display:block;width:120px;height:120px;object-fit:cover}
.bt-photo[aria-pressed=true]{flex:1 1 100%;cursor:zoom-out}
.bt-photo[aria-pressed=true] img{width:100%;height:auto;object-fit:contain}
.bt-search{padding:8px;border-bottom:1px solid var(--ui-stroke-secondary)}
.bt-person{display:flex;flex-wrap:wrap;align-items:flex-start;justify-content:space-between;gap:10px}
.bt-person h2{margin:0;font-size:18px;overflow-wrap:anywhere}
.bt-person .bt-actions{margin-top:0}
.bt-case+.bt-case{margin-top:16px;border-top:1px solid var(--ui-stroke-secondary);padding-top:14px}
.bt-order{padding:8px 0;font-size:13px;line-height:1.5}
.bt-order+.bt-order{border-top:1px solid var(--ui-stroke-quaternary)}
.bt-talk{margin-top:10px;border:1px solid var(--ui-stroke-secondary);border-radius:8px;padding:10px 12px}
.bt-talk[data-from=out]{margin-left:32px;border-left:3px solid var(--ui-accent-secondary)}
.bt-talk[data-from=in]{margin-right:32px}
.bt-talk pre{margin:8px 0 0;white-space:pre-wrap;overflow-wrap:anywhere;font:inherit;font-size:13px;line-height:1.5}
.bt-strong{color:var(--ui-accent-secondary);font-weight:600}
.bt-result[data-ok=false]{font-weight:600}
@media(max-width:850px){.bt-layout{grid-template-columns:140px minmax(0,1fr)}.bt-detail{grid-column:1/-1}.bt-compose-layout,.bt-grid{grid-template-columns:1fr}.bt-drafts .bt-layout{grid-template-columns:minmax(0,1fr);overflow:auto}}
@media(max-width:1300px){.bt-review{grid-template-columns:minmax(0,1fr)}}
`

function useResource(rest, path, refresh) {
  const [state, setState] = useState({ loading: true, data: null, error: '' })
  useEffect(() => {
    if (!path) {
      setState({ loading: false, data: null, error: '' })
      return
    }
    let active = true
    setState({ loading: true, data: null, error: '' })
    rest(path).then(data => {
      if (active) setState({ loading: false, data, error: data?.ok === false ? (data.error || '?') : '' })
    }).catch(error => {
      if (active) setState({ loading: false, data: null, error: error?.message || String(error) })
    })
    return () => { active = false }
  }, [rest, path, refresh])
  return state
}

function dateLabel(value) {
  if (!value) return ''
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString()
}

function folderLabel(folder, t) {
  return folder.role ? t(`roles.${folder.role}`) : folder.display
}

function automationError(message, t) {
  if (/automation is off/i.test(message || '')) return t('drafts.off')
  if (/already has a draft|draft for this mail already exists/i.test(message || '')) return t('mailbox.suggest_exists')
  return message || '?'
}

// Pictures a customer has sent. Nothing is loaded before the click, `path` gives the address
// of one picture.
function Photos({ mail, path, rest, t }) {
  const list = (mail.attachments || []).map((a, index) => ({ ...a, index })).filter(a => /^image\//.test(a.type) || /\.(jpe?g|png|webp|heic|heif)$/i.test(a.name))
  const [state, setState] = useState(null) // null: closed; else {index: result}
  const [large, setLarge] = useState(-1)
  const alive = useRef(true)
  useEffect(() => { alive.current = true; return () => { alive.current = false } }, [])
  if (!list.length) return null
  const show = async () => {
    setState({})
    for (const a of list) {
      const r = await rest(path(a.index)).catch(error => ({ error: error?.message || '?' }))
      if (!alive.current) return
      setState(now => ({ ...now, [a.index]: r || { error: '?' } }))
    }
  }
  if (!state) return h('div', { className: 'bt-photos' }, h('button', { type: 'button', className: 'bt-button', 'data-photos': true, onClick: show }, list.length === 1 ? t('photos.show_one') : t('photos.show_many', { count: list.length })))
  return h('div', { className: 'bt-photos' },
    list.map(a => {
      const r = state[a.index]
      if (!r) return null
      if (r.ok) return h('button', { key: a.index, type: 'button', className: 'bt-photo', title: t('photos.zoom'), 'aria-pressed': large === a.index, onClick: () => setLarge(now => (now === a.index ? -1 : a.index)) }, h('img', { src: r.image, alt: t('photos.alt', { name: a.name }) }))
      return h('div', { key: a.index, role: 'alert' }, ['heic', 'type', 'size'].includes(r.code) ? t(`photos.${r.code}`, { name: a.name }) : t('photos.failed', { name: a.name, error: r.error || '?' }))
    }),
    list.some(a => !state[a.index]) && h('span', { className: 'bt-muted', role: 'status' }, t('photos.loading')))
}

const fileNames = mail => (mail.attachments || []).filter(a => !a.nameless).map(a => a.name).join(', ')

// What the plugin does with one mail and what a model gets. Loaded when opened, because it asks Shopify.
function MailPrivacy({ mail, folder, rest, t }) {
  const [open, setOpen] = useState(false)
  const state = useResource(rest, open ? `/mail/${encodeURIComponent(mail.uid)}/privacy?folder=${encodeURIComponent(folder)}` : '', 0)
  return h('details', { className: 'bt-privacy', open, onToggle: e => { if (e.target === e.currentTarget) setOpen(e.currentTarget.open) } },
    h('summary', null, t('privacy.title')),
    open && h('div', null,
      state.loading && h('p', { className: 'bt-muted', role: 'status' }, t('privacy.loading')),
      state.error && h('p', { role: 'alert' }, t('privacy.failed', { error: state.error })),
      state.data && !state.error && h(PrivacyDetails, { info: state.data, t })))
}

function PrivacyDetails({ info, t }) {
  const { log, sorting, shop, model } = info
  const data = JSON.parse(info.data)
  const list = values => (values || []).filter(Boolean).join(', ')
  const facts = rows => h('dl', { className: 'bt-card-facts' }, rows.filter(Boolean).flatMap(([name, value]) => [
    h('dt', { key: name }, t(`privacy.${name}`)), h('dd', { key: `${name}-value` }, value || t('privacy.empty'))]))
  const writer = m => [m.main && t('privacy.main_model'), m.model && `${m.model} (${m.label || m.provider})`,
    t(m.local === true ? 'privacy.here' : m.local === false ? 'privacy.away' : 'privacy.unknown_place')].filter(Boolean).join(', ')
  const numbers = list(shop.searched_numbers)
  const withheld = list(shop.withheld_numbers)
  const asked = shop.method === 'unavailable' ? t('privacy.shop_off')
    : shop.method === 'none' && sorting.primary === 'not_customer' ? t('privacy.shop_skipped')
      : t(!numbers ? 'privacy.shop_email' : shop.method === 'email' ? 'privacy.shop_both' : 'privacy.shop_number', { shop: shop.domain, numbers })
  const searched = ['order_number', 'email'].includes(shop.method)
  const orders = list((data.orders || []).map(o => o.name))
  const rules = data.reply_rules || {}
  const ownRules = Object.keys(rules.custom || {})
  const ruleCount = (rules.general ? 1 : 0) + Object.keys(rules.topics || {}).length + ownRules.length
  const count = info.data.length.toLocaleString()
  return h('div', null,
    h('h3', null, t('privacy.log')),
    log.calls.length === 0
      ? h('p', null, t('privacy.log_none', { date: dateLabel(log.since) }))
      : h('ul', { 'data-privacy': 'log' }, log.calls.map((c, i) => h('li', { key: i }, [
        dateLabel(c.at), t(`privacy.via_${c.via}`), c.via !== 'chat' && writer(c), c.hint && t('privacy.with_hint'),
        c.same === true && t('privacy.same'), c.same === false && t('privacy.changed')].filter(Boolean).join(' · ')))),
    h('h3', null, t('privacy.sorted')),
    facts([
      ['concern', topicName(info.topic_names, sorting.primary, t)],
      sorting.secondary.length > 0 && ['also', list(sorting.secondary.map(c => topicName(info.topic_names, c, t)))],
      sorting.primary !== 'other' && ['sure', `${Math.round(sorting.confidence * 100)} %`],
      ['words', sorting.primary === 'not_customer' ? list(sorting.reasons.map(r => t(`privacy.reason_${r}`)))
        : list([...new Set(sorting.words.map(w => `"${w[1]}"`))]) || t('privacy.no_words')],
      ownRules.length > 0 && ['own_rules', list(ownRules)]]),
    h('p', { className: 'bt-muted' }, t('privacy.sorted_note')),
    sorting.primary === 'not_customer' && h('p', null, t('privacy.skipped')),
    h('h3', null, t('privacy.fetched')),
    facts([
      ['mail_server', t('privacy.mail_server_what', { host: info.mail_server })],
      ['shop', asked],
      searched && ['found', [orders, withheld && t('privacy.withheld', { numbers: withheld })].filter(Boolean).join(' · ') || t('privacy.found_none')]]),
    searched && h('p', { className: 'bt-muted' }, t('privacy.shop_what')),
    shop.ownership === 'owner' && h('p', null, t('privacy.test')),
    ['named', 'confirmed'].includes(shop.ownership) && h('p', null, t(`privacy.${shop.ownership}`)),
    shop.error && h('div', { className: 'bt-card-warning', role: 'alert' }, t('privacy.shop_error', { error: shop.error })),
    h('h3', null, t('privacy.gets')),
    h('p', { className: 'bt-muted' }, t('privacy.gets_when')),
    facts([
      ['model', writer(model)],
      ['customer_name', data.customer_name ? `${data.customer_name} (${t(`privacy.name_${info.name_from}`)})` : t('privacy.name_none')],
      ['subject', data.mail.subject],
      ['date', dateLabel(data.mail.date)],
      ['text', `${t('privacy.text_what', { count: (data.mail.text || '').length })}. ${t('privacy.text_warning')}`],
      data.mail.attachments?.length > 0 && ['attachments', t('privacy.attachments_what', { list: list(data.mail.attachments) })],
      data.history?.length > 0 && ['history', t('privacy.history_what', { count: data.history.length })],
      ['orders', orders ? t('privacy.orders_what', { names: orders }) : t('privacy.orders_none')],
      ['plugin_adds', t('privacy.plugin_adds_what')],
      ['yours', t('privacy.yours_what', { count: ruleCount })]]),
    model.main && h('p', null, t('model.main')),
    info.address_in_data && h('div', { className: 'bt-card-warning', role: 'alert' }, t('privacy.address_inside', { address: info.address })),
    h('details', null, h('summary', null, t('privacy.exact', { count })),
      h('p', { className: 'bt-muted', style: { padding: '0 10px' } }, t('privacy.exact_note')),
      h('pre', { 'data-privacy': 'data' }, JSON.stringify(data, null, 2))),
    h('details', null, h('summary', null, t('privacy.instructions')), h('pre', null, info.instructions)),
    h('h3', null, t('privacy.not')),
    h('ul', null, [
      !info.address_in_data && info.address && t('privacy.not_address', { address: info.address }),
      info.sender_name && t('privacy.not_sender', { name: info.sender_name }),
      data.mail.attachments?.length > 0 && t('privacy.not_attachments'),
      info.quotes_removed && t('privacy.not_quotes'),
      withheld && t('privacy.not_withheld', { numbers: withheld }),
      searched && shop.ownership !== 'named' && !info.address_in_data && t('privacy.not_order'),
      t('privacy.not_secrets')].filter(Boolean).map(line => h('li', { key: line }, line))),
    h('p', { className: 'bt-muted' }, t('privacy.chat')))
}

function MailboxView({ rest, t, onSetup }) {
  const [folder, setFolder] = useState('INBOX')
  const [unread, setUnread] = useState(false)
  const [offset, setOffset] = useState(0)
  const [selected, setSelected] = useState('')
  const [suggested, setSuggested] = useState(null) // what came of "Suggest a reply" for one mail: {uid, error | answered}
  const [compose, setCompose] = useState(null)
  const [replyContext, setReplyContext] = useState(null)
  const [showCompose, setShowCompose] = useState(false)
  const [refresh, setRefresh] = useState(0)
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const sending = useRef(false)
  const [signature, setSignature] = useState(null)
  const loadSignature = useCallback(() => rest('/signature')
    .then(r => setSignature(r?.ok ? r.signature : null)).catch(() => setSignature(null)), [rest])
  useEffect(() => { loadSignature() }, [loadSignature])
  const folders = useResource(rest, '/folders', refresh)
  const mails = useResource(rest, `/mails?folder=${encodeURIComponent(folder)}&limit=30&offset=${offset}&unread=${unread}`, refresh)
  const message = useResource(rest, selected ? `/mail/${encodeURIComponent(selected)}?folder=${encodeURIComponent(folder)}&mark_seen=true` : '', refresh)

  useEffect(() => { setOffset(0); setSelected('') }, [folder, unread])

  const send = async event => {
    event.preventDefault()
    if (sending.current) return
    sending.current = true
    setNotice('')
    setBusy(true)
    try {
      const result = await rest('/send', { method: 'POST', body: { ...compose, signature: signature?.fingerprint || '' } })
      if (!result?.ok) throw new Error(result?.error || t('mailbox.send_failed'))
      setNotice(t('mailbox.sent', { to: compose.to }))
      setCompose(null)
      setReplyContext(null)
      setShowCompose(false)
      setRefresh(value => value + 1)
    } catch (error) {
      setNotice(sendError(error, t) || t('mailbox.send_failed'))
      loadSignature()
    } finally {
      sending.current = false
      setBusy(false)
    }
  }

  const moveToTrash = async mail => {
    setBusy(true)
    setNotice('')
    try {
      const result = await rest(`/mail/${encodeURIComponent(mail.uid)}?folder=${encodeURIComponent(folder)}`, { method: 'DELETE' })
      if (!result?.ok) throw new Error(result?.error || t('mailbox.move_failed'))
      setSelected('')
      setNotice(t('mailbox.moved_to_trash'))
      setRefresh(value => value + 1)
    } catch (error) {
      setNotice(error?.message || t('mailbox.move_failed'))
    } finally {
      setBusy(false)
    }
  }

  const reply = mail => {
    setReplyContext(mail)
    setShowCompose(true)
    const subject = mail.subject || t('mailbox.no_subject')
    setCompose({
      to: mail.reply_to_addr || mail.from_addr || '',
      subject: /^(re|aw):/i.test(subject) ? subject : `Re: ${subject}`,
      body: '',
      in_reply_to: mail.message_id || null,
      references: [mail.references, mail.message_id].filter(Boolean).join(' ') || null,
      reply_uid: mail.uid,
      reply_folder: folder
    })
  }

  // Writes right away, also while the automation is off, and shows the draft being written.
  // ``again``: the user wants another reply to a mail that was already answered.
  const suggest = async (mail, again = false) => {
    setBusy(true)
    setNotice('')
    setSuggested(null)
    try {
      const result = await rest(`/mail/${encodeURIComponent(mail.uid)}/suggest?folder=${encodeURIComponent(folder)}`, { method: 'POST', body: { again } })
      if (!result?.ok) throw new Error(result?.error || '?')
      if (result.answered) setSuggested({ uid: mail.uid, answered: true, sentId: result.sent_id })
      else openDraft(result.draft.id, result.draft.status)
    } catch (error) {
      setSuggested({ uid: mail.uid, error: automationError(error?.message, t) })
    } finally {
      setBusy(false)
    }
  }

  const failure = folders.error || mails.error || message.error
  const notSetUp = /not set up/i.test(failure || '')
  const inboxRole = (folders.data?.folders || []).find(f => f.name === folder)
  const folderName = inboxRole ? folderLabel(inboxRole, t) : folder

  return h('div', { style: { display: 'contents' } },
    h('div', { className: 'bt-banner', style: { display: 'flex', justifyContent: 'space-between', gap: 8 } },
      h('span', { className: 'bt-muted' },
        mails.data ? `${t('mailbox.summary', { total: mails.data.total, folder: folderName })} · ${t('mailbox.unread', { count: mails.data.unread })}` : ''),
      h('span', { style: { display: 'flex', gap: 8 } },
        h('button', { className: 'bt-button', onClick: () => setRefresh(v => v + 1) }, t('mailbox.refresh')),
        h('button', {
          className: 'bt-button bt-primary',
          onClick: () => {
            if (!compose) {
              setReplyContext(null)
              setCompose({ to: '', subject: '', body: '', in_reply_to: null, references: null })
            }
            setShowCompose(true)
          }
        }, compose ? t('mailbox.resume') : t('mailbox.compose')))),
    failure && h('div', { className: 'bt-banner', role: 'alert' },
      notSetUp ? h('button', { className: 'bt-button', onClick: onSetup }, t('mailbox.not_set_up')) : failure),
    notice && h('div', { className: 'bt-banner', role: 'status' }, notice),
    h('div', { className: 'bt-layout' },
      h('aside', { className: 'bt-folders' },
        h('div', { className: 'bt-section-title' }, t('mailbox.folders')),
        folders.loading && h('div', { className: 'bt-empty' }, t('mailbox.loading_folders')),
        (folders.data?.folders || []).map(item =>
          h('button', { key: item.name, className: 'bt-folder', 'data-active': folder === item.name, onClick: () => setFolder(item.name) },
            h('span', null, folderLabel(item, t)),
            h('span', { className: 'bt-count' }, `${item.total ?? 0}${item.unread > 0 ? ` · ${t('mailbox.new_count', { count: item.unread })}` : ''}`)))),
      h('section', { className: 'bt-list' },
        h('div', { className: 'bt-list-title' },
          h('span', null, t('mailbox.mails')),
          h('label', { className: 'bt-muted' },
            h('input', { type: 'checkbox', checked: unread, onChange: e => setUnread(e.target.checked) }), ' ', t('mailbox.unread_only'))),
        mails.loading && h('div', { className: 'bt-empty' }, t('mailbox.loading_mails')),
        !mails.loading && !mails.error && mails.data?.mails?.length === 0 && h('div', { className: 'bt-empty' }, unread ? t('mailbox.empty_unread') : t('mailbox.empty_folder')),
        h('div', { className: 'bt-scroll' },
          (mails.data?.mails || []).map(item => {
            const sender = item.from_name || item.from_addr || t('mailbox.unknown')
            return h('div', { key: item.uid, className: `bt-mail${item.seen ? '' : ' bt-unread'}`, 'data-active': selected === item.uid },
              h('button', { className: 'bt-mail-main', onClick: () => setSelected(item.uid) },
                h('div', { className: 'bt-mail-top' }, h('span', null, sender), !item.seen && h('span', { className: 'bt-dot' })),
                h('div', { className: 'bt-subject' }, item.subject || t('mailbox.no_subject')),
                h('div', { className: 'bt-date' }, dateLabel(item.date))),
              inboxRole?.role === 'inbox' && h('button', {
                className: 'bt-mail-delete', type: 'button', title: t('mailbox.trash_title'),
                'aria-label': t('mailbox.trash_label', { sender }), disabled: busy, onClick: () => moveToTrash(item)
              }, h('span', { className: 'codicon codicon-trash', 'aria-hidden': true })))
          })),
        h('div', { className: 'bt-pagination' },
          h('button', { className: 'bt-button', disabled: offset === 0 || mails.loading, onClick: () => setOffset(Math.max(0, offset - 30)) }, t('mailbox.newer')),
          h('span', { className: 'bt-muted' }, mails.data?.total ? t('mailbox.range', { from: offset + 1, to: Math.min(offset + 30, mails.data.total), total: mails.data.total }) : t('mailbox.no_mails')),
          h('button', { className: 'bt-button', disabled: mails.loading || !mails.data || offset + 30 >= mails.data.total, onClick: () => setOffset(offset + 30) }, t('mailbox.older')))),
      h('main', { className: 'bt-detail' },
        showCompose && compose
          ? h('div', { className: 'bt-compose-layout' },
            h('form', { className: 'bt-compose', onSubmit: send },
              h('div', { className: 'bt-compose-heading' },
                h('h2', null, compose.in_reply_to ? t('mailbox.reply_title') : t('mailbox.new_message')),
                h('button', { className: 'bt-button', type: 'button', onClick: () => setShowCompose(false) }, t('mailbox.back_to_message'))),
              h('input', { className: 'bt-input', required: true, type: 'email', placeholder: t('mailbox.to'), value: compose.to, onChange: e => setCompose({ ...compose, to: e.target.value }) }),
              h('input', { className: 'bt-input', required: true, placeholder: t('mailbox.subject'), value: compose.subject, onChange: e => setCompose({ ...compose, subject: e.target.value }) }),
              h('textarea', { className: 'bt-input', placeholder: t('mailbox.message'), value: compose.body, onChange: e => setCompose({ ...compose, body: e.target.value }) }),
              signature?.enabled && h('div', { className: 'bt-muted' }, t('card.signature')),
              signature?.enabled && h(SignatureBlock, { signature, t }),
              h('div', { className: 'bt-actions' },
                h('button', { className: 'bt-button', type: 'button', onClick: () => { setCompose(null); setReplyContext(null); setShowCompose(false) } }, t('mailbox.discard')),
                h('button', { className: 'bt-button bt-primary', type: 'submit', disabled: busy }, t('mailbox.send')))),
            replyContext && h('section', { className: 'bt-reply-preview' },
              h('div', { className: 'bt-section-title' }, t('mailbox.original')),
              h('div', { className: 'bt-muted' }, `${replyContext.from_name || ''} <${replyContext.from_addr || ''}>`),
              h('div', { className: 'bt-date' }, dateLabel(replyContext.date)),
              h('p', null, replyContext.subject),
              h('pre', null, replyContext.text)))
          : compose && !selected
            ? h('div', { className: 'bt-empty' }, `${t('mailbox.draft_kept')} `, h('button', { className: 'bt-button', onClick: () => setShowCompose(true) }, t('mailbox.resume')))
            : selected && message.loading
              ? h('div', { className: 'bt-empty' }, t('mailbox.loading_mail'))
              : selected && message.data && !message.error
                ? h('article', { className: 'bt-message' },
                  !['sent', 'drafts', 'trash'].includes(inboxRole?.role) && h(MailPrivacy, { key: `${folder}/${message.data.uid}`, mail: message.data, folder, rest, t }),
                  h('h2', null, message.data.subject || t('mailbox.no_subject')),
                  h('div', { className: 'bt-muted' }, `${message.data.from_name || ''} <${message.data.from_addr || ''}>`),
                  h('div', { className: 'bt-date' }, dateLabel(message.data.date)),
                  fileNames(message.data) && h('p', { className: 'bt-muted' }, t('mailbox.attachments', { list: fileNames(message.data) })),
                  h(Photos, { key: `photos/${folder}/${message.data.uid}`, mail: message.data, path: n => `/mail/${encodeURIComponent(message.data.uid)}/image/${n}?folder=${encodeURIComponent(folder)}`, rest, t }),
                  h('hr', { style: { border: 0, borderTop: '1px solid var(--ui-stroke-secondary)', margin: '16px 0' } }),
                  h('pre', null, message.data.text),
                  h('div', { className: 'bt-actions' },
                    h('button', { className: 'bt-button bt-primary', onClick: () => reply(message.data) }, t('mailbox.reply')),
                    !['sent', 'drafts', 'trash'].includes(inboxRole?.role) && h('button', { className: 'bt-button', disabled: busy, onClick: () => suggest(message.data) }, t('mailbox.suggest')),
                    compose?.in_reply_to && compose.in_reply_to === message.data.message_id && h('button', { className: 'bt-button', onClick: () => setShowCompose(true) }, t('mailbox.resume_reply'))),
                  // Right below the button, so it is seen.
                  suggested?.uid === message.data.uid && suggested.error && h('div', { className: 'bt-notice', 'data-error': true, role: 'alert' }, suggested.error),
                  suggested?.uid === message.data.uid && suggested.answered && h('div', { className: 'bt-notice', 'data-error': true, role: 'alert' }, t('mailbox.answered'),
                    h('div', { className: 'bt-actions' },
                      h('button', { className: 'bt-button', disabled: busy, onClick: () => suggest(message.data, true) }, t('mailbox.answer_again')),
                      suggested.sentId && h('button', { className: 'bt-button', onClick: () => openDraft(suggested.sentId, 'sent') }, t('mailbox.show_sent')))))
                : h('div', { className: 'bt-empty' }, t('mailbox.select_mail'))))
  )
}

function Field({ label, wide, children }) {
  return h('label', { className: wide ? 'bt-wide' : undefined }, label, ...[].concat(children))
}

function Result({ result }) {
  if (!result) return null
  return h('div', { className: 'bt-result', 'data-ok': !!result.ok, role: result.ok ? 'status' : 'alert' }, result.lines.map((line, i) => h('div', { key: i }, line)))
}

// The look of every settings tab: the list of entries on the left, the chosen one on the right.
// groups: [{ title, rows: [{ id, name, note, dirty }], empty }]
function Panes({ groups, selected, onPick, footer, t, children }) {
  const row = ({ id, name, note, dirty }) => h('div', { key: id, className: 'bt-mail', 'data-active': selected === id },
    h('button', { className: 'bt-mail-main', 'data-entry': id, onClick: () => onPick(id) },
      h('div', { className: 'bt-mail-top' }, h('span', null, name),
        dirty && h('span', { className: 'bt-dot', role: 'img', title: t('replies.custom_unsaved'), 'aria-label': t('replies.custom_unsaved') })),
      h('div', { className: 'bt-date bt-subject' }, note)))
  return h('div', { className: 'bt-drafts bt-panes' },
    h('div', { className: 'bt-layout' },
      h('section', { className: 'bt-list' },
        h('div', { className: 'bt-scroll' }, groups.map(group => h('div', { key: group.title },
          h('div', { className: 'bt-section-title' }, group.title),
          group.empty && group.rows.length === 0 && h('div', { className: 'bt-empty' }, group.empty),
          group.rows.map(row)))),
        footer && h('div', { className: 'bt-pagination' }, footer)),
      children))
}

function Pane({ hidden, children }) {
  return h('main', { className: 'bt-detail', hidden }, h('div', { className: 'bt-setup' }, ...[].concat(children)))
}

function SaveBar({ dirty, result, t, children }) {
  return h('div', { className: 'bt-save' },
    h('div', { className: 'bt-actions' }, ...[].concat(children)),
    dirty && !result && h('p', { className: 'bt-muted' }, t('replies.custom_unsaved')),
    h(Result, { result }))
}

// Which model writes, where the mail goes for that, and a try-out with an invented mail.
function ModelSection({ rest, t, report }) {
  const stored = useResource(rest, '/model', 0)
  const list = useResource(rest, '/model/options', 0)
  const [form, setForm] = useState(null)
  const [current, setCurrent] = useState(null)
  const [test, setTest] = useState(null)
  const { save, button, result, clear } = useSave(rest, t)
  const running = test?.state === 'running'
  useEffect(() => {  // once for a test that was started before, then again and again while one runs
    let active = true
    const ask = () => rest('/model/test').then(r => { if (active && r?.ok) setTest(r) }).catch(() => {})
    if (!running) ask()
    const timer = running && setInterval(ask, 1500)
    return () => { active = false; clearInterval(timer) }
  }, [rest, running])
  const saved = current || { provider: stored.data?.provider || '', model: stored.data?.model || '' }
  const dirty = !!form && (form.provider !== saved.provider || form.model !== saved.model)
  const note = !stored.data || stored.error ? '' : saved.model || t('model.default_model')
  useEffect(() => { report('model', { note, dirty }) }, [report, note, dirty])
  const title = h('h2', null, t('model.title'))
  if (!stored.data || stored.error) {
    return h('section', null, title,
      h('div', { className: 'bt-empty', role: stored.error ? 'alert' : 'status' }, stored.error || t('setup.loading')))
  }
  const value = form || saved
  const same = other => other.provider === value.provider && other.model === value.model
  const set = change => { setForm({ ...value, ...change }); clear() }
  const providers = list.data?.providers || []
  const found = providers.find(p => p.slug === value.provider)
  // The stored choice stays selectable even if the list does not contain it (or could not be loaded).
  const shown = !value.provider || found ? providers : [{ slug: value.provider, name: value.provider, models: [] }, ...providers]
  const known = found?.models || []
  const models = !value.model || known.includes(value.model) ? known : [value.model, ...known]
  const main = list.data?.main?.model
  const place = !value.provider ? t('model.main')
    : found?.local.includes(value.model) ? t('model.local')
      : t('model.remote', { provider: found?.name || value.provider })
  const startTest = async () => {
    setTest({ ...saved, state: 'running' })
    try {
      const r = await rest('/model/test', { method: 'POST', body: { language: t('model.sample_language') } })
      if (r?.ok) setTest(r)
      else throw new Error(r?.error || '?')
    } catch (error) {
      setTest({ ...saved, state: 'not_started', error: error?.message || '?' })
    }
  }
  return h(Fragment, null, h('section', null, title,
    h('p', null, t('model.intro')),
    h('div', { className: 'bt-grid' },
      h(Field, { label: t('model.provider') },
        h('select', {
          className: 'bt-input', 'data-model': 'provider', value: value.provider,
          onChange: e => set({ provider: e.target.value, model: providers.find(p => p.slug === e.target.value)?.models[0] || '' })
        },
        h('option', { value: '' }, main ? `${t('model.default_model')} (${main})` : t('model.default_model')),
        shown.map(p => h('option', { key: p.slug, value: p.slug }, p.name)))),
      value.provider && h(Field, { label: t('model.model') },
        h('select', { className: 'bt-input', 'data-model': 'model', value: value.model, onChange: e => set({ model: e.target.value }) },
          models.map(m => h('option', { key: m, value: m }, m))))),
    list.loading && h('p', { className: 'bt-muted' }, t('model.loading')),
    list.error && h('p', { className: 'bt-muted', role: 'alert' }, t('model.failed', { error: list.error })),
    value.provider && list.data && !list.error && !found && h('div', { className: 'bt-card-warning', role: 'alert' }, t('model.missing')),
    (!value.provider || found) && h('p', { 'data-model': 'place' }, place, value.provider && ' ', value.provider && t('model.no_fallback')),
    h('p', { className: 'bt-muted' }, t('model.hermes_first')),
    h('p', { className: 'bt-muted' }, t(same(saved) ? 'model.test_hint' : 'model.save_first'))),
    test?.error && same(test) && h('section', { 'data-ok': false, role: 'alert' },
      test.state === 'failed' ? t('model.test_failed', { seconds: test.seconds, error: test.error }) : test.error),
    test?.state === 'done' && same(test) && h('section', { role: 'status' },
      h('div', { className: 'bt-section-title', style: { paddingLeft: 0 } }, t('model.test_mail')),
      h('div', { className: 'bt-card-body bt-muted' }, test.mail),
      h('div', { className: 'bt-section-title', style: { marginTop: 10, paddingLeft: 0 } }, t('model.test_reply', { seconds: test.seconds })),
      test.subject && h('div', { className: 'bt-card-meta', 'data-model': 'subject' }, `${t('card.subject')}: ${test.subject}`),
      h('div', { className: 'bt-card-body', 'data-model': 'reply' }, test.reply),
      test.unsupported?.length > 0 && h('div', { className: 'bt-card-warning', role: 'alert' }, t('card.unsupported', { list: test.unsupported.join(', ') }))),
    h(SaveBar, { dirty, result, t },
      h('button', { className: 'bt-button', disabled: running || !same(saved), onClick: startTest }, t(running ? 'model.testing' : 'model.test')),
      button(async () => {
        const r = await save('/model/save', value, t('model.saved'))
        if (r) { setCurrent({ provider: r.provider, model: r.model }); setForm(sent => (sent === form ? null : sent)) }
      })))
}

// The one state of the automation for the switch in the header, the setup and the drafts.
function useAutomation(rest, t) {
  const [state, setState] = useState({ data: null, error: '' })
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState(null)
  const changes = useRef(0) // an answer from before a change must not undo it on the page
  const load = useCallback(async () => {
    const before = changes.current
    const r = await rest('/automation').catch(e => ({ ok: false, error: e?.message }))
    if (before === changes.current) setState(now => (r?.ok ? { data: r, error: '' } : { ...now, error: r?.error || '?' }))
  }, [rest])
  const show = useCallback(data => { changes.current += 1; setState({ data, error: '' }) }, [])
  useEffect(() => { load() }, [load])
  useEffect(() => {
    if (!result?.ok) return
    const timer = setTimeout(() => setResult(null), 10000)
    return () => clearTimeout(timer)
  }, [result])
  const toggle = async () => {
    if (busy || !state.data) return
    const enabled = !state.data.enabled
    setBusy(true); setResult(null)
    changes.current += 1
    try {
      const r = await rest('/automation/save', { method: 'POST', body: { enabled, minutes: state.data.minutes } })
      if (!r?.ok) throw new Error(r?.error || '?')
      show(r)
      setResult({ ok: true, text: t(enabled ? 'auto.now_on' : 'auto.now_off') })
    } catch (e) {
      changes.current += 1
      setResult({ ok: false, text: automationError(e?.message, t) })
    } finally {
      setBusy(false)
    }
  }
  return { ...state, busy, result, load, show, toggle }
}

function AutomationSwitch({ automation, t }) {
  const { data, error, busy, toggle } = automation
  const on = !!data?.enabled
  return h('button', {
    type: 'button', role: 'switch', className: 'bt-switch', 'aria-checked': on, 'aria-label': t('auto.title'), 'aria-busy': busy,
    title: data ? t('auto.intro') : error, disabled: busy || !data, onClick: toggle
  }, h('span', { className: 'bt-switch-track', 'aria-hidden': true }), h('span', null, t('auto.title')),
  h('span', { className: 'bt-muted' }, busy || !data ? '…' : t(on ? 'setup.note_on' : 'setup.note_off')))
}

// Which mails are prepared and how often. The switch works at once, the interval is saved.
function AutomationSection({ rest, t, report, automation: stored }) {
  const [form, setForm] = useState(null)
  const { save, button, result, clear } = useSave(rest, t)
  const saved = { enabled: !!stored.data?.enabled, minutes: stored.data?.minutes }
  const minutes = form ?? saved.minutes
  const dirty = minutes !== saved.minutes
  const note = !stored.data ? '' : saved.enabled ? `${t('setup.note_on')}, ${t('auto.minutes_option', { count: saved.minutes })}` : t('setup.note_off')
  useEffect(() => { report('automation', { note, dirty }) }, [report, note, dirty])
  useEffect(() => { clear() }, [saved.enabled]) // "Saved, it is on" is wrong once the switch was used
  const title = h('h2', null, t('auto.title'))
  if (!stored.data) {
    return h('section', null, title,
      h('div', { className: 'bt-empty', role: stored.error ? 'alert' : 'status' }, stored.error || t('setup.loading')))
  }
  return h(Fragment, null,
    h('section', null, title,
      h('p', null, t('auto.intro')),
      h(AutomationSwitch, { automation: stored, t }),
      h('p', { className: 'bt-muted' }, t('auto.start_hint')),
      h('div', { className: 'bt-grid' },
        h(Field, { label: t('auto.minutes') },
          h('select', { className: 'bt-input', 'data-auto': 'minutes', value: minutes, onChange: e => { setForm(Number(e.target.value)); clear() } },
            stored.data.choices.map(n => h('option', { key: n, value: n }, t('auto.minutes_option', { count: n })))))),
      h('p', { className: 'bt-muted' }, t('auto.old_job'))),
    h(SaveBar, { dirty, result, t }, button(async () => {
      const r = await save('/automation/save', { enabled: saved.enabled, minutes }, t(saved.enabled ? 'auto.saved_on' : 'auto.saved_off'))
      if (r) { stored.show(r); setForm(sent => (sent === form ? null : sent)) }
    })))
}

const textLines = text => text.split('\n').map(x => x.trim()).filter(Boolean)

// What the server has stored, as the fields of each entry. Secrets never come back, so they start empty.
function setupForms({ mail, shopify, owner_addresses: owner }) {
  return {
    mail: {
      provider: mail.provider || 'ionos', address: mail.address || '', password: '',
      imap_host: mail.imap_host || '', imap_port: mail.imap_port || '',
      smtp_host: mail.smtp_host || '', smtp_port: mail.smtp_port || '', smtp_security: mail.smtp_security || 'ssl'
    },
    shop: { domain: shopify.domain || '', client_id: shopify.client_id || '', client_secret: '' },
    owner: { addresses: (owner || []).join('\n') }
  }
}

function SetupView({ rest, os, t, automation }) {
  const [state, setState] = useState(null)
  const [error, setError] = useState('')
  const [edits, setEdits] = useState({})
  const [results, setResults] = useState({})
  const [reports, setReports] = useState({}) // note and unsaved state of the model and the automation
  const [busy, setBusy] = useState('')
  const [selected, setSelected] = useState('mail')

  const load = useCallback(async () => {
    const r = await rest('/setup')
    if (!r?.ok) throw new Error(r?.error || '?')
    setState(r)
  }, [rest])
  useEffect(() => { load().catch(e => setError(e?.message || '?')) }, [load])
  const report = useCallback((id, value) => setReports(current => ({ ...current, [id]: value })), [])

  if (!state) {
    return h('div', { className: 'bt-empty', role: error ? 'alert' : 'status' }, error || t('setup.loading'))
  }

  const stored = setupForms(state)
  const { mail, shop, owner } = { ...stored, ...edits }
  const dirty = id => !!edits[id] && JSON.stringify(edits[id]) !== JSON.stringify(stored[id])
  const setResult = (id, result) => setResults(current => ({ ...current, [id]: result }))
  const set = (id, field, value) => {
    setEdits(current => ({ ...current, [id]: { ...(current[id] || stored[id]), [field]: value } }))
    setResult(id, null)
  }
  const setM = (field, value) => set('mail', field, value)
  const setS = (field, value) => set('shop', field, value)
  // `work` returns the result to show below the buttons of that entry.
  const run = async (id, action, work) => {
    setBusy(`${id}-${action}`); setResult(id, null)
    try { setResult(id, await work()) } catch (e) { setResult(id, { ok: false, lines: [e?.message || '?'] }) } finally { setBusy('') }
  }
  const save = (id, path, body, okLines) => run(id, 'save', async () => {
    const sent = edits[id]
    const r = await rest(path, { method: 'POST', body })
    if (!r?.ok) return { ok: false, lines: [r?.error || '?'] }
    // Only this entry is fresh now. Unsaved changes in the others stay, and so does what was typed meanwhile.
    const fresh = await load().then(() => true, () => false)
    if (fresh) setEdits(current => (current[id] === sent ? Object.fromEntries(Object.entries(current).filter(([key]) => key !== id)) : current))
    return { ok: true, lines: okLines(r) }
  })
  const saveButton = (id, onClick) => h('button', { className: 'bt-button bt-primary', disabled: !!busy, onClick }, t(busy === `${id}-save` ? 'setup.saving' : 'setup.save'))
  const bar = (id, onSave, ...others) => h(SaveBar, { dirty: dirty(id), result: results[id], t }, ...others, saveButton(id, onSave))

  const preset = state.providers.find(p => p.id === mail.provider) || state.providers[0]
  const custom = mail.provider === 'custom'

  const testMail = () => run('mail', 'test', async () => {
    const r = await rest('/setup/mail/test', { method: 'POST', body: mail })
    const lines = []
    if (r?.error && !r.imap) lines.push(r.error)
    if (r?.imap) lines.push(r.imap.ok ? t('setup.imap_ok') : t('setup.imap_failed', { error: r.imap.error }))
    if (r?.smtp) lines.push(r.smtp.ok ? t('setup.smtp_ok') : t('setup.smtp_failed', { error: r.smtp.error }))
    return { ok: !!r?.ok, lines }
  })
  const testShop = () => run('shop', 'test', async () => {
    const r = await rest('/setup/shopify/test', { method: 'POST', body: shop })
    return r?.ok
      ? { ok: true, lines: [t('setup.shop_ok', { shop: r.shop_name, minutes: r.expires_in_minutes }), t('setup.shop_scope', { scope: r.scope || '—' })] }
      : { ok: false, lines: [r?.error || '?'] }
  })
  const saveMail = () => save('mail', '/setup/mail/save', mail, () => [t('setup.saved'), t('setup.restart_note')])
  const saveShop = () => save('shop', '/setup/shopify/save', shop, () => [t('setup.saved')])
  const saveOwner = () => save('owner', '/setup/owner_addresses/save', { owner_addresses: textLines(owner.addresses) },
    r => [t(r.owner_addresses?.length ? 'setup.owner_saved_on' : 'setup.owner_saved_off')])
  const row = (id, name, note) => ({ id, name, note, dirty: dirty(id) })
  const reported = (id, name) => ({ id, name, ...reports[id] })
  const groups = [
    { title: t('setup.group_connect'), rows: [
      row('mail', t('setup.mail_title'), state.mail.address || t('setup.note_missing')),
      row('shop', t('setup.shop_title'), state.shopify.domain || t('setup.note_missing'))] },
    { title: t('setup.group_ai'), rows: [reported('model', t('model.title')), reported('automation', t('auto.title'))] },
    { title: t('setup.group_test'), rows: [
      row('owner', t('setup.owner_title'), t(textLines(stored.owner.addresses).length ? 'setup.note_on' : 'setup.note_off'))] }
  ]
  // All entries stay mounted, so nothing typed gets lost when another one is opened.
  return h(Panes, { groups, selected, onPick: setSelected, t },
    h(Pane, { hidden: selected !== 'mail' }, h('section', null,
      h('h2', null, t('setup.mail_title')),
      h('p', null, t('setup.mail_intro')),
      h('div', { className: 'bt-grid' },
        h(Field, { label: t('setup.provider') },
          h('select', { className: 'bt-input', value: mail.provider, onChange: e => setM('provider', e.target.value) },
            state.providers.map(p => h('option', { key: p.id, value: p.id }, p.label)))),
        h(Field, { label: t('setup.address') }, h('input', { className: 'bt-input', type: 'email', autoComplete: 'off', value: mail.address, onChange: e => setM('address', e.target.value) })),
        h(Field, { label: t('setup.password'), wide: true },
          h('input', { className: 'bt-input', type: 'password', autoComplete: 'new-password', value: mail.password, placeholder: state.mail.password_saved ? t('setup.password_saved') : '', onChange: e => setM('password', e.target.value) })),
        custom && h(Field, { label: t('setup.imap_host') }, h('input', { className: 'bt-input', value: mail.imap_host, onChange: e => setM('imap_host', e.target.value) })),
        custom && h(Field, { label: t('setup.imap_port') }, h('input', { className: 'bt-input', inputMode: 'numeric', value: mail.imap_port, placeholder: '993', onChange: e => setM('imap_port', e.target.value) })),
        custom && h(Field, { label: t('setup.smtp_host') }, h('input', { className: 'bt-input', value: mail.smtp_host, onChange: e => setM('smtp_host', e.target.value) })),
        custom && h(Field, { label: t('setup.smtp_port') }, h('input', { className: 'bt-input', inputMode: 'numeric', value: mail.smtp_port, placeholder: '465', onChange: e => setM('smtp_port', e.target.value) })),
        custom && h(Field, { label: t('setup.smtp_security') },
          h('select', { className: 'bt-input', value: mail.smtp_security, onChange: e => setM('smtp_security', e.target.value) },
            h('option', { value: 'ssl' }, t('setup.ssl')), h('option', { value: 'starttls' }, t('setup.starttls'))))),
      !custom && h('p', { className: 'bt-muted' }, `IMAP ${preset.imap_host}:${preset.imap_port} · SMTP ${preset.smtp_host}:${preset.smtp_port} (${preset.smtp_security.toUpperCase()})`),
      preset.app_password && h('p', null, t('setup.app_password_hint', { provider: preset.label })),
      preset.note === 'imap_must_be_enabled' && h('p', null, t('setup.imap_enable_hint', { provider: preset.label })),
      h('p', { className: 'bt-muted' }, t('setup.outlook_note'))),
      bar('mail', saveMail, h('button', { className: 'bt-button', disabled: !!busy, onClick: testMail }, busy === 'mail-test' ? t('setup.testing') : t('setup.test')))),
    h(Pane, { hidden: selected !== 'shop' }, h('section', null,
      h('h2', null, t('setup.shop_title')),
      h('p', null, t('setup.shop_intro')),
      h('div', { className: 'bt-section-title' }, t('setup.shop_steps_title')),
      h('ol', null, ['shop_step1', 'shop_step2', 'shop_step3', 'shop_step4', 'shop_step5'].map(key => h('li', { key }, t(`setup.${key}`)))),
      h('button', { className: 'bt-button', type: 'button', onClick: () => os?.openExternal?.(DEV_DASHBOARD_URL) }, t('setup.shop_open_dashboard')),
      h('div', { className: 'bt-grid' },
        h(Field, { label: t('setup.domain'), wide: true }, h('input', { className: 'bt-input', autoComplete: 'off', value: shop.domain, onChange: e => setS('domain', e.target.value) })),
        h(Field, { label: t('setup.client_id') }, h('input', { className: 'bt-input', autoComplete: 'off', value: shop.client_id, onChange: e => setS('client_id', e.target.value) })),
        h(Field, { label: t('setup.client_secret') },
          h('input', { className: 'bt-input', type: 'password', autoComplete: 'new-password', value: shop.client_secret, placeholder: state.shopify.client_secret_saved ? t('setup.secret_saved') : '', onChange: e => setS('client_secret', e.target.value) })))),
      bar('shop', saveShop, h('button', { className: 'bt-button', disabled: !!busy, onClick: testShop }, busy === 'shop-test' ? t('setup.testing') : t('setup.shop_test')))),
    h(Pane, { hidden: selected !== 'model' }, h(ModelSection, { rest, t, report })),
    h(Pane, { hidden: selected !== 'automation' }, h(AutomationSection, { rest, t, report, automation })),
    h(Pane, { hidden: selected !== 'owner' }, h('section', null,
      h('h2', null, t('setup.owner_title')),
      h('p', null, t('setup.owner_intro')),
      h('div', { className: 'bt-grid' },
        h(Field, { label: t('setup.owner_label'), wide: true },
          h('textarea', { className: 'bt-input', rows: 2, value: owner.addresses, onChange: e => set('owner', 'addresses', e.target.value) }))),
      h('p', { className: 'bt-muted' }, t('setup.owner_warning'))),
      bar('owner', saveOwner)))
}

// ------------------------------------------------------------- reply rules and signature

const ORDER_RULES = ['order_status_unpaid', 'order_status_unshipped', 'order_status_shipped', 'order_status_late']
const LOGO_MAX_BYTES = 500000
const LOGO_WIDTH = [40, 600]

// Loads /replies once. Without a successful load no form is shown, so a failed request can never
// lead to empty fields being saved over the stored rules.
function useReplies(rest) {
  const [state, setState] = useState({ data: null, error: '' })
  useEffect(() => {
    let active = true
    rest('/replies').then(r => { if (active) setState(r?.ok ? { data: r, error: '' } : { data: null, error: r?.error || '?' }) })
      .catch(error => { if (active) setState({ data: null, error: error?.message || '?' }) })
    return () => { active = false }
  }, [rest])
  return state
}

function useSave(rest, t) {
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState(null)
  const inFlight = useRef(false)
  const save = async (path, body, okText) => {
    if (inFlight.current) return null
    inFlight.current = true
    setBusy(true); setResult(null)
    try {
      const r = await rest(path, { method: 'POST', body })
      setResult({ ok: !!r?.ok, lines: [r?.ok ? okText : (r?.error || '?')] })
      return r?.ok ? r : null
    } catch (error) {
      setResult({ ok: false, lines: [error?.message || '?'] })
      return null
    } finally {
      inFlight.current = false
      setBusy(false)
    }
  }
  const button = onClick => h('button', { className: 'bt-button bt-primary', disabled: busy, onClick }, busy ? t('setup.saving') : t('setup.save'))
  return { save, button, result, clear: () => setResult(null) }
}

function LoadState({ error, t }) {
  return h('div', { className: 'bt-empty', role: error ? 'alert' : 'status' }, error ? t('replies.load_failed', { error }) : t('setup.loading'))
}

const FACTS = ['payment_methods', 'payment_methods_not_offered', 'extra_facts']

// Payment methods and other facts of the shop. Like the general rules, a model gets them for every reply.
function FactsSection({ rest, t, report }) {
  const stored = useResource(rest, '/setup', 0)
  const [current, setCurrent] = useState(null)
  const [form, setForm] = useState(null)
  const [suggestion, setSuggestion] = useState(null)
  const [searching, setSearching] = useState(false)
  const { save, button, result, clear } = useSave(rest, t)
  const facts = current || stored.data?.shop_facts
  const saved = Object.fromEntries(FACTS.map(key => [key, (facts?.[key] || []).join('\n')]))
  const value = form || saved
  const dirty = FACTS.some(key => value[key] !== saved[key])
  const count = FACTS.reduce((sum, key) => sum + textLines(saved[key]).length, 0)
  const note = !facts || stored.error ? '' : count ? t('setup.note_facts', { count }) : t('setup.note_empty')
  useEffect(() => { report('facts', { note, dirty }) }, [report, note, dirty])
  const title = h('h2', null, t('setup.facts_title'))
  if (!facts || stored.error) {
    return h('section', null, title,
      h('div', { className: 'bt-empty', role: stored.error ? 'alert' : 'status' }, stored.error || t('setup.loading')))
  }
  const set = (key, text) => { setForm(now => ({ ...(now || saved), [key]: text })); clear() }
  const submit = async () => {
    const r = await save('/setup/shop_facts/save', Object.fromEntries(FACTS.map(key => [key, textLines(value[key])])), t('setup.facts_saved'))
    if (r) { setCurrent(r.shop_facts); setForm(sent => (sent === form ? null : sent)) }
  }
  // Asks for the setup again, Shopify may have been connected since this page was opened.
  const suggest = async () => {
    setSearching(true); setSuggestion(null)
    try {
      const { shopify } = await rest('/setup')
      const ready = shopify?.domain && shopify.client_id && shopify.client_secret_saved
      const r = ready ? await rest('/setup/shop_facts/suggest', { method: 'POST', body: {} }) : { error: t('setup.suggest_needs_shop') }
      setSuggestion(r?.ok ? r : { error: r?.error || '?' })
    } catch (error) { setSuggestion({ error: error?.message || '?' }) } finally { setSearching(false) }
  }
  const addMethod = name => {
    const known = textLines(value.payment_methods)
    if (!known.some(x => x.toLowerCase() === name.toLowerCase())) set('payment_methods', [...known, name].join('\n'))
  }
  const area = (key, label, rows, wide) => h(Field, { label: t(label), wide },
    h('textarea', { className: 'bt-input', rows, 'data-facts': key, value: value[key], onChange: e => set(key, e.target.value) }))
  return h(Fragment, null,
    h('section', null, title,
      h('p', null, t('setup.facts_intro')),
      h('div', { className: 'bt-grid' },
        area('payment_methods', 'setup.payment_methods', 4),
        area('payment_methods_not_offered', 'setup.not_offered', 4),
        area('extra_facts', 'setup.extra_facts', 6, true)),
      suggestion && h('div', { className: 'bt-result', role: suggestion.error ? 'alert' : 'status' },
        h('p', null, suggestion.error || t('setup.suggest_intro', { count: suggestion.orders_checked })),
        !suggestion.error && (suggestion.gateways.length
          ? h('div', { className: 'bt-actions' }, suggestion.gateways.map(g =>
            h('button', { key: g.name, className: 'bt-button', type: 'button', onClick: () => addMethod(g.name) }, t('setup.suggest_add', { name: g.name, orders: g.orders }))))
          : h('p', null, t('setup.suggest_none')))),
      h('div', { className: 'bt-actions' },
        h('button', { className: 'bt-button', type: 'button', disabled: searching, onClick: suggest }, t(searching ? 'setup.testing' : 'setup.suggest')))),
    h(SaveBar, { dirty, result, t }, button(submit)))
}

function WritingView({ rest, t }) {
  const { data, error } = useReplies(rest)
  const [text, setText] = useState(null)
  const [saved, setSaved] = useState(null)
  const [selected, setSelected] = useState('general')
  const [facts, setFacts] = useState({}) // note and unsaved state of the shop facts
  const report = useCallback((_id, value) => setFacts(value), [])
  const { save, button, result, clear } = useSave(rest, t)
  if (!data) return h(LoadState, { error, t })
  const stored = saved ?? data.general
  const value = text ?? stored
  const dirty = value !== stored
  const submit = async () => {
    if (!await save('/replies/general/save', { general: value }, t('replies.saved'))) return
    setSaved(value)
    setText(current => (current === text ? null : current))
  }
  const groups = [{ title: t('tabs.writing'), rows: [
    { id: 'general', name: t('replies.general_title'), note: value.trim() || t('replies.no_rule'), dirty },
    { id: 'facts', name: t('setup.facts_title'), ...facts },
    { id: 'fixed', name: t('replies.fixed_title'), note: t('replies.fixed_note') }] }]
  return h(Panes, { groups, selected, onPick: setSelected, t },
    // Stays mounted, so nothing typed gets lost when another entry is opened.
    h(Pane, { key: 'facts', hidden: selected !== 'facts' }, h(FactsSection, { rest, t, report })),
    selected === 'general' &&
      h(Pane, { key: 'general' },
        h('section', null,
          h('h2', null, t('replies.general_title')),
          h('p', null, t('replies.general_intro')),
          h('div', { className: 'bt-grid' },
            h(Field, { label: t('replies.general_label'), wide: true },
              h('textarea', { className: 'bt-input', rows: 14, maxLength: 3000, value, onChange: e => { setText(e.target.value); clear() } }))),
          h('p', { className: 'bt-muted' }, t('replies.empty_hint'))),
        h(SaveBar, { dirty, result, t }, button(submit))),
    selected === 'fixed' &&
      h(Pane, { key: 'fixed' },
        h('section', null,
          h('h2', null, t('replies.fixed_title')),
          h('p', null, t('replies.fixed_hint')),
          h('pre', { className: 'bt-prompt', style: { maxHeight: 'none' } }, data.instructions),
          h('p', { className: 'bt-muted' }, t('replies.always_more')))))
}

const TOPICS = ['order_status', 'payment', 'return_exchange', 'damaged_wrong', 'size_fit', 'cancel_change', 'product_question', 'other', 'not_customer']
const topicName = (names, topic, t) => names?.[topic] || t(`categories.${topic}`)
const wordGroup = topic => (topic === 'not_customer' ? 'not_customer_senders' : topic)
const ruleKeys = topic => (topic === 'order_status' ? ORDER_RULES : topic === 'not_customer' ? [] : [topic])
let ruleCounter = 0

// What the form of one topic starts with.
function topicForm(data, topic, t) {
  const group = wordGroup(topic)
  return {
    name: topicName(data.topic_names, topic, t),
    rules: Object.fromEntries(ruleKeys(topic).map(key => [key, data.topic_rules[key] || ''])),
    days: { ship_days: data.order_deadlines.ship_days ?? '', transit_days: data.order_deadlines.transit_days ?? '' },
    words: (data.keywords[group] || []).join(', '),
    ignored: data.ignored_words[group] || []
  }
}

const ruleForm = rule => ({ ...rule, keywords: (rule.keywords || []).join(', ') })

// Loaded when opened: the general rules may have been changed in the other tab.
function AlwaysSent({ rest, t }) {
  const [open, setOpen] = useState(false)
  const state = useResource(rest, open ? '/replies' : '', 0)
  return h('details', { className: 'bt-privacy', style: { margin: 0 }, open, onToggle: e => { if (e.target === e.currentTarget) setOpen(e.currentTarget.open) } },
    h('summary', null, t('replies.always_title')),
    open && h('div', null,
      state.loading && h('p', { className: 'bt-muted', role: 'status' }, t('setup.loading')),
      state.error && h('p', { role: 'alert' }, t('replies.load_failed', { error: state.error })),
      state.data && !state.error && h('div', null,
        h('h3', null, t('replies.general_title')),
        h('pre', { className: 'bt-prompt' }, state.data.general || t('privacy.empty')),
        h('h3', null, t('replies.fixed_title')),
        h('p', { className: 'bt-muted' }, t('replies.fixed_hint')),
        h('pre', { className: 'bt-prompt' }, state.data.instructions),
        h('p', { className: 'bt-muted' }, t('replies.always_more')))))
}

function TopicDetail({ topic, value, builtin, change, t }) {
  const text = (key, label) => h(Field, { key, label, wide: true },
    h('textarea', { className: 'bt-input', rows: 4, maxLength: 2000, 'data-rule': key, value: value.rules[key], onChange: e => change({ rules: { ...value.rules, [key]: e.target.value } }) }))
  const days = key => h(Field, { key, label: t(`replies.${key}`) },
    h('input', { className: 'bt-input', inputMode: 'numeric', 'data-days': key, value: value.days[key], onChange: e => change({ days: { ...value.days, [key]: e.target.value.replace(/[^0-9]/g, '').slice(0, 3) } }) }))
  const senders = topic === 'not_customer'
  const toggle = id => change({ ignored: value.ignored.includes(id) ? value.ignored.filter(x => x !== id) : [...value.ignored, id] })
  return [
    h('section', { key: 'rule' },
      h('h2', null, t(senders ? 'replies.skipped_title' : 'replies.rule_title')),
      h('p', null, t(senders ? 'replies.skipped_intro' : topic === 'order_status' ? 'replies.order_intro' : topic === 'other' ? 'replies.other_intro' : 'replies.rule_intro')),
      senders
        ? h('ul', null, ['list_header', 'auto_submitted', 'precedence_bulk'].map(key => h('li', { key }, t(`privacy.reason_${key}`))))
        : h('div', { className: 'bt-grid' },
          topic === 'order_status' ? ORDER_RULES.map(key => text(key, t(`replies.rule_${key}`))) : text(topic, t('replies.custom_text')),
          topic === 'order_status' && ['ship_days', 'transit_days'].map(days)),
      topic === 'order_status' && h('p', { className: 'bt-muted' }, t('replies.days_hint')),
      !senders && h('p', { className: 'bt-muted' }, t('replies.empty_hint'))),
    topic !== 'other' && h('section', { key: 'words' },
      h('h2', null, t(senders ? 'replies.words_senders' : 'replies.words_title')),
      h('div', { className: 'bt-grid' },
        h(Field, { label: t(senders ? 'replies.senders_own' : 'replies.words_own'), wide: true },
          h('input', { className: 'bt-input', 'data-words': wordGroup(topic), value: value.words, onChange: e => change({ words: e.target.value }) }),
          h('span', { className: 'bt-muted' }, t(senders ? 'replies.words_senders_hint' : 'replies.words_hint')))),
      h('p', null, t(senders ? 'replies.senders_builtin' : 'replies.words_builtin', { count: builtin.length })),
      h('div', { className: 'bt-words' }, builtin.map(word => h('button', {
        key: word.id, type: 'button', className: 'bt-word', 'aria-pressed': !value.ignored.includes(word.id), onClick: () => toggle(word.id)
      }, word.text))),
      h('p', { className: 'bt-muted' }, t('replies.words_builtin_hint')))
  ]
}

function OwnRuleDetail({ value, change, t }) {
  return [
    h('section', { key: 'rule' },
      h('h2', null, t('replies.rule_title')),
      h('p', null, t('replies.custom_intro')),
      h('div', { className: 'bt-grid' },
        h(Field, { label: t('replies.custom_text'), wide: true },
          h('textarea', { className: 'bt-input', rows: 6, maxLength: 2000, 'data-custom-field': 'text', value: value.text, onChange: e => change({ text: e.target.value }) }))),
      h('label', { className: 'bt-check' },
        h('input', { type: 'checkbox', checked: value.enabled, onChange: e => change({ enabled: e.target.checked }) }), ' ', t('replies.custom_enabled'))),
    h('section', { key: 'words' },
      h('h2', null, t('replies.words_title')),
      h('div', { className: 'bt-grid' },
        h(Field, { label: t('replies.custom_keywords'), wide: true },
          h('input', { className: 'bt-input', 'data-custom-field': 'keywords', value: value.keywords, onChange: e => change({ keywords: e.target.value }) }),
          h('span', { className: 'bt-muted' }, t('replies.custom_keywords_hint')))))
  ]
}

// All rules in a list, the chosen one next to it. Unsaved changes stay with their rule when another one is opened.
function TopicsView({ rest, t }) {
  const { data: loaded, error } = useReplies(rest)
  const [saved, setSaved] = useState(null)
  const [edits, setEdits] = useState({})
  const [selected, setSelected] = useState('order_status')
  const [asking, setAsking] = useState(false)
  const { save, button, result, clear } = useSave(rest, t)
  const data = saved || loaded
  if (!data) return h(LoadState, { error, t })

  const stored = Object.fromEntries((data.custom_rules || []).map(rule => [`rule-${rule.id}`, ruleForm(rule)]))
  const ownIds = [...Object.keys(stored), ...Object.keys(edits).filter(id => id.startsWith('new-'))]
  const isTopic = TOPICS.includes(selected)
  const value = edits[selected] || (isTopic ? topicForm(data, selected, t) : stored[selected])
  const drop = id => setEdits(current => Object.fromEntries(Object.entries(current).filter(([key]) => key !== id)))
  const pick = id => { setSelected(id); setAsking(false); clear() }
  const change = part => { setEdits(current => ({ ...current, [selected]: { ...value, ...part } })); clear() }
  const add = () => {
    const id = `new-${++ruleCounter}`
    setEdits(current => ({ ...current, [id]: { name: '', keywords: '', text: '', enabled: true } }))
    pick(id)
  }
  // What was typed while saving stays as an unsaved change.
  const finish = (id, sent) => setEdits(current => (current[id] === sent ? Object.fromEntries(Object.entries(current).filter(([key]) => key !== id)) : current))
  const submit = async () => {
    const id = selected
    const sent = edits[id]
    if (isTopic) {
      const name = value.name.trim() === t(`categories.${id}`) ? '' : value.name
      const r = await save('/replies/topic/save', { topic: id, ...value, name }, t('replies.saved'))
      if (r) { setSaved(r); finish(id, sent) }
      return
    }
    const rules = ownIds.filter(key => stored[key] || key === id).map(key => (key === id ? value : stored[key]))
    const r = await save('/replies/custom/save', { custom_rules: rules }, t('replies.saved'))
    if (!r) return
    setSaved({ ...data, custom_rules: r.custom_rules })
    if (stored[id]) finish(id, sent)
    else {
      drop(id)
      setSelected(current => (current === id ? `rule-${r.custom_rules[r.custom_rules.length - 1].id}` : current))
    }
  }
  const remove = async () => {
    const id = selected
    if (stored[id]) {
      const r = await save('/replies/custom/save', { custom_rules: Object.keys(stored).filter(key => key !== id).map(key => stored[key]) }, t('replies.custom_deleted'))
      if (!r) return
      setSaved({ ...data, custom_rules: r.custom_rules })
    }
    drop(id)
    setAsking(false)
    setSelected('order_status')
  }

  const row = (id, form, note) => ({ id, name: form.name || t('replies.custom_unnamed'), note, dirty: !!edits[id] })
  const topicRow = id => {
    const form = edits[id] || topicForm(data, id, t)
    const rule = ruleKeys(id).map(key => form.rules[key]).find(text => text.trim())
    return row(id, { ...form, name: form.name.trim() || t(`categories.${id}`) }, id === 'not_customer' ? t('replies.skipped_title') : rule || t('replies.no_rule'))
  }
  const ownRow = id => {
    const form = edits[id] || stored[id]
    return row(id, form, form.enabled ? form.text || t('replies.no_rule') : t('replies.rule_off'))
  }
  const detail = { value, change, t }
  const groups = [
    { title: t('replies.topics_title'), rows: TOPICS.map(topicRow) },
    { title: t('replies.custom_title'), rows: ownIds.map(ownRow), empty: t('replies.custom_none') }
  ]
  const footer = h('button', { className: 'bt-button', type: 'button', style: { flex: 1 }, onClick: add }, t('replies.custom_add'))
  return h(Panes, { groups, selected, onPick: pick, footer, t },
    h(Pane, { key: selected },
      h('section', null,
        h('div', { className: 'bt-grid', style: { marginTop: 0 } },
          h(Field, { label: t('replies.custom_name'), wide: true },
            h('input', { className: 'bt-input', maxLength: 60, 'data-name': true, value: value.name, placeholder: isTopic ? t(`categories.${selected}`) : '', onChange: e => change({ name: e.target.value }) }),
            isTopic && h('span', { className: 'bt-muted' }, t('replies.name_hint'))))),
      isTopic
        ? h(TopicDetail, { ...detail, topic: selected, builtin: data.builtin_words[wordGroup(selected)] || [] })
        : h(OwnRuleDetail, detail),
      selected !== 'not_customer' && h(AlwaysSent, { rest, t }),
      h(SaveBar, { dirty: !!edits[selected], result, t },
        !isTopic && (asking
          ? h(Fragment, null,
            h('span', { role: 'alert' }, t('replies.custom_delete_ask')),
            h('button', { className: 'bt-button', type: 'button', onClick: () => setAsking(false) }, t('card.cancel')),
            h('button', { className: 'bt-button', type: 'button', onClick: remove }, t('drafts.delete')))
          : h('button', { className: 'bt-button', type: 'button', onClick: () => { clear(); if (stored[selected]) setAsking(true); else remove() } }, t('replies.custom_delete'))),
        !asking && button(submit))))
}

function SignatureView({ rest, t }) {
  const { data, error } = useReplies(rest)
  const [form, setForm] = useState(null)
  const { save, button, result, clear } = useSave(rest, t)
  const [formError, setFormError] = useState('')
  const [fetching, setFetching] = useState(false)
  const [fetched, setFetched] = useState(false)
  const [saved, setSaved] = useState(null)
  const [selected, setSelected] = useState('text')
  const fileInput = useRef(null)
  if (!data) return h(LoadState, { error, t })
  // `logo` is what is shown, `logoChanged` decides whether it is sent (missing = keep the stored one).
  const stored = saved || { enabled: data.signature.enabled, text: data.signature.text, width: String(data.signature.logo_width), logo: data.signature.logo, logoChanged: false,
    logoUrl: data.signature.logo_url || '', address: data.signature.logo_url || data.signature.shop_url || '' }
  const value = form || stored
  // While a number is being typed it may be out of range.
  const shownWidth = Math.min(LOGO_WIDTH[1], Math.max(LOGO_WIDTH[0], Number(value.width) || 160))
  const set = change => { setForm({ ...value, ...change }); setFormError(''); setFetched(false); clear() }
  const fetchLogo = async () => {
    if (fetching) return
    setFetching(true); setFetched(false); setFormError(''); clear()
    try {
      const r = await rest('/replies/signature/fetch_logo', { method: 'POST', body: { url: value.address } })
      if (!r?.ok) throw new Error(r?.error || '?')
      setForm(current => ({ ...(current || value), logo: r.logo, logoUrl: r.logo_url, address: r.logo_url, logoChanged: true }))
      setFetched(true)
    } catch (e) {
      setFormError(e?.message || '?')
    } finally {
      setFetching(false)
    }
  }
  const pickLogo = event => {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) return
    setFormError('')
    if (!['image/png', 'image/jpeg'].includes(file.type)) { setFormError(t('signature.logo_type')); return }
    if (file.size > LOGO_MAX_BYTES) { setFormError(t('signature.logo_size')); return }
    const reader = new FileReader()
    // Functional update: the text may have changed while the file was being read.
    reader.onload = () => { setForm(current => ({ ...(current || value), logo: String(reader.result), logoUrl: '', logoChanged: true })); setFetched(false); clear() }
    reader.onerror = () => setFormError(t('signature.logo_read'))
    reader.readAsDataURL(file)
  }
  const submit = async () => {
    const width = Number(value.width)
    setFormError('')
    if (value.enabled && !value.text.trim()) { clear(); setFormError(t('signature.text_needed')); return }
    if (!(width >= LOGO_WIDTH[0] && width <= LOGO_WIDTH[1])) { clear(); setFormError(t('signature.width_range')); return }
    const body = { enabled: value.enabled, text: value.text, logo_width: value.width, logo_url: value.logoUrl }
    if (value.logoChanged) body.logo = value.logo
    const r = await save('/replies/signature/save', body, t(value.enabled ? 'signature.saved_on' : 'signature.saved_off'))
    if (!r) return
    setSaved({ ...value, logoChanged: false })
    setForm(current => (current === form ? null : current))
    setFetched(false)
  }
  const textDirty = value.enabled !== stored.enabled || value.text !== stored.text
  const logoDirty = value.logoChanged || value.width !== stored.width || value.logoUrl !== stored.logoUrl
  const groups = [{ title: t('signature.title'), rows: [
    { id: 'text', name: t('signature.text'), note: value.enabled ? value.text : t('setup.note_off'), dirty: textDirty },
    { id: 'logo', name: t('signature.logo'), note: value.logo ? t('signature.logo_note', { width: value.width }) : t('signature.logo_none'), dirty: logoDirty }] }]
  return h(Panes, { groups, selected, onPick: setSelected, t },
    h(Pane, { key: selected },
      selected === 'text'
        ? h('section', null,
          h('h2', null, t('signature.text')),
          h('p', null, t('signature.intro')),
          h('label', { className: 'bt-check' },
            h('input', { type: 'checkbox', checked: value.enabled, onChange: e => set({ enabled: e.target.checked }) }), ' ', t('signature.enabled')),
          h('div', { className: 'bt-grid' },
            h(Field, { label: t('signature.text'), wide: true },
              h('textarea', { className: 'bt-input', rows: 7, maxLength: 2000, value: value.text, onChange: e => set({ text: e.target.value }) }))))
        : h('section', null,
          h('h2', null, t('signature.logo')),
          h('input', { ref: fileInput, type: 'file', accept: 'image/png,image/jpeg', style: { display: 'none' }, onChange: pickLogo }),
          h('div', { className: 'bt-actions' },
            h('button', { className: 'bt-button', type: 'button', onClick: () => fileInput.current?.click() }, t(value.logo ? 'signature.logo_replace' : 'signature.logo_choose')),
            value.logo && h('button', { className: 'bt-button', type: 'button', onClick: () => set({ logo: null, logoUrl: '', logoChanged: true }) }, t('signature.logo_remove'))),
          h('p', { className: 'bt-muted' }, t('signature.logo_hint')),
          value.logo && h('div', { className: 'bt-size' },
            h('span', { id: 'bt-size-label' }, t('signature.width')),
            h('input', { type: 'range', min: LOGO_WIDTH[0], max: LOGO_WIDTH[1], step: 5, 'aria-labelledby': 'bt-size-label', value: shownWidth, onChange: e => set({ width: e.target.value }) }),
            h('input', { className: 'bt-input', inputMode: 'numeric', 'aria-labelledby': 'bt-size-label', value: value.width, onChange: e => set({ width: e.target.value.replace(/[^0-9]/g, '').slice(0, 3) }) }),
            h('span', null, t('signature.pixels'))),
          h('div', { className: 'bt-grid' },
            h(Field, { label: t('signature.logo_url'), wide: true },
              h('input', { className: 'bt-input', 'data-logo-url': true, value: value.address, onChange: e => set({ address: e.target.value }) }))),
          h('div', { className: 'bt-actions' },
            h('button', { className: 'bt-button', type: 'button', disabled: fetching || !value.address.trim(), onClick: fetchLogo },
              t(fetching ? 'signature.logo_loading' : value.logoUrl && value.address === value.logoUrl ? 'signature.logo_reload' : 'signature.logo_fetch'))),
          fetched && h('div', { className: 'bt-result', role: 'status' }, t('signature.logo_fetched')),
          h('p', { className: 'bt-muted' }, t('signature.logo_url_hint'))),
      h('section', null,
        h('h2', null, t('signature.preview')),
        h('p', null, t(value.enabled ? 'signature.preview_intro' : 'signature.preview_off')),
        h(SignatureBlock, { signature: { enabled: true, text: value.text, logo: value.logo, logo_width: shownWidth }, before: t('signature.preview_mail'), realSize: true, t })),
      h(SaveBar, { dirty: textDirty || logoDirty, result: formError ? { ok: false, lines: [formError] } : result, t }, button(submit))))
}

// ------------------------------------------------------------------------------- drafts

const DRAFT_FILTERS = { open: ['draft', 'sending'], sent: ['sent'], discarded: ['discarded'] }
const LOG_REASONS = { newsletter_or_system: 'drafts.reason_newsletter_or_system', own_address: 'drafts.reason_own_address' }
const LOG_OUTCOMES = { drafted: 'drafts.outcome_drafted', exists: 'drafts.outcome_exists', skipped: 'drafts.outcome_skipped', failed: 'drafts.outcome_failed' }

// "View" in the app's message sets the target; the page picks it up, open or not.
const jump = { target: null, listener: null }

function openDraft(id, status) {
  jump.target = { id: id || '', status }
  host.navigate('/brieftaube')
  jump.listener?.()
}

function OriginalMail({ id, source, rest, t }) {
  const path = source?.uid ? `/draft/${id}/original` : ''
  const mail = useResource(rest, path, 0)
  if (!path) return null
  return h('section', { className: 'bt-reply-preview' },
    h('div', { className: 'bt-section-title', style: { paddingLeft: 0 } }, t('drafts.original')),
    mail.loading && h('div', { className: 'bt-muted' }, t('mailbox.loading_mail')),
    mail.error && h('div', { className: 'bt-muted', role: 'alert' }, t('drafts.original_missing', { error: mail.error })),
    mail.data && !mail.error && h('div', null,
      h('div', { className: 'bt-muted' }, `${mail.data.from_name || ''} <${mail.data.from_addr || ''}>`),
      h('div', { className: 'bt-date' }, dateLabel(mail.data.date)),
      h('p', null, mail.data.subject || t('mailbox.no_subject')),
      h('pre', null, mail.data.text),
      h(Photos, { mail: mail.data, path: n => `${path}/image/${n}`, rest, t })))
}

function AutomationStatus({ auto, t, busy, onRun, onSetup }) {
  if (!auto) return null
  const run = auto.last_run
  const lines = []
  if (!auto.enabled) lines.push(t('drafts.off'))
  else if (!auto.job_active) lines.push(t('drafts.job_missing'))
  else {
    lines.push([t('drafts.on', { minutes: auto.minutes }), auto.running ? t('drafts.running') : auto.next_run_at && t('drafts.next', { time: dateLabel(auto.next_run_at) })].filter(Boolean).join(' '))
    lines.push(run ? `${t('drafts.last', { time: dateLabel(run.finished_at || run.started_at) })} · ${t('drafts.last_counts', { drafted: run.drafted, skipped: run.skipped, failed: run.failed })}` : t('drafts.never'))
    if (run?.waiting > 0) lines.push(t('drafts.waiting', { count: run.waiting }))
  }
  const active = auto.enabled && auto.job_active
  return h('div', { className: 'bt-banner bt-status' },
    h('div', null,
      lines.map((line, i) => h('div', { key: i, className: 'bt-muted' }, line)),
      active && run?.error && h('div', { role: 'alert' }, t('drafts.last_error', { error: run.error }))),
    active
      ? h('button', { className: 'bt-button', disabled: busy || auto.running, onClick: () => onRun() }, t('drafts.run'))
      : h('button', { className: 'bt-button', onClick: onSetup }, t('drafts.open_setup')))
}

function DraftsView({ rest, t, active, onSetup, target, automation }) {
  const [rows, setRows] = useState(null)
  const [names, setNames] = useState(null)
  const { data: auto, load: loadAuto, show: showAuto } = automation
  const [error, setError] = useState('')
  const [filter, setFilter] = useState('open')
  const [selected, setSelected] = useState('')
  const [source, setSource] = useState(null)
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const [asking, setAsking] = useState(null) // ids waiting for "Delete for good"

  // Keeps the old list while loading and never touches the open card, so edits survive.
  const load = useCallback(async () => {
    try {
      const [list] = await Promise.all([rest('/drafts'), loadAuto()])
      if (list?.ok) { setRows(list.drafts); setNames(list.topic_names) }
      setError(list?.ok ? '' : (list?.error || '?'))
    } catch (e) {
      setError(e?.message || '?')
    }
  }, [rest, loadAuto])
  useEffect(() => {
    if (!active) return
    load()
    const timer = setInterval(load, 20000)
    return () => clearInterval(timer)
  }, [active, load])
  useEffect(() => {
    if (!target) return
    setFilter(target.status === 'sent' ? 'sent' : 'open')
    if (target.id) { setSelected(target.id); setSource(null) }
  }, [target])

  const status = useRef('')
  const onDraft = useCallback(draft => {
    setSource(current => (current?.uid === draft.source?.uid && current?.folder === draft.source?.folder ? current : draft.source || null))
    const state = `${draft.id}/${draft.status}/${draft.updated_at}/${draft.rewriting}`
    if (draft.status !== 'discarded') setFilter(current => (current === 'discarded' ? 'open' : current)) // written again
    if (status.current !== state) { status.current = state; load() }
  }, [load])

  const run = async entry => {
    setBusy(true); setNotice('')
    try {
      const r = await rest('/automation/run', { method: 'POST', body: entry ? { uid: entry.uid, folder: entry.folder } : {} })
      if (r?.ok) showAuto(r)
      setNotice(r?.ok ? t('drafts.run_started') : automationError(r?.error, t))
    } catch (e) {
      setNotice(automationError(e?.message, t))
    } finally {
      setBusy(false)
    }
  }

  const remove = async ids => {
    setBusy(true); setNotice('')
    try {
      const r = await rest('/drafts/delete', { method: 'POST', body: { ids } })
      if (!r?.ok) throw new Error(r?.error || '?')
      if (r.deleted.includes(selected)) { setSelected(''); setSource(null) }
      setNotice([t(r.deleted.length === 1 ? 'drafts.deleted_one' : 'drafts.deleted_many', { count: r.deleted.length }), r.kept.length ? t('drafts.delete_kept') : ''].filter(Boolean).join(' '))
    } catch (e) {
      setNotice(e?.message || '?')
    } finally {
      setAsking(null)
      setBusy(false)
      load()
    }
  }

  const list = (rows || []).filter(d => DRAFT_FILTERS[filter]?.includes(d.status))
  const count = key => (rows || []).filter(d => DRAFT_FILTERS[key].includes(d.status)).length
  const log = auto?.log || []
  return h('div', { className: 'bt-drafts', hidden: !active },
    h(AutomationStatus, { auto, t, busy, onRun: run, onSetup }),
    error && h('div', { className: 'bt-banner', role: 'alert' }, error),
    notice && h('div', { className: 'bt-banner', role: 'status' }, notice),
    h('div', { className: 'bt-layout' },
      h('section', { className: 'bt-list' },
        h('div', { className: 'bt-filters' },
          ['open', 'sent', 'discarded', 'log'].map(key => h('button', { key, className: 'bt-tab', 'data-active': filter === key, onClick: () => { setFilter(key); setAsking(null) } },
            key === 'open' && rows ? `${t('drafts.open')} (${count('open')})` : t(`drafts.${key}`)))),
        filter !== 'log' && list.length > 0 && h('div', { className: 'bt-delete' },
          asking
            ? [
              h('span', { key: 'ask', role: 'alert' }, t(asking.length === 1 ? 'drafts.delete_ask_one' : 'drafts.delete_ask_many', { count: asking.length })),
              h('button', { key: 'no', className: 'bt-button', disabled: busy, onClick: () => setAsking(null) }, t('card.cancel')),
              h('button', { key: 'yes', className: 'bt-button bt-primary', disabled: busy, onClick: () => remove(asking) }, t('drafts.delete'))
            ]
            : h('button', { className: 'bt-button', disabled: busy, onClick: () => setAsking(list.map(d => d.id)) }, t('drafts.delete_all', { count: list.length }))),
        h('div', { className: 'bt-scroll' },
          !rows && !error && h('div', { className: 'bt-empty' }, t('setup.loading')),
          filter !== 'log' && rows && list.length === 0 && h('div', { className: 'bt-empty' }, t(`drafts.empty_${filter}`)),
          filter !== 'log' && list.map(d => h('div', { key: d.id, className: 'bt-mail', 'data-active': selected === d.id },
            h('button', { className: 'bt-mail-main', 'data-draft': d.id, onClick: () => { if (d.id !== selected) { setSelected(d.id); setSource(null) } } },
              h('div', { className: 'bt-mail-top' }, h('span', null, d.to)),
              h('div', { className: 'bt-subject' }, d.subject || t('mailbox.no_subject')),
              h('div', { className: 'bt-date' }, dateLabel(d.sent_at || d.created_at)),
              h('div', { className: 'bt-tags' },
                d.category && h('span', { className: 'bt-count' }, topicName(names, d.category, t)),
                d.test && h('span', { className: 'bt-count', style: { color: 'var(--ui-accent-secondary)' } }, t('card.test')),
                d.rewriting && h('span', { className: 'bt-count' }, t('card.rewriting_short')),
                d.auto && h('span', { className: 'bt-count' }, t('drafts.auto')),
                d.status === 'draft' && d.needs_check && h('span', { className: 'bt-count', style: { color: 'var(--ui-accent-secondary)' } }, t('drafts.check')))),
            h('button', {
              className: 'bt-mail-delete', type: 'button', title: t('drafts.delete'), 'aria-label': t('drafts.delete_label', { to: d.to }),
              disabled: busy || (d.status === 'sending'), onClick: () => setAsking([d.id])
            }, h('span', { className: 'codicon codicon-trash', 'aria-hidden': true })))),
          filter === 'log' && log.length === 0 && h('div', { className: 'bt-empty' }, t('drafts.empty_log')),
          filter === 'log' && log.map(entry => h('div', { key: `${entry.folder}/${entry.uid}`, className: 'bt-log' },
            h('div', { className: 'bt-mail-top' }, h('span', null, entry.from), h('span', { className: 'bt-count' }, t(LOG_OUTCOMES[entry.outcome] || 'drafts.outcome_failed'))),
            h('div', { className: 'bt-subject' }, entry.subject),
            entry.reason && h('div', { className: 'bt-muted' }, LOG_REASONS[entry.reason] ? t(LOG_REASONS[entry.reason]) : entry.reason),
            h('div', { className: 'bt-date' }, dateLabel(entry.at)),
            ['skipped', 'failed'].includes(entry.outcome) && h('div', { className: 'bt-actions' },
              (auto?.requested || []).includes(entry.uid)
                ? h('span', { className: 'bt-muted' }, t('drafts.requested'))
                : h('button', { className: 'bt-button', disabled: busy, onClick: () => run(entry) }, t('drafts.write_anyway'))))))),
      h('main', { className: 'bt-detail' },
        selected
          ? h('div', { className: 'bt-review' },
            h(DraftCard, { key: selected, id: selected, rest, onDraft }),
            source && h(OriginalMail, { key: `original/${selected}`, id: selected, source, rest, t }))
          : h('div', { className: 'bt-empty' }, t('drafts.select')))))
}

// ---------------------------------------------------------------------------- customers

const CASE_TOPICS = ['order_status', 'payment', 'return_exchange', 'damaged_wrong', 'size_fit', 'cancel_change', 'product_question', 'other']
const CASE_STATUSES = ['open', 'waiting', 'done']
const CUSTOMER_FILTERS = {
  open: c => c.status === 'open',
  complaint: c => c.topics.includes('damaged_wrong'),
  many: c => c.received > 1,
  all: () => true
}
const dayLabel = value => { const date = new Date(value); return Number.isNaN(date.getTime()) ? '' : date.toLocaleDateString() }
const mailCount = (count, t) => (count === 1 ? t('customers.mails_one') : t('customers.mails_many', { count }))

function CustomerCase({ value, names, onSave, t }) {
  const [edits, setEdits] = useState({})
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState(null)
  const form = { ...value, ...edits }
  const dirty = Object.keys(edits).some(key => edits[key] !== value[key])
  const set = (key, text) => { setEdits(now => ({ ...now, [key]: text })); setResult(null) }
  const submit = async () => {
    setBusy(true); setResult(null)
    const error = await onSave({ case: value.id, ...edits })
    if (!error) setEdits(now => (now === edits ? {} : now)) // what was typed meanwhile stays
    setResult(error ? { ok: false, lines: [error] } : { ok: true, lines: [t('customers.saved')] })
    setBusy(false)
  }
  return h('div', { className: 'bt-case', 'data-case': value.id },
    h('div', { className: 'bt-muted' }, [mailCount(value.mails, t), t('customers.case_dates', { first: dayLabel(value.first_at), last: dayLabel(value.last_at) }), value.orders.join(', ')].filter(Boolean).join(' · ')),
    h('div', { className: 'bt-grid' },
      h(Field, { label: t('customers.topic') }, h('select', { className: 'bt-input', 'data-field': 'topic', value: form.topic, onChange: e => set('topic', e.target.value) },
        CASE_TOPICS.map(key => h('option', { key, value: key }, topicName(names, key, t))))),
      h(Field, { label: t('customers.status') }, h('select', { className: 'bt-input', 'data-field': 'status', value: form.status, onChange: e => set('status', e.target.value) },
        CASE_STATUSES.map(key => h('option', { key, value: key }, t(`customers.status_${key}`))))),
      h(Field, { label: t('customers.outcome'), wide: true }, h('input', { className: 'bt-input', 'data-field': 'outcome', maxLength: 300, placeholder: t('customers.outcome_example'), value: form.outcome, onChange: e => set('outcome', e.target.value) })),
      h(Field, { label: t('customers.note'), wide: true }, h('textarea', { className: 'bt-input', 'data-field': 'note', style: { minHeight: 60 }, rows: 2, maxLength: 2000, value: form.note, onChange: e => set('note', e.target.value) }),
        h('span', { className: 'bt-muted' }, t('customers.note_hint')))),
    (dirty || busy) && h('div', { className: 'bt-actions' }, h('button', { type: 'button', className: 'bt-button bt-primary', disabled: busy, onClick: submit }, t(busy ? 'setup.saving' : 'setup.save'))),
    h(Result, { result }))
}

function CustomerOrders({ id, refresh, rest, t }) {
  const { loading, error, data } = useResource(rest, `/contacts/${id}/orders`, refresh)
  const line = o => {
    const parcel = (o.fulfillments || []).flatMap(f => f.tracking || []).find(x => x.number)
    const delivered = (o.fulfillments || []).map(f => f.delivered_at).filter(Boolean).pop()
    return h('div', { key: o.name, className: 'bt-order', 'data-order': o.name },
      h('div', null, h('strong', null, o.name), ' · ', t(`customers.stage_${o.stage}`), o.late && h('span', { className: 'bt-strong' }, ` · ${t('customers.late')}`)),
      h('div', { className: 'bt-muted' }, [t('customers.ordered', { date: dayLabel(o.created_at) }), delivered && t('customers.delivered', { date: dayLabel(delivered) }),
        o.total && `${o.total.amount} ${o.total.currency}`, parcel && t('customers.tracking', { number: parcel.number })].filter(Boolean).join(' · ')),
      (o.line_items || []).map((item, i) => h('div', { key: i }, `${item.quantity} × ${[item.title, item.variant].filter(Boolean).join(', ')}`)))
  }
  return h('section', { 'data-section': 'orders' },
    h('h2', null, t('customers.orders')),
    loading && h('p', { role: 'status' }, t('customers.orders_loading')),
    error && h('p', { role: 'alert' }, t('customers.load_failed', { error })),
    data && !error && h('div', null,
      !data.available ? h('p', null, t('customers.orders_off')) : data.orders.length === 0 && h('p', null, t('customers.orders_none')),
      data.orders.map(line),
      data.withheld.length > 0 && h('p', null, t('customers.orders_withheld', { numbers: data.withheld.join(', ') })),
      data.recent_only && h('p', { className: 'bt-muted' }, t('customers.orders_recent'))))
}

function CustomerHistory({ id, refresh, rest, t }) {
  const { loading, error, data } = useResource(rest, `/contacts/${id}/mails`, refresh)
  return h('section', { 'data-section': 'history' },
    h('h2', null, t('customers.history')),
    loading && h('p', { role: 'status' }, t('customers.history_loading')),
    error && h('p', { role: 'alert' }, t('customers.load_failed', { error })),
    data && !error && h('div', null,
      data.older > 0 && h('p', { className: 'bt-muted' }, t('customers.history_older', { count: data.older })),
      data.mails.map((m, i) => h('div', { key: i, className: 'bt-talk', 'data-from': m.dir },
        h('div', { className: 'bt-mail-top' }, h('strong', null, t(m.dir === 'in' ? 'customers.from_customer' : 'customers.from_shop')), h('span', { className: 'bt-muted' }, dateLabel(m.at))),
        m.missing
          ? h('p', { className: 'bt-muted' }, t('customers.missing'))
          : h('div', null,
            h('div', { className: 'bt-muted' }, m.subject || t('mailbox.no_subject')),
            h('pre', null, m.text),
            fileNames(m) && h('div', { className: 'bt-muted', style: { marginTop: 6 } }, t('mailbox.attachments', { list: fileNames(m) })),
            m.dir === 'in' && h(Photos, { mail: m, path: n => `/contacts/${id}/mails/${m.id}/image/${n}`, rest, t }))))))
}

function CustomerFile({ id, version, rest, t, onChanged, onDeleted }) {
  const [state, setState] = useState({ contact: null, names: null, error: '' })
  const [busy, setBusy] = useState(false)
  const [asking, setAsking] = useState(false)
  const [notice, setNotice] = useState('')
  const show = r => setState({ contact: r.contact, names: r.topic_names, error: '' })
  useEffect(() => {
    let active = true
    rest(`/contacts/${id}`).then(r => { if (active) { if (r?.ok) show(r); else setState(now => ({ ...now, error: r?.error || '?' })) } })
      .catch(e => { if (active) setState(now => ({ ...now, error: e?.message || '?' })) })
    return () => { active = false }
  }, [id, version, rest])
  // Returns what went wrong, or nothing.
  const save = async body => {
    try {
      const r = await rest(`/contacts/${id}/save`, { method: 'POST', body })
      if (!r?.ok) return r?.error || '?'
      show(r); onChanged()
      return ''
    } catch (e) { return e?.message || '?' }
  }
  const remove = async () => {
    setBusy(true)
    try {
      const r = await rest(`/contacts/${id}/delete`, { method: 'POST', body: {} })
      if (!r?.ok) throw new Error(r?.error || '?')
      onDeleted()
    } catch (e) { setNotice(e?.message || '?'); setBusy(false); setAsking(false) }
  }
  const { contact, names, error } = state
  if (!contact) return h('div', { className: 'bt-empty', role: error ? 'alert' : 'status' }, error ? t('customers.load_failed', { error }) : t('setup.loading'))
  // A new mail changes the time of the last one: then orders and history are loaded again.
  const refresh = `${contact.last_at}/${contact.received}`
  return h('div', { className: 'bt-setup' },
    h('section', null,
      h('div', { className: 'bt-person' },
        h('div', null, h('h2', null, contact.name || contact.address), h('div', { className: 'bt-muted' }, [contact.name && contact.address, mailCount(contact.received, t)].filter(Boolean).join(' · ')))),
      (notice || error) && h('div', { className: 'bt-result', 'data-ok': false, role: 'alert' }, notice || error)),
    h('section', { 'data-section': 'cases' }, h('h2', null, t('customers.cases')),
      contact.case_list.map(c => h(CustomerCase, { key: c.id, value: c, names, onSave: save, t }))),
    h(CustomerOrders, { id, refresh, rest, t }),
    h(CustomerHistory, { id, refresh, rest, t }),
    h('div', { className: 'bt-actions', style: { alignItems: 'center' } }, asking
      ? h(Fragment, null, h('span', { role: 'alert' }, t('customers.delete_ask')),
        h('button', { type: 'button', className: 'bt-button', disabled: busy, onClick: () => setAsking(false) }, t('card.cancel')),
        h('button', { type: 'button', className: 'bt-button bt-primary', disabled: busy, onClick: remove }, t('drafts.delete')))
      : h('button', { type: 'button', className: 'bt-button', onClick: () => setAsking(true) }, t('customers.delete'))))
}

function CustomersView({ rest, t, active }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [filter, setFilter] = useState('open')
  const [search, setSearch] = useState('')
  const [selected, setSelected] = useState('')
  const [asking, setAsking] = useState(false)
  const [version, setVersion] = useState(0) // counts finished runs, the open file is loaded again then
  const reading = useRef(false)
  const ask = useCallback(async (path, options) => {
    try {
      const r = await rest(path, options)
      if (!r?.ok) throw new Error(r?.error || '?')
      if (reading.current && !r.running) setVersion(v => v + 1)
      reading.current = r.running
      setData(r); setError('')
      return r
    } catch (e) {
      setError(e?.message || '?')
      return null
    }
  }, [rest])
  const sync = useCallback(start => ask('/contacts/sync', { method: 'POST', body: { start } }), [ask])
  // Opening the tab reads new mails, but only if the list has been started.
  useEffect(() => { if (active) ask('/contacts').then(r => { if (r?.started && !r.running) sync(false) }) }, [active, ask, sync])
  useEffect(() => {
    if (!active || !data?.running) return
    const timer = setTimeout(() => ask('/contacts').then(r => { if (!r) setData(now => ({ ...now })) }), 2000)
    return () => clearTimeout(timer)
  }, [active, data, ask])
  const removeAll = async () => {
    setAsking(false)
    if (await ask('/contacts/delete_all', { method: 'POST', body: {} })) setSelected('')
  }

  if (!data?.started) {
    return h('div', { className: 'bt-editor', hidden: !active }, h(Pane, null,
      error && h('div', { className: 'bt-card-warning', role: 'alert' }, error),
      !data && !error && h('div', { className: 'bt-empty', role: 'status' }, t('setup.loading')),
      data && h('section', { 'data-section': 'start' },
        h('h2', null, t('customers.start_title')),
        ['start_intro', 'start_stored', 'start_deleted'].map(key => h('p', { key }, t(`customers.${key}`))),
        h('div', { className: 'bt-actions' }, h('button', { type: 'button', className: 'bt-button bt-primary', onClick: () => sync(true) }, t('customers.start'))))))
  }
  const people = data.contacts
  const wanted = search.trim().toLowerCase()
  const count = key => people.filter(CUSTOMER_FILTERS[key]).length
  // A search looks everywhere, whatever filter is chosen.
  const list = people.filter(c => (wanted ? `${c.name}\n${c.address}`.toLowerCase().includes(wanted) : CUSTOMER_FILTERS[filter](c)))
  return h('div', { className: 'bt-drafts', hidden: !active },
    h('div', { className: 'bt-banner bt-status' },
      h('div', { className: 'bt-muted', role: 'status' }, data.running ? t('customers.running') : data.last ? t('customers.last', { time: dateLabel(data.last.at) }) : ''),
      h('button', { type: 'button', className: 'bt-button', disabled: data.running, onClick: () => sync(false) }, t('customers.refresh'))),
    (error || data.last?.error) && h('div', { className: 'bt-banner', role: 'alert' }, error || t('customers.last_error', { error: data.last.error })),
    notice && h('div', { className: 'bt-banner', role: 'status' }, notice),
    h('div', { className: 'bt-layout' },
      h('section', { className: 'bt-list' },
        h('div', { className: 'bt-search' }, h('input', { className: 'bt-input', type: 'search', placeholder: t('customers.search'), 'aria-label': t('customers.search'), value: search, onChange: e => setSearch(e.target.value) })),
        h('div', { className: 'bt-filters' }, Object.keys(CUSTOMER_FILTERS).map(key =>
          h('button', { key, type: 'button', className: 'bt-tab', 'data-filter': key, 'data-active': !wanted && filter === key, onClick: () => { setFilter(key); setSearch('') } }, `${t(`customers.filter_${key}`)} (${count(key)})`))),
        h('div', { className: 'bt-scroll' },
          list.length === 0 && h('div', { className: 'bt-empty' }, t(data.running ? 'customers.running' : 'customers.empty')),
          list.map(c => h('div', { key: c.id, className: 'bt-mail', 'data-active': selected === c.id },
            h('button', { type: 'button', className: 'bt-mail-main', 'data-contact': c.id, onClick: () => { setSelected(c.id); setNotice('') } },
              h('div', { className: 'bt-mail-top' }, h('span', null, c.name || c.address), h('span', { className: 'bt-count' }, mailCount(c.received, t))),
              h('div', { className: 'bt-subject' }, topicName(data.topic_names, c.topic, t)),
              h('div', { className: 'bt-date' }, dateLabel(c.last_at)),
              h('div', { className: 'bt-tags' }, h('span', { className: `bt-count${c.status === 'open' ? ' bt-strong' : ''}` }, t(`customers.status_${c.status}`)),
                c.test && h('span', { className: 'bt-count' }, t('card.test')),
                c.cases > 1 && h('span', { className: 'bt-count' }, t('customers.cases_many', { count: c.cases }))))))),
        h('div', { className: 'bt-delete', style: { borderTop: '1px solid var(--ui-stroke-secondary)', borderBottom: 0 } }, asking
          ? h(Fragment, null, h('span', { role: 'alert' }, t('customers.delete_all_ask')),
            h('button', { type: 'button', className: 'bt-button', onClick: () => setAsking(false) }, t('card.cancel')),
            h('button', { type: 'button', className: 'bt-button bt-primary', onClick: removeAll }, t('drafts.delete')))
          : h('button', { type: 'button', className: 'bt-button', disabled: data.running, onClick: () => setAsking(true) }, t('customers.delete_all')))),
      h('main', { className: 'bt-detail' }, selected
        ? h(CustomerFile, { key: selected, id: selected, version, rest, t, onChanged: () => ask('/contacts'), onDeleted: () => { setSelected(''); setNotice(t('customers.deleted')); ask('/contacts') } })
        : h('div', { className: 'bt-empty' }, t('customers.select')))))
}

const EDITORS = { writing: WritingView, topics: TopicsView, signature: SignatureView, setup: SetupView }

function BrieftaubePage({ rest, os }) {
  const t = useT()
  const [tab, setTab] = useState('mailbox')
  // The settings tabs stay mounted once opened, so unsaved text survives a tab change.
  const [opened, setOpened] = useState([])
  const [target, setTarget] = useState(null)
  const automation = useAutomation(rest, t)
  useEffect(() => {
    const follow = () => {
      if (!jump.target) return
      setTarget(jump.target)
      jump.target = null
      setTab('drafts')
    }
    jump.listener = follow
    follow()
    return () => { if (jump.listener === follow) jump.listener = null }
  }, [])
  const open = key => { setTab(key); if (EDITORS[key]) setOpened(list => (list.includes(key) ? list : [...list, key])) }
  return h('div', { className: 'bt-page' },
    h('style', null, PAGE_CSS + CARD_CSS),
    h('header', { className: 'bt-head' },
      h('div', { className: 'bt-title-block' }, h('h1', null, t('page.title'))),
      h('nav', { className: 'bt-tabs' },
        ['mailbox', 'drafts', 'customers', 'writing', 'topics', 'signature', 'setup'].map(key => h('button', { key, className: 'bt-tab', 'data-active': tab === key, onClick: () => open(key) }, t(`tabs.${key}`)))),
      h(AutomationSwitch, { automation, t })),
    automation.result && h('div', { className: 'bt-banner', role: automation.result.ok ? 'status' : 'alert' }, automation.result.text),
    tab === 'mailbox' && h(MailboxView, { rest, t, onSetup: () => open('setup') }),
    h(DraftsView, { rest, t, active: tab === 'drafts', onSetup: () => open('setup'), target, automation }),
    h(CustomersView, { rest, t, active: tab === 'customers' }),
    opened.map(key => h('div', { key, className: 'bt-editor', hidden: tab !== key }, h(EDITORS[key], { rest, os, t, automation }))))
}

// Looks for new automatic drafts while the app is open and says so once per draft. Any error is
// ignored: another profile may be active, or its server is not reachable right now.
function watchDrafts(ctx) {
  if (!ctx.setInterval || !host?.notify) return
  const t = (key, vars) => translate(ctx.i18n?.t, key, vars)
  let running = false
  const look = async () => {
    if (running) return
    running = true
    try {
      const result = await ctx.rest('/drafts')
      if (!result?.ok) return
      const waiting = result.drafts.filter(d => d.auto && d.status === 'draft').map(d => d.id)
      const told = ctx.storage?.get?.('told', []) || []
      const fresh = waiting.filter(id => !told.includes(id))
      if (fresh.length) {
        host.notify({
          id: 'brieftaube-drafts', kind: 'info', title: t('drafts.toast_title'),
          message: fresh.length === 1 ? t('drafts.toast_one') : t('drafts.toast_many', { count: fresh.length }),
          action: { label: t('drafts.toast_view'), onClick: () => openDraft(fresh.length === 1 ? fresh[0] : '') },
          durationMs: 0
        })
      }
      if (fresh.length || told.length !== waiting.length) ctx.storage?.set?.('told', waiting)
    } catch {
      // next time
    } finally {
      running = false
    }
  }
  ctx.setTimeout?.(look, 8000)
  ctx.setInterval(look, 60000)
  // Copies the mails of customers while the app is open, before they are deleted in the mailbox. Without a customer
  // list the server refuses, and nothing happens.
  const copy = () => ctx.rest('/contacts/sync', { method: 'POST', body: {} }).catch(() => {})
  ctx.setTimeout?.(copy, 20000)
  ctx.setInterval(copy, 10 * 60000)
}

export default {
  id: PLUGIN_ID,
  name: 'Brieftaube',
  description: 'Customer mail assistant: mailbox, reply drafts with order lookup, send after confirmation.',
  register(ctx) {
    ctx.i18n?.register?.(LOCALES)
    ctx.registerMany([
      { id: 'page', area: ROUTES_AREA, data: { path: '/brieftaube' }, render: () => h(BrieftaubePage, { rest: ctx.rest, os: ctx.os }) },
      { id: 'nav', area: SIDEBAR_NAV_AREA, data: { path: '/brieftaube', label: 'Brieftaube', codicon: 'mail' } },
      {
        id: 'draft-card',
        area: TRANSCRIPT_DIRECTIVE_AREA,
        data: { name: 'brieftaube-mail-draft', render: ({ attrs }) => h(DraftDirective, { attrs, rest: ctx.rest }) }
      }
    ])
    watchDrafts(ctx)
  }
}
