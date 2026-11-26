"""
tests/test_text_normalizer.py — unit tests for the text normaliser.
Run: pytest tests/test_text_normalizer.py
"""
import pytest
from app.text.normalizer import normalize, remove_repeats


def test_lowercase():
    assert normalize("Hello World") == "hello world"


def test_strip_punctuation():
    assert "!" not in normalize("Hallelujah!")


def test_collapse_whitespace():
    assert normalize("a  b   c") == "a b c"


def test_diacritics_stripped():
    result = normalize("Nĩ wega mũno", strip_diacritics=True)
    assert "ĩ" not in result
    assert "ũ" not in result


def test_diacritics_preserved_by_default():
    result = normalize("Nĩ wega mũno")
    assert "ĩ" in result
    assert "ũ" in result


def test_smart_quotes():
    assert '"' not in normalize("\u201cQuote\u201d")


def test_remove_repeats():
    chunks = ["hello world", "hello world", "new line"]
    assert remove_repeats(chunks) == ["hello world", "new line"]
