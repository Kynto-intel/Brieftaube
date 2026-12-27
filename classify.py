"""Rule-based classification of customer mails (German and English keywords).

Each category has weighted patterns (regular expressions, matched case-insensitively at word
starts). Matches in the subject count 1.5 times. Settings can add patterns:

    classifier:
      keywords:
        order_status: ["wo steckt", {"sendungsverfolgung": 3}]   # with or without a weight
      not_customer_senders: ["newsletter@", "@notifications.example.com"]
"""

from __future__ import annotations

import re
from email.utils import parseaddr

CATEGORIES = (
    "order_status", "payment", "damaged_wrong", "return_exchange", "size_fit",
    "cancel_change", "product_question", "other", "not_customer",
)

KEYWORDS: dict[str, dict[str, float]] = {
    "order_status": {
        r"wo (ist|bleibt) (meine|mein|die|das)": 4, r"wo (ist|bleibt) (sie|es|er)\b": 3, r"noch nicht (angekommen|erhalten|da)": 4,
        r"nicht angekommen": 4, r"nicht erhalten": 3, r"lieferung": 2, r"liefer(zeit|status)": 3,
        r"versand": 2, r"verschickt": 2, r"versendet": 2, r"sendungs(nummer|verfolgung)": 3,
        r"tracking": 3, r"paket": 2, r"zustellung": 2, r"wann (kommt|kommen|wird)": 3,
        r"status (meiner|der) bestellung": 4, r"dhl|dpd|hermes|gls|ups": 1,
        r"where is my (order|package|parcel)": 4, r"where is it\b": 3, r"not (yet )?(arrived|received)": 4,
        r"has(n't| not) arrived": 4, r"delivery": 2, r"shipping": 2, r"shipped": 2,
        r"track(ing)? (number|code|link)": 3, r"when will (it|my order)": 3, r"order status": 4,
    },
    "payment": {
        r"zahlung": 3, r"bezahl": 3, r"bezahlen": 2, r"rechnung": 2, r"paypal": 2,
        r"kreditkarte": 2, r"überweisung": 3, r"vorkasse": 3, r"klarna": 3, r"ratenzahlung": 3,
        r"raten": 2, r"abgebucht": 3, r"doppelt (abgebucht|bezahlt)": 4, r"zahlungsart": 4,
        r"payment": 3, r"pay (with|by|in)": 3, r"invoice": 2, r"credit card": 2,
        r"bank transfer": 3, r"charged( twice)?": 3, r"installments?": 3, r"payment method": 4,
    },
    # Before return_exchange: on a tie ("damaged, I want an exchange") the damage is the topic.
    "damaged_wrong": {
        r"beschädigt": 4, r"defekt": 4, r"kaputt": 4, r"fehldruck": 4, r"reklamation": 3, r"reklamieren": 3,
        r"falsch(e|es|en|er)? (artikel|motiv|produkt|shirt|t-shirt|hoodie|farbe|ware)": 4,
        r"falsche größe (geliefert|bekommen|erhalten|geschickt)": 5, r"falsch geliefert": 4,
        r"damaged": 4, r"faulty": 4, r"defective": 4, r"broken": 3, r"misprint": 4,
        r"wrong (item|product|shirt|hoodie|colou?r)": 4,
        r"(sent|received|got|delivered) (me )?(the |a )?wrong": 5,
    },
    "return_exchange": {
        r"umtausch": 4, r"umtauschen": 4, r"rücksend": 4, r"zurückschicken": 4,
        r"zurücksenden": 4, r"retoure": 4, r"rückgabe": 4, r"widerruf": 4, r"erstattung": 3,
        r"geld zurück": 4, r"falsche größe": 3,
        r"return": 3, r"exchange": 4, r"refund": 3, r"send (it )?back": 4, r"wrong size": 3,
    },
    "size_fit": {
        r"größe": 3, r"größen": 3, r"größentabelle": 4, r"passform": 4, r"fällt (klein|groß|normal)": 4,
        r"zu (klein|groß|eng|weit)": 3, r"welche größe": 4, r"maße": 2, r"brustumfang": 3,
        r"\d?xl\b": 1, r"size( chart)?": 3, r"sizing": 4, r"\bfit(s)?\b": 2, r"runs (small|large)": 4,
        r"too (small|big|large|tight)": 3, r"which size": 4, r"measurements": 2,
    },
    "cancel_change": {
        r"stornier": 4, r"storno": 4, r"abbestellen": 4, r"bestellung (ändern|anpassen)": 4,
        r"adresse (ändern|korrigieren|falsch)": 4, r"lieferadresse": 3, r"ändern": 1,
        r"cancel": 4, r"cancellation": 4, r"change (my|the) (order|address|size)": 4,
        r"wrong address": 4, r"update (my|the) (order|address)": 4,
    },
    "product_question": {
        r"material": 3, r"baumwolle": 3, r"stoff": 2, r"waschen": 3, r"wäsche": 2, r"farbe": 2,
        r"motiv": 2, r"druck": 2, r"verfügbar": 2, r"auf lager": 2, r"gibt es (das|den|die|es)": 3,
        r"habt ihr": 2, r"qualität": 2, r"produkt": 1, r"artikel": 1,
        r"cotton": 3, r"fabric": 3, r"washing|wash": 2, r"colou?r": 2, r"print(ed)?": 2,
        r"available": 2, r"in stock": 2, r"do you have": 3, r"quality": 2, r"product": 1,
    },
}

