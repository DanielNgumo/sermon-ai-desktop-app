"""
app.store.db — SQLite database wrapper.
Loads the Bible XML into SQLite on first run; exposes query helpers.
"""
from __future__ import annotations

import sqlite3
import xml.etree.ElementTree as ET
from pathlib import Path


DDL = """
CREATE TABLE IF NOT EXISTS books (
    id       INTEGER PRIMARY KEY,
    name_kik TEXT,
    name_en  TEXT,
    name_sw  TEXT
);

CREATE TABLE IF NOT EXISTS aliases (
    alias   TEXT,
    book_id INTEGER,
    lang    TEXT,
    FOREIGN KEY(book_id) REFERENCES books(id)
);

CREATE TABLE IF NOT EXISTS verses (
    id           INTEGER PRIMARY KEY,
    book_id      INTEGER,
    chapter      INTEGER,
    verse        INTEGER,
    text         TEXT,
    text_norm    TEXT,         -- lowercased, punct stripped; diacritics intact
    text_flat    TEXT          -- diacritics also removed (ĩ→i, ũ→u) for ASR matching
);

CREATE VIRTUAL TABLE IF NOT EXISTS verses_fts
    USING fts5(text_flat, content='verses', content_rowid='id');
"""


class Database:
    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self._path), check_same_thread=False)
        self.conn.executescript(DDL)
        self.conn.commit()

    # ------------------------------------------------------------------
    def load_bible_xml(self, xml_path: str | Path) -> int:
        """
        Parse the Biblica Kikuyu XML and populate verses / verses_fts.
        XML schema: <bible> → <testament> → <book number="N"> →
                    <chapter number="N"> → <verse number="N">text</verse>
        Returns the number of verses inserted.
        """
        from app.text.normalizer import normalize

        tree = ET.parse(str(xml_path))
        root = tree.getroot()
        cur = self.conn.cursor()
        count = 0

        for book_el in root.iter("book"):
            book_id = int(book_el.get("number", 0))
            if book_id == 0:
                continue
            for ch_el in book_el.iter("chapter"):
                ch_num = int(ch_el.get("number", 0))
                for vs_el in ch_el.iter("verse"):
                    vs_num = int(vs_el.get("number", 0))
                    text = (vs_el.text or "").strip()
                    text_norm = normalize(text)
                    text_flat = normalize(text, strip_diacritics=True)
                    cur.execute(
                        "INSERT OR IGNORE INTO verses"
                        " (book_id, chapter, verse, text, text_norm, text_flat)"
                        " VALUES (?, ?, ?, ?, ?, ?)",
                        (book_id, ch_num, vs_num, text, text_norm, text_flat),
                    )
                    count += 1

        # Rebuild FTS index
        cur.execute("INSERT INTO verses_fts(verses_fts) VALUES('rebuild')")
        self.conn.commit()
        return count

    # ------------------------------------------------------------------
    def alias_map(self) -> dict[str, int]:
        """Return {lowercased_alias: book_id} for the reference parser."""
        cur = self.conn.cursor()
        cur.execute("SELECT alias, book_id FROM aliases")
        return {row[0].lower(): row[1] for row in cur.fetchall()}

    def book_names(self, lang: str = "kik") -> dict[int, str]:
        """Return {book_id: book_name} in requested language (kik, en, sw)."""
        col = "name_kik" if lang == "kik" else ("name_en" if lang == "en" else "name_sw")
        cur = self.conn.cursor()
        cur.execute(f"SELECT id, {col} FROM books")
        return {row[0]: (row[1] or f"Book {row[0]}") for row in cur.fetchall()}

    def close(self) -> None:
        self.conn.close()
