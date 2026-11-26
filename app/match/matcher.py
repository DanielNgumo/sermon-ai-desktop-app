"""
app.match — verse matching engine.
Two-stage: SQLite FTS5 narrows the field → RapidFuzz scores exact fit.
"""
from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from typing import Optional

from rapidfuzz import fuzz

from app.text.normalizer import normalize


@dataclass
class VerseCandidate:
    verse_id: int
    book_id: int
    chapter: int
    verse: int
    text: str           # original display text
    score: float        # 0–100


class Matcher:
    def __init__(self, conn: sqlite3.Connection, fts_top_k: int = 20) -> None:
        self._conn = conn
        self._k = fts_top_k

    # ------------------------------------------------------------------
    # Look up by explicit reference
    # ------------------------------------------------------------------
    def by_reference(
        self, book_id: int, chapter: int, verse: Optional[int] = None
    ) -> list[VerseCandidate]:
        cur = self._conn.cursor()
        if verse is not None:
            cur.execute(
                "SELECT id, book_id, chapter, verse, text FROM verses "
                "WHERE book_id=? AND chapter=? AND verse=?",
                (book_id, chapter, verse),
            )
        else:
            cur.execute(
                "SELECT id, book_id, chapter, verse, text FROM verses "
                "WHERE book_id=? AND chapter=? ORDER BY verse",
                (book_id, chapter),
            )
        rows = cur.fetchall()
        return [
            VerseCandidate(
                verse_id=r[0], book_id=r[1], chapter=r[2],
                verse=r[3], text=r[4], score=100.0
            )
            for r in rows
        ]

    # ------------------------------------------------------------------
    # Fuzzy quote match
    # ------------------------------------------------------------------
    def by_quote(self, transcript: str) -> list[VerseCandidate]:
        query_flat = normalize(transcript, strip_diacritics=True)
        words = query_flat.split()

        # Stage 1 — SQLite FTS5: index is built on text_flat (diacritics stripped),
        # so query tokens must also be diacritics-stripped.
        # Pick the longest/rarest words (≥4 chars) to narrow results.
        fts_words = sorted(set(w for w in words if len(w) >= 4), key=len, reverse=True)[:6]
        if not fts_words:
            fts_words = words[:3]

        # Sanitize for FTS query syntax
        clean_words = [re.sub(r"[^\w]", "", w) for w in fts_words]
        clean_words = [w for w in clean_words if w]
        if not clean_words:
            return []

        fts_q = " OR ".join(f'"{w}"' for w in clean_words)
        cur = self._conn.cursor()
        cur.execute(
            "SELECT v.id, v.book_id, v.chapter, v.verse, v.text, v.text_flat "
            "FROM verses_fts f JOIN verses v ON f.rowid = v.id "
            "WHERE verses_fts MATCH ? ORDER BY rank LIMIT ?",
            (fts_q, self._k),
        )
        rows = cur.fetchall()

        # Stage 2 — RapidFuzz token_set_ratio on flat (diacritics-free) form
        candidates: list[VerseCandidate] = []
        for vid, bid, ch, vs, text, text_flat in rows:
            # Use max of partial_ratio and token_set_ratio to reward both exact phrase
            # matches and out-of-order partial matches
            target_flat = text_flat or ""
            score = max(
                fuzz.partial_ratio(query_flat, target_flat),
                fuzz.token_set_ratio(query_flat, target_flat),
            )
            candidates.append(
                VerseCandidate(
                    verse_id=vid, book_id=bid, chapter=ch,
                    verse=vs, text=text, score=score
                )
            )
        candidates.sort(key=lambda c: c.score, reverse=True)
        return candidates[:5]