_KLARNA = re.compile(r"\bklarna\b", re.I)
_NOREPLY = re.compile(
    r"^(no-?reply|do-?not-?reply|donotreply|mailer-daemon|postmaster|bounce[s]?|notifications?|"
    r"newsletter|news|marketing|info-?noreply)([+.\-_][^@]*)?@",
    re.I,
)
THRESHOLD = 2.0


def _compile(table: dict[str, dict[str, float]]) -> dict[str, list[tuple[re.Pattern, float, str]]]:
    out = {}
    for category, words in table.items():
        out[category] = [
            (re.compile(r"(?<![\w])(?:" + pattern + r")", re.I), float(weight), pattern)
            for pattern, weight in words.items()
        ]
    return out


_COMPILED = _compile(KEYWORDS)


OWN_WEIGHT = 4.0  # like the clearest built-in words: one is enough


def _weighted(words) -> dict[str, float]:
    """{word: weight} of one category in the settings: a list of words and {word: weight}, or one such object."""
    out: dict[str, float] = {}
    for entry in words if isinstance(words, list) else [words]:
        for word, weight in entry.items() if isinstance(entry, dict) else [(entry, OWN_WEIGHT)]:
            try:
                if isinstance(word, (str, int)) and str(word).strip():
                    out[str(word).strip().lower()] = float(weight)
            except (TypeError, ValueError):
                continue
    return out


def _patterns(extra: dict | None):
    if not isinstance(extra, dict) or not extra:
        return _COMPILED
    merged = {cat: dict(words) for cat, words in KEYWORDS.items()}
    for cat in merged:
        # Settings hold plain words, not regular expressions.
        merged[cat].update({re.escape(word): weight for word, weight in _weighted(extra.get(cat)).items()})
    return _compile(merged)


# ------------------------------------------------------------------- words of the shop owner

SENDERS = "not_customer_senders"
WORDS_MAX = 50
WORD_LENGTH = (3, 60)


class WordError(ValueError):
    """A word from the form is not acceptable."""


def known_words() -> dict:
    """The built-in words that are plain words, for the page. The others are patterns."""
    return {cat: [w for w in words if re.fullmatch(r"[\w -]+", w)] for cat, words in KEYWORDS.items()}


def _stored(settings: dict) -> tuple[dict, dict, list]:
    """(classifier setting, {category: {word: weight}}, its senders)."""
    setting = settings.get("classifier")
    setting = setting if isinstance(setting, dict) else {}
    words = setting.get("keywords")
    words = words if isinstance(words, dict) else {}
    senders = setting.get(SENDERS)
    return setting, {cat: _weighted(words.get(cat)) for cat in KEYWORDS}, senders if isinstance(senders, list) else []


def own_words(settings: dict) -> dict:
    """{category: [word], not_customer_senders: [part of an address]} from the settings."""
    _, words, senders = _stored(settings)
    return {**{cat: list(words[cat]) for cat in KEYWORDS}, SENDERS: [str(s) for s in senders]}


def _word_list(value, field: str) -> list[str]:
    raw = value if isinstance(value, list) else re.split(r"[,;\n]", str(value or ""))
    words = list(dict.fromkeys(w for w in (" ".join(str(x or "").split()).lower() for x in raw) if w))
    low, high = WORD_LENGTH
    bad = next((w for w in words if not low <= len(w) <= high), None)
    if bad:
        raise WordError(f"{field}: {low} to {high} characters each, not: {bad[:high]}")
    if len(words) > WORDS_MAX:
        raise WordError(f"{field}: at most {WORDS_MAX} words")
    return words


