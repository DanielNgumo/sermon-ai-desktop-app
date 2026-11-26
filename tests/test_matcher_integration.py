"""
tests/test_matcher_integration.py
Integration tests for the full reference-parser → matcher → decision pipeline
against the real SQLite database.
"""
import sqlite3
import pytest
from pathlib import Path

from app.refs.parser import ReferenceParser
from app.match.matcher import Matcher
from app.decide.engine import DecisionEngine, Tier

DB_PATH = Path(__file__).parent.parent / "data" / "kikuyu_bible.db"


@pytest.fixture(scope="module")
def db_conn():
    if not DB_PATH.exists():
        pytest.skip("data/kikuyu_bible.db not found — run scripts/load_bible.py first")
    return sqlite3.connect(str(DB_PATH))


@pytest.fixture(scope="module")
def alias_map(db_conn):
    cur = db_conn.execute("SELECT alias, book_id FROM aliases")
    return {row[0].lower(): row[1] for row in cur.fetchall()}


@pytest.fixture(scope="module")
def parser(alias_map):
    return ReferenceParser(alias_map)


@pytest.fixture(scope="module")
def matcher(db_conn):
    return Matcher(db_conn, fts_top_k=20)


@pytest.fixture(scope="module")
def engine():
    return DecisionEngine()


# ---------------------------------------------------------------------------
# Reference parser against real aliases
# ---------------------------------------------------------------------------

def test_parse_johana_3_16(parser):
    refs = parser.parse("Johana 3:16")
    assert refs[0].book_id == 43
    assert refs[0].chapter == 3
    assert refs[0].verse == 16


def test_parse_mwanzo_english_genesis(parser):
    refs = parser.parse("Genesis 1:1")
    assert refs[0].book_id == 1


def test_parse_case_insensitive(parser):
    refs = parser.parse("john 3:16")
    assert refs[0].book_id == 43


# ---------------------------------------------------------------------------
# Matcher.by_reference
# ---------------------------------------------------------------------------

def test_by_reference_john_3_16(matcher):
    results = matcher.by_reference(43, 3, 16)
    assert len(results) == 1
    assert "Ngai" in results[0].text


def test_by_reference_whole_chapter(matcher):
    results = matcher.by_reference(43, 3)
    assert len(results) == 36   # John chapter 3 has 36 verses


# ---------------------------------------------------------------------------
# Matcher.by_quote (fuzzy)
# ---------------------------------------------------------------------------

def test_by_quote_john_3_16_exact(matcher):
    # Feed the actual Kikuyu text (without reference)
    transcript = "Nĩgũkorwo Ngai nĩendire kĩrĩndĩ akĩruta Mũrũ wake"
    results = matcher.by_quote(transcript)
    assert results, "No results returned"
    top = results[0]
    assert top.book_id == 43 and top.chapter == 3 and top.verse == 16, (
        f"Expected John 3:16, got {top.book_id}:{top.chapter}:{top.verse}"
    )


def test_by_quote_no_diacritics(matcher):
    # Simulate ASR dropping diacritics
    transcript = "Nigũkorwo Ngai niendire kĩrindĩ akĩruta Mũru wake"
    results = matcher.by_quote(transcript)
    assert results
    assert results[0].book_id == 43


# ---------------------------------------------------------------------------
# Full pipeline: typed text → decision
# ---------------------------------------------------------------------------

def test_pipeline_ref_high_tier(parser, matcher, engine):
    """Explicit reference → HIGH confidence."""
    transcript = "Johana 3:16"
    refs = parser.parse(transcript)
    ref_cands = matcher.by_reference(refs[0].book_id, refs[0].chapter, refs[0].verse)
    quote_cands = matcher.by_quote(transcript)
    decision = engine.evaluate(ref_cands, quote_cands, refs[0])
    assert decision.tier == Tier.HIGH
    assert decision.top_candidates[0].verse == 16


def test_pipeline_quote_only(parser, matcher, engine):
    """Quote without explicit reference → still finds the verse."""
    transcript = "Nĩgũkorwo Ngai nĩendire kĩrĩndĩ akĩruta Mũrũ wake wa mũmwe"
    refs = parser.parse(transcript)
    ref_cands = matcher.by_reference(refs[0].book_id, refs[0].chapter, refs[0].verse) if refs else []
    quote_cands = matcher.by_quote(transcript)
    decision = engine.evaluate(ref_cands, quote_cands)
    assert decision.tier in (Tier.HIGH, Tier.MEDIUM)
    assert any(c.verse == 16 and c.chapter == 3 for c in decision.top_candidates)
