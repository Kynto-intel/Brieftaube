"""Text helpers: strip quoted history from replies, guess the customer's language, find the customer's name."""

from __future__ import annotations

import re

# A line that starts the quoted history. Everything from there on is dropped.
_CUT_PATTERNS = [
    # "Am 12.03.2026 um 10:15 schrieb Name <a@b.de>:" (may wrap onto a second line)
    re.compile(r"^\s*Am\s(?:[^\n]|\n(?!\n)){0,300}?\bschrieb\b(?:[^\n]|\n(?!\n)){0,200}?:\s*$", re.M),
    # "On Tue, 12 Mar 2026 at 10:15, Name <a@b.com> wrote:"
    re.compile(r"^\s*On\s(?:[^\n]|\n(?!\n)){0,300}?\bwrote\b(?:[^\n]|\n(?!\n)){0,200}?:\s*$", re.M),
    # "-----Original Message-----", "-----Ursprüngliche Nachricht-----", "--- Original-Nachricht ---"
    re.compile(
        r"^\s*-{2,}\s*(?:Original(?:\s|-)?(?:Message|Nachricht)|Ursprüngliche Nachricht|"
        r"Originalnachricht|Forwarded message|Weitergeleitete Nachricht)\b",
        re.M | re.I,
    ),
    # Outlook header block: "From: ..." followed by "Sent:/Date:/Gesendet:/Datum:" within two lines
    re.compile(
        r"^\s*(?:From|Von)\s*:[^\n]*\n(?:[^\n]*\n){0,2}?\s*(?:Sent|Date|Gesendet|Datum)\s*:",
        re.M | re.I,
    ),
    # Outlook separator line
    re.compile(r"^\s*_{10,}\s*$", re.M),
]


def strip_quotes(text: str) -> str:
    """Return only the new part of a reply: no quoted history, no ``>`` lines."""
    if not text:
        return ""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    cut = len(text)
    for pattern in _CUT_PATTERNS:
        match = pattern.search(text)
        if match and match.start() < cut:
            # Never cut everything: a mail that *starts* with a quote marker keeps its text.
            if text[: match.start()].strip():
                cut = match.start()
    text = text[:cut]
    lines = [line for line in text.split("\n") if not line.lstrip().startswith(">")]
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


_DE_WORDS = {
    "und", "ich", "nicht", "die", "der", "das", "ist", "meine", "mein", "bitte", "danke", "habe",
    "wann", "wo", "bestellung", "hallo", "mit", "auf", "für", "noch", "eine", "einen", "sie",
    "können", "kann", "grüße", "gruß", "vielen", "liebe", "lieber", "sehr", "geehrte", "wurde",
    "wie", "es", "ein", "oder", "gibt", "kostet", "dauert", "lange", "versand", "euch", "ihr", "mir", "von", "zu",
}
_EN_WORDS = {
    "and", "the", "not", "is", "my", "please", "thanks", "thank", "have", "when", "where",
    "order", "hello", "with", "for", "still", "you", "can", "could", "would", "regards",
    "dear", "received", "how", "much", "does", "long", "shipping", "are", "do", "from", "yet", "your", "it", "this", "of", "to",
}


def guess_language(text: str) -> str:
    """'de', 'en' or 'unknown' from simple word counts."""
    words = re.findall(r"[a-zäöüß]+", (text or "").lower())
    if not words:
        return "unknown"
    de = sum(1 for w in words if w in _DE_WORDS) + 2 * len(re.findall(r"[äöüß]", text.lower()))
    en = sum(1 for w in words if w in _EN_WORDS)
    if de == en:
        return "unknown"
    if max(de, en) < 2:
        return "unknown"
    return "de" if de > en else "en"


# ------------------------------------------------------------------- the customer's name

