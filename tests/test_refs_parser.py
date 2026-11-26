"""
tests/test_refs_parser.py — unit tests for the reference parser.
"""
import pytest
from app.refs.parser import ReferenceParser, VerseRef


ALIASES = {
    "johana": 43,       # John
    "john": 43,
    "genesis": 1,
    "mwanzo": 1,        # Kikuyu for Genesis
}


@pytest.fixture
def parser():
    return ReferenceParser(ALIASES)


def test_chapter_verse_colon(parser):
    refs = parser.parse("Johana 3:16")
    assert len(refs) == 1
    assert refs[0].book_id == 43
    assert refs[0].chapter == 3
    assert refs[0].verse == 16


def test_chapter_verse_space(parser):
    refs = parser.parse("genesis 1 1")
    assert refs[0].chapter == 1
    assert refs[0].verse == 1


def test_kikuyu_book_name(parser):
    refs = parser.parse("Mwanzo 1:1")
    assert refs[0].book_id == 1


def test_no_match_returns_empty(parser):
    refs = parser.parse("random text without a bible reference")
    assert refs == []


def test_number_words_converted(parser):
    refs = parser.parse("John three 16")
    assert refs[0].chapter == 3
