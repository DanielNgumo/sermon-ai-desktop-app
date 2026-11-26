"""
tests/test_decide_engine.py — unit tests for the confidence decision engine.
"""
import pytest
from app.decide.engine import DecisionEngine, Tier
from app.match.matcher import VerseCandidate


def make_candidate(vid: int, score: float) -> VerseCandidate:
    return VerseCandidate(
        verse_id=vid, book_id=43, chapter=3, verse=vid,
        text=f"verse {vid}", score=score
    )


@pytest.fixture
def engine():
    return DecisionEngine(score_high=90.0, score_medium=70.0)


def test_high_tier_ref_only(engine):
    ref = [make_candidate(1, 100.0)]
    d = engine.evaluate(ref_candidates=ref, quote_candidates=[])
    assert d.tier == Tier.HIGH


def test_high_tier_quote_clear_winner(engine):
    quotes = [make_candidate(1, 95.0), make_candidate(2, 60.0)]
    d = engine.evaluate(ref_candidates=[], quote_candidates=quotes)
    assert d.tier == Tier.HIGH


def test_medium_tier_disagreement(engine):
    ref = [make_candidate(1, 100.0)]
    quote = [make_candidate(2, 85.0)]   # different verse
    d = engine.evaluate(ref_candidates=ref, quote_candidates=quote)
    assert d.tier == Tier.MEDIUM


def test_low_tier_low_score(engine):
    quotes = [make_candidate(1, 50.0)]
    d = engine.evaluate(ref_candidates=[], quote_candidates=quotes)
    assert d.tier == Tier.LOW


def test_top_candidates_limited_to_3(engine):
    quotes = [make_candidate(i, float(i)) for i in range(10, 0, -1)]
    d = engine.evaluate(ref_candidates=[], quote_candidates=quotes)
    assert len(d.top_candidates) <= 3
