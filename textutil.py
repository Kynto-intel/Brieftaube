"""Text helpers: strip quoted history from replies, guess the customer's language."""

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
}
_EN_WORDS = {
    "and", "the", "not", "is", "my", "please", "thanks", "thank", "have", "when", "where",
    "order", "hello", "hi", "with", "for", "still", "you", "can", "could", "would", "regards",
    "dear", "was", "received", "yet", "your", "it", "this", "of", "to",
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
