"""
app.text — text normalisation for Kikuyu ASR output.
Strips punctuation, lowercases, unifies diacritics, collapses whitespace.
"""
from __future__ import annotations

import re
import unicodedata


# Diacritic mapping: ASR often drops Kikuyu diacritics (ĩ→i, ũ→u)
_DIACRITIC_TABLE = str.maketrans({"ĩ": "i", "ũ": "u", "Ĩ": "I", "Ũ": "U"})

# Curly / smart quotes → straight
_QUOTE_TABLE = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"'})


def normalize(text: str, strip_diacritics: bool = False) -> str:
    """
    Return a normalised version of *text*.
    If *strip_diacritics* is True, also replace ĩ→i and ũ→u.
    """
    text = text.translate(_QUOTE_TABLE)
    text = text.lower()
    # Remove punctuation except apostrophes inside words
    text = re.sub(r"[^\w\s']", " ", text, flags=re.UNICODE)
    text = re.sub(r"\s+", " ", text).strip()
    if strip_diacritics:
        text = text.translate(_DIACRITIC_TABLE)
    return text


def remove_repeats(texts: list[str]) -> list[str]:
    """Drop consecutive duplicate transcript chunks (Whisper repetition artifact)."""
    seen: list[str] = []
    for t in texts:
        if not seen or normalize(t) != normalize(seen[-1]):
            seen.append(t)
    return seen
