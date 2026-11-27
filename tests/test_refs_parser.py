"""
tests/test_refs_parser.py — unit tests for the reference parser and number word converter.
"""
from pathlib import Path
import pytest
from app.refs.parser import ReferenceParser, VerseRef, words_to_digits, load_number_words


ALIASES = {
    "johana": 43,       # John
    "john": 43,
    "yohana": 43,
    "genesis": 1,
    "mwanzo": 1,        # Kikuyu / Swahili for Genesis
    "mathayo": 40,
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


def test_kikuyu_spoken_numbers(parser):
    refs = parser.parse("Johana ithatu 16")
    assert len(refs) == 1
    assert refs[0].book_id == 43
    assert refs[0].chapter == 3
    assert refs[0].verse == 16


def test_kikuyu_compound_numbers(parser):
    # ikũmi na ithathatũ = 16
    refs = parser.parse("Johana ithatu ikũmi na ithathatũ")
    assert len(refs) == 1
    assert refs[0].book_id == 43
    assert refs[0].chapter == 3
    assert refs[0].verse == 16


def test_kikuyu_numbers_without_diacritics(parser):
    refs = parser.parse("Mwanzo imwe imwe")
    assert len(refs) == 1
    assert refs[0].book_id == 1
    assert refs[0].chapter == 1
    assert refs[0].verse == 1


def test_swahili_spoken_numbers(parser):
    refs = parser.parse("Yohana tatu kumi na sita")
    assert len(refs) == 1
    assert refs[0].book_id == 43
    assert refs[0].chapter == 3
    assert refs[0].verse == 16


def test_english_spoken_numbers(parser):
    refs = parser.parse("John three sixteen")
    assert len(refs) == 1
    assert refs[0].book_id == 43
    assert refs[0].chapter == 3
    assert refs[0].verse == 16


def test_words_to_digits_standalone():
    converted = words_to_digits("thoma Johana ithatu ikumi na ithathatu")
    assert "3" in converted
    assert "16" in converted


def test_load_number_words_from_csv():
    csv_path = Path(__file__).parent.parent / "data" / "numbers.csv"
    assert csv_path.exists()
    numbers = load_number_words(csv_path)
    assert numbers.get("ikũmi na ithathatũ") == 16
    assert numbers.get("kumi na sita") == 16
    assert numbers.get("sixteen") == 16


def test_church_connectors_swahili(parser):
    refs = parser.parse("Yohana sura ya tatu mstari wa kumi na sita")
    assert len(refs) == 1
    assert refs[0].book_id == 43
    assert refs[0].chapter == 3
    assert refs[0].verse == 16


def test_church_connectors_with_kitabu_prefix(parser):
    refs = parser.parse("Kitabu cha Yohana mlango wa 3 mstari wa 16")
    assert len(refs) == 1
    assert refs[0].book_id == 43
    assert refs[0].chapter == 3
    assert refs[0].verse == 16


def test_church_connectors_kikuyu(parser):
    refs = parser.parse("Ibuku ria Johana gicunji kia 3 muhirigo wa 16")
    assert len(refs) == 1
    assert refs[0].book_id == 43
    assert refs[0].chapter == 3
    assert refs[0].verse == 16


def test_church_connectors_english(parser):
    refs = parser.parse("Book of John chapter 3 verse 16")
    assert len(refs) == 1
    assert refs[0].book_id == 43
    assert refs[0].chapter == 3
    assert refs[0].verse == 16


def test_conversational_speech_prefixes(parser):
    # Test pastors saying "Soma...", "Fungua...", "Tusome...", etc.
    phrases = [
        "Soma Yohana 3 16",
        "fungua Yohana 3 16",
        "Bwana asifiwe soma Yohana tatu kumi na sita",
        "Tusome kitabu cha Mathayo 6 33",
    ]
    for p in phrases:
        refs = parser.parse(p)
        assert len(refs) >= 1
        assert refs[0].chapter in (3, 6)


def test_spelling_variants_wakorintho(parser):
    # Wakorintho vs Wakorinto alias handling
    p_with_cor = ReferenceParser({"1 wakorinto": 46})
    refs = p_with_cor.parse("1 Wakorintho 13:4")
    assert len(refs) == 1
    assert refs[0].book_id == 46
    assert refs[0].chapter == 13
    assert refs[0].verse == 4