def clean_words(value, settings: dict) -> dict:
    """The new ``classifier`` setting from the form. A weight set in config.yaml stays with its word.

    Lists, not {word: weight}: Hermes merges objects into the stored ones, so a deleted word would come back."""
    if not isinstance(value, dict):
        raise WordError("keywords: expected an object")
    setting, old, _ = _stored(settings)
    keywords = {}
    for cat in KEYWORDS:
        keywords[cat] = [w if old[cat].get(w, OWN_WEIGHT) == OWN_WEIGHT else {w: old[cat][w]}
                         for w in _word_list(value.get(cat), cat)]
    senders = _word_list(value.get(SENDERS), SENDERS)
    vague = next((s for s in senders if "@" not in s and "." not in s), None)
    if vague:
        raise WordError(f"{SENDERS}: an address or a part of one with @ or a dot, not: {vague}")
    return {**setting, "keywords": keywords, SENDERS: senders}


def is_not_customer(headers: dict, from_addr: str, extra_senders=None) -> list[str]:
    """Reasons why a mail is a newsletter or system mail (empty list: probably a customer)."""
    reasons = []
    headers = headers or {}
    if headers.get("list_unsubscribe") or headers.get("list_id"):
        reasons.append("list_header")
    auto = (headers.get("auto_submitted") or "").strip().lower()
    if auto and auto != "no":
        reasons.append("auto_submitted")
    if (headers.get("precedence") or "").strip().lower() in ("bulk", "list", "junk"):
        reasons.append("precedence_bulk")
    _, addr = parseaddr(from_addr or "")
    addr = (addr or from_addr or "").strip().lower()
    if addr and _NOREPLY.match(addr):
        reasons.append("system_sender")
    for needle in extra_senders or []:
        needle = str(needle).strip().lower()
        if needle and needle in addr:
            reasons.append("configured_sender")
            break
    return reasons


def classify(subject: str, text: str, headers: dict | None = None, from_addr: str = "",
             settings: dict | None = None) -> dict:
    """Classify one mail. Returns primary, secondary, confidence, matched_keywords, sub_intents and
    matched_words: [category, the words as they stand in the mail]."""
    settings = settings or {}
    cls_settings = settings.get("classifier") or {}
    subject = subject or ""
    text = text or ""
    sub_intents = []
    if _KLARNA.search(subject) or _KLARNA.search(text):
        sub_intents.append("payment.klarna")

    reasons = is_not_customer(headers or {}, from_addr, cls_settings.get("not_customer_senders"))
    if reasons:
        return {
            "primary": "not_customer", "secondary": [], "confidence": 0.9,
            "matched_keywords": [], "matched_words": [], "sub_intents": sub_intents, "not_customer_reasons": reasons,
        }

    scores: dict[str, float] = {}
    matched: list[str] = []
    words: list[list[str]] = []
    for category, patterns in _patterns(cls_settings.get("keywords")).items():
        score = 0.0
        for regex, weight, source in patterns:
            in_subject, in_text = regex.search(subject), regex.search(text)
            score += weight * 1.5 if in_subject else 0
            score += weight if in_text else 0
            if in_subject or in_text:
                matched.append(f"{category}:{source}")
                words.append([category, " ".join((in_subject or in_text).group(0).split())])
        if score:
            scores[category] = score
    if "payment.klarna" in sub_intents:
        scores["payment"] = max(scores.get("payment", 0.0), THRESHOLD + 1)

    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    if not ranked or ranked[0][1] < THRESHOLD:
        return {
            "primary": "other", "secondary": [], "confidence": 0.3,
            "matched_keywords": matched[:15], "matched_words": words[:15], "sub_intents": sub_intents,
        }
    primary, top = ranked[0]
    secondary = [cat for cat, score in ranked[1:] if score >= max(THRESHOLD, top * 0.5)]
    total = sum(score for _, score in ranked)
    confidence = round(min(0.95, max(0.35, top / total if total else 0.0)), 2)
    return {
        "primary": primary, "secondary": secondary[:3], "confidence": confidence,
        "matched_keywords": matched[:15], "matched_words": words[:15], "sub_intents": sub_intents,
    }
