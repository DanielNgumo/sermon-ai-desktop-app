"""
app.refs — Reference parser.
Detects patterns like "Johana 3:16", "Genesis iria na ikumi", "Johana ithatu ikũmi na ithathatũ", etc.
Maps Kikuyu / English / Swahili book names to canonical book IDs.
"""
from __future__ import annotations

import csv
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
# Number-word maps (English, Swahili, Kikuyu)
# ---------------------------------------------------------------------------

_NUMBERS_CSV_PATH = Path(__file__).parent.parent.parent / "data" / "numbers.csv"


def load_number_words(csv_path: Optional[Path] = None) -> dict[str, int]:
    """Load spoken number words from CSV if available, with built-in fallbacks."""
    path = csv_path or _NUMBERS_CSV_PATH
    numbers: dict[str, int] = {}
    if path.exists():
        with open(path, "r", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                word = row["word"].strip().lower()
                try:
                    numbers[word] = int(row["digit"])
                except ValueError:
                    pass
    if not numbers:
        # Fallback dictionary if CSV not found
        numbers = {
            "imwe": 1, "ĩmwe": 1, "igiri": 2, "igĩrĩ": 2, "ithatu": 3, "ithatũ": 3,
            "inya": 4, "ithano": 5, "ithathatu": 6, "ithathatũ": 6, "mugwanja": 7,
            "mũgwanja": 7, "inana": 8, "ĩnana": 8, "kenda": 9, "ikumi": 10, "ikũmi": 10,
            "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
            "eight": 8, "nine": 9, "ten": 10, "sixteen": 16,
            "moja": 1, "mbili": 2, "tatu": 3, "nne": 4, "tano": 5, "sita": 6, "saba": 7,
            "nane": 8, "tisa": 9, "kumi": 10,
        }
    return numbers


_DEFAULT_NUMBERS = load_number_words()


def words_to_digits(text: str, number_map: Optional[dict[str, int]] = None) -> str:
    """Replace spoken number words and phrases with ASCII digits (best-effort)."""
    mapping = number_map if number_map is not None else _DEFAULT_NUMBERS
    # Sort phrases by length descending so "ikũmi na ithathatũ" replaces before "ikũmi"
    for phrase, digit in sorted(mapping.items(), key=lambda x: -len(x[0])):
        pattern = rf"(?<!\w){re.escape(phrase)}(?!\w)"
        text = re.sub(pattern, str(digit), text, flags=re.IGNORECASE)
    return text


# ---------------------------------------------------------------------------
# Reference extraction
# ---------------------------------------------------------------------------

# Strip introductory book markers (e.g. "Kitabu cha Yohana", "Ibuku ria Johana")
_PREFIX_RE = re.compile(
    r"\b(?:kitabu\s+cha|kitabu|ibuku\s+rĩa|ibuku\s+ria|ibuku|book\s+of)\s+",
    re.IGNORECASE | re.UNICODE,
)

_CONNECTOR_WORDS = r"(?:sura\s+ya|sura|mlango\s+wa|mlango|gĩcunjĩ\s+kĩa|gicunji\s+kia|gĩcunjĩ|gicunji|chapter|ch)"
_VERSE_WORDS = r"(?:mstari\s+wa|mstari|mũhĩrĩgo\s+wa|muhirigo\s+wa|mũhĩrĩgo|muhirigo|aya\s+ya|aya|verse|v)"

# Matches: <book-alias> [connector] <chapter> [: | verse-connector] <verse>
_REF_RE = re.compile(
    r"(?P<book>(?:[1-3]\s+)?[A-Za-zÀ-ÖØ-öø-ÿĩũĨŨ]+(?:\s+(?!(?:" + _CONNECTOR_WORDS + r"|" + _VERSE_WORDS + r")\b)[A-Za-z]+)?)"
    r"\s+"
    r"(?:" + _CONNECTOR_WORDS + r"\s+)?"
    r"(?P<chapter>\d{1,3})"
    r"(?:\s*(?:[:\s]|" + _VERSE_WORDS + r"\s*)\s*(?P<verse>\d{1,3}))?",
    re.IGNORECASE | re.UNICODE,
)


class ReferenceParser:
    """
    Parses explicit scripture references from normalised transcript text.
    Requires an *alias_map*: lowercased alias → book_id (int 1–66).
    """

    def __init__(
        self,
        alias_map: dict[str, int],
        number_map: Optional[dict[str, int]] = None,
    ) -> None:
        self._aliases = {k.lower(): v for k, v in alias_map.items()}
        self._number_map = number_map

    def _resolve_book(self, raw_book: str) -> Optional[int]:
        raw = raw_book.strip().lower()
        if raw in self._aliases:
            return self._aliases[raw]
        # Common spelling variants (e.g. Wakorintho vs Wakorinto)
        variant = raw.replace("wakorintho", "wakorinto").replace("akorintho", "akorinto")
        if variant in self._aliases:
            return self._aliases[variant]
        # In natural speech, conversational lead-in words may precede the book name
        # (e.g. "soma yohana", "leo tunasoma yohana", "tufungue mathayo", "thoma johana")
        tokens = raw.split()
        for n in range(min(len(tokens), 3), 0, -1):
            cand = " ".join(tokens[-n:])
            if cand in self._aliases:
                return self._aliases[cand]
            cand_var = cand.replace("wakorintho", "wakorinto").replace("akorintho", "akorinto")
            if cand_var in self._aliases:
                return self._aliases[cand_var]
        return None

    def parse(self, text: str) -> list[VerseRef]:
        text = words_to_digits(text, self._number_map)
        text = _PREFIX_RE.sub("", text)
        results: list[VerseRef] = []
        for m in _REF_RE.finditer(text):
            book_raw = m.group("book").strip()
            book_id = self._resolve_book(book_raw)
            if book_id is None:
                continue
            chapter = int(m.group("chapter"))
            verse = int(m.group("verse")) if m.group("verse") else None
            results.append(VerseRef(book_id=book_id, chapter=chapter, verse=verse))
        return results