_WORD = r"[^\W\d_](?:[^\W\d_]|['\u2019.-])*"
_NAME = re.compile(rf"{_WORD}(?: (?:& )?{_WORD}){{0,4}}")
_SMALL = {"von", "van", "de", "der", "den", "dem", "du", "da", "di", "la", "le", "zu", "vom", "und", "and", "&"}
# Words that stand where a name could be, but never are part of one.
_NO_NAME = set("""
    absender alles anfrage antwort ag aus bald bearbeitung bestellnummer bestellung bis bitte buchhaltung customer
    ceo dank danke das dein deine dich die dir dringend e-mail email euch euer eure ev firma freundliche freundlichen für ganz
    gesendet gmbh gruesse grüße grüßen gruß gruss guten hallo handy hello hey hi hoodie ich ihnen ihr im inc inhaber iphone
    android ist kein keine kg kunde kundin kundenservice liebe lieben ltd mail mein meine mfg mit moin morgen
    nachricht nein nicht noch ohne okay ok order outlook paket please ps rechnung regards schnell schöne schönen
    sehr sent service shirt shop support tag tage team thank thanks the tracking ug und-weg uns viel viele vielen
    voraus vorab wann warte was wie wir wo wochenende yes you your ja
""".split())
_DEVICE = re.compile(r"^\W*(?:gesendet|sent|von meinem|from my|diese nachricht|get outlook|hol dir)\b", re.I)
_LETTER_START = re.compile(r"^(?:dein|deine|ihr|ihre|euer|eure|your|yours)\s+(?=\S)", re.I)
# "Viele Grüße", "LG", "Kind regards": what follows is the name, on the same line or on the next one.
_CLOSING = re.compile(r"\b(?:gr[üu](?:ß|ss)e?n?|gruesse?n?|lg|vg|mfg|glg|regards|sincerely|yours truly)\b", re.I)
# Alone on a line and only followed by the last line: "Danke" is often no closing at all.
_THANKS = re.compile(r"^(?:(?:vielen|besten|lieben|herzlichen|many)\s+)?(?:danke?|thanks|thank you|best|cheers|ciao|"
                     r"bis bald|bis dann)(?:\s+(?:schon\s+mal\s+)?(?:im\s+voraus|schön|schon\s+mal|vorab|in\s+advance))?\W*$", re.I)
_INTRO = re.compile(r"\b(?:mein(?: vollständiger)? name ist|ich hei(?:ß|ss)e|my (?:full )?name is)\s+([^\n]{1,60})", re.I)
_FIELD = re.compile(r"^\s*(?:(?:vor- und nach|mein |my |full )?name)\s*:\s*([^\n]{1,60})$", re.I | re.M)


def clean_name(value, lower_ok: bool = True) -> str:
    """A person's name in normal spelling, or empty if the text does not look like one."""
    if "@" in str(value or ""):
        return ""
    value = re.split(r"[,;|(/\n]| [-\u2013\u2014] ", str(value or "").strip(" \t,;:-\u2013\u2014*"))[0]
    value = " ".join(re.sub(r"[^\w\s'\u2019.&-]", " ", value).split()).strip(" .-")
    value = _LETTER_START.sub("", value)
    if not 2 <= len(value) <= 60 or not _NAME.fullmatch(value):
        return ""
    words = value.split()
    if any(w.strip(".").casefold() in _NO_NAME for w in words) or words[-1].casefold() in _SMALL:
        return ""
    if words[0].casefold() in ("und", "and", "&", "vom", "der", "den", "dem"):
        return ""
    if value == value.lower() or (value == value.upper() and len(value) > 3):
        if value == value.lower() and not lower_ok:
            return ""
        words = [w.lower() if i and w.casefold() in _SMALL else w.title() for i, w in enumerate(words)]
    elif any(w[0].islower() and w.casefold() not in _SMALL for w in words):
        return ""  # part of a sentence
    return " ".join(words)


def signed_name(text: str, known=()) -> str:
    """The name the customer gives in the mail (without quoted history), or empty.

    Looked for in the closing ("Viele Grüße", "LG"), then in "mein Name ist ...". A last line without any closing only
    counts if one of its words is also in ``known`` (sender, order): "Hoodie" is no name."""
    lines = [line.strip() for line in str(text or "").splitlines() if line.strip()]
    lines = [line for line in lines if not _DEVICE.match(line)]
    for i in range(len(lines) - 1, max(-1, len(lines) - 12), -1):
        closings = list(_CLOSING.finditer(lines[i]))
        if closings:
            rest = lines[i][closings[-1].end():]
            found = clean_name(rest) if len(rest.split()) <= 5 else ""
            if not found and i + 1 < len(lines):
                found = clean_name(lines[i + 1])
            if found:
                return found
        elif _THANKS.match(lines[i]) and i == len(lines) - 2:
            found = clean_name(lines[i + 1], lower_ok=False)
            if found:
                return found
    for match in (*_FIELD.finditer(str(text or "")), *_INTRO.finditer(str(text or ""))):
        words = re.split(r"[.!?](?:\s|$)", match.group(1))[0].split()
        while words:  # "Max Muster und ich habe ...": the longest start that is a name
            found = clean_name(" ".join(words[:5]))
            if found:
                return found
            words = words[:5][:-1]
    last = clean_name(lines[-1]) if len(lines) > 1 else ""
    known_words = {w for name in known for w in re.findall(r"[^\W\d_]{3,}", str(name or "").casefold())}
    return last if known_words & set(re.findall(r"[^\W\d_]{3,}", last.casefold())) else ""
