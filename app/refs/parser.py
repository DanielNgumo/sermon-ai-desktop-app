"""
app.refs — Reference parser.
Detects patterns like "Johana 3:16", "Genesis iria na ikumi", etc.
Maps Kikuyu / English / Swahili book names to canonical book IDs.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class VerseRef:
    book_id: int
    chapter: int
    verse: Optional[int] = None   # None if only chapter given

    def __str__(self) -> str:
        s = f"book={self.book_id} ch={self.chapter}"
        if self.verse is not None:
            s += f" v={self.verse}"
        return s


# ---------------------------------------------------------------------------
# Number-word maps (extend with Kikuyu words gathered from native speakers)
# ---------------------------------------------------------------------------

_DIGIT_WORDS_EN: dict[str, int] = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    # … extend
}

_DIGIT_WORDS_KIK: dict[str, int] = {
    # TODO: fill with native Kikuyu number words
    "imwe": 1, "igiri": 2, "ithatu": 3, "inya": 4, "ithano": 5,
}


def words_to_digits(text: str) -> str:
    """Replace number words with ASCII digits (best-effort)."""
    combined = {**_DIGIT_WORDS_EN, **_DIGIT_WORDS_KIK}
    for word, digit in sorted(combined.items(), key=lambda x: -len(x[0])):
        text = re.sub(rf"\b{re.escape(word)}\b", str(digit), text, flags=re.IGNORECASE)
    return text


# ---------------------------------------------------------------------------
# Reference extraction
# ---------------------------------------------------------------------------

#  Matches: <book-alias> <chapter> : <verse>   or   <book-alias> <chapter> <verse>
_REF_RE = re.compile(
    r"(?P<book>[A-Za-zÀ-ÖØ-öø-ÿĩũĨŨ]+(?:\s+[A-Za-z]+)?)"   # book name (1–2 tokens)
    r"\s+"
    r"(?P<chapter>\d{1,3})"
    r"(?:[:\s]+(?P<verse>\d{1,3}))?",
    re.UNICODE,
)


class ReferenceParser:
    """
    Parses explicit scripture references from normalised transcript text.
    Requires an *alias_map*: lowercased alias → book_id (int 1–66).
    """

    def __init__(self, alias_map: dict[str, int]) -> None:
        self._aliases = {k.lower(): v for k, v in alias_map.items()}

    def parse(self, text: str) -> list[VerseRef]:
        text = words_to_digits(text)
        results: list[VerseRef] = []
        for m in _REF_RE.finditer(text):
            book_key = m.group("book").strip().lower()
            book_id = self._aliases.get(book_key)
            if book_id is None:
                continue
            chapter = int(m.group("chapter"))
            verse = int(m.group("verse")) if m.group("verse") else None
            results.append(VerseRef(book_id=book_id, chapter=chapter, verse=verse))
        return results
