"""
tests/test_store_db.py
Integration tests for the Database store layer.
Requires the real data/kikuyu_bible.db to exist (run scripts/load_bible.py first).
"""
import pytest
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "data" / "kikuyu_bible.db"


@pytest.fixture(scope="module")
def conn():
    if not DB_PATH.exists():
        pytest.skip("data/kikuyu_bible.db not found — run scripts/load_bible.py first")
    c = sqlite3.connect(str(DB_PATH))
    yield c
    c.close()


def test_verse_count(conn):
    cur = conn.execute("SELECT COUNT(*) FROM verses")
    count = cur.fetchone()[0]
    assert count == 31071, f"Expected 31,071 verses, got {count}"


def test_diacritics_preserved(conn):
    cur = conn.execute(
        "SELECT COUNT(*) FROM verses WHERE text LIKE ? OR text LIKE ?", ("%\u0129%", "%\u0169%")
    )
    assert cur.fetchone()[0] > 25000, "Fewer diacritics than expected — encoding issue"


def test_john_3_16(conn):
    cur = conn.execute(
        "SELECT text FROM verses WHERE book_id=43 AND chapter=3 AND verse=16"
    )
    row = cur.fetchone()
    assert row is not None, "John 3:16 not found"
    assert "Ngai" in row[0], "Expected Kikuyu 'Ngai' in John 3:16"


def test_genesis_1_1(conn):
    cur = conn.execute(
        "SELECT text FROM verses WHERE book_id=1 AND chapter=1 AND verse=1"
    )
    row = cur.fetchone()
    assert row is not None
    assert "Ngai" in row[0]


def test_alias_johana_resolves_to_43(conn):
    cur = conn.execute("SELECT book_id FROM aliases WHERE alias='Johana'")
    assert cur.fetchone()[0] == 43


def test_alias_all_66_books_covered(conn):
    cur = conn.execute("SELECT COUNT(DISTINCT book_id) FROM aliases")
    assert cur.fetchone()[0] == 66, "Not all 66 books have an alias"


def test_fts_ngai(conn):
    cur = conn.execute(
        "SELECT COUNT(*) FROM verses_fts WHERE verses_fts MATCH 'Ngai'"
    )
    count = cur.fetchone()[0]
    assert count > 100, f"FTS for 'Ngai' returned only {count} hits"


def test_fts_johana_3_16_text(conn):
    # FTS on a distinctive multi-word phrase from John 3:16 (normalised, diacritics stripped)
    # "niendire" is normalised from "nĩendire" — unique enough to narrow to John 3:16
    cur = conn.execute(
        """SELECT v.book_id, v.chapter, v.verse
           FROM verses_fts f JOIN verses v ON f.rowid=v.id
           WHERE verses_fts MATCH 'niendire OR nĩendire OR endire'
           LIMIT 10"""
    )
    rows = cur.fetchall()
    # John 3:16 should appear — if not, check normalisation or FTS content
    assert any(r == (43, 3, 16) for r in rows), (
        f"John 3:16 not in FTS hit-set for 'niendire/endire': {rows}"
    )
