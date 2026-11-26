"""
app.decide — Confidence tiering and operating-mode logic.
Combines reference evidence and quote-match scores into a decision.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional

from app.match.matcher import VerseCandidate
from app.refs.parser import VerseRef


class Tier(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


@dataclass
class Decision:
    tier: Tier
    top_candidates: list[VerseCandidate]
    ref_hit: Optional[VerseRef] = None   # explicit reference used, if any


class DecisionEngine:
    def __init__(
        self,
        score_high: float = 90.0,
        score_medium: float = 70.0,
        score_conflict: float = 80.0,
    ) -> None:
        self._high = score_high
        self._medium = score_medium
        self._conflict = score_conflict

    def evaluate(
        self,
        ref_candidates: list[VerseCandidate],
        quote_candidates: list[VerseCandidate],
        parsed_ref: Optional[VerseRef] = None,
    ) -> Decision:
        """
        Merge ref and quote evidence and assign a confidence tier.
        ref_candidates: verses resolved by explicit reference (score=100)
        quote_candidates: verses ranked by fuzzy score
        """
        all_candidates = ref_candidates + [
            c for c in quote_candidates
            if c.verse_id not in {r.verse_id for r in ref_candidates}
        ]
        all_candidates.sort(key=lambda c: c.score, reverse=True)

        if not all_candidates:
            return Decision(tier=Tier.LOW, top_candidates=[], ref_hit=parsed_ref)

        top = all_candidates[0]
        second = all_candidates[1].score if len(all_candidates) > 1 else 0

        if ref_candidates and quote_candidates:
            # Both evidence paths: only flag disagreement when the quote score
            # is a strong genuine match (>= score_conflict).
            # Background noise or incidental single-word matches should not
            # demote a cleanly parsed explicit reference.
            top_quote = quote_candidates[0]
            if ref_candidates[0].verse_id == top_quote.verse_id:
                tier = Tier.HIGH
            elif top_quote.score >= self._conflict:
                tier = Tier.MEDIUM   # genuine conflict between clean ref and strong quote
            else:
                tier = Tier.HIGH     # clean ref wins when quote match is just weak background noise
        elif ref_candidates:
            tier = Tier.HIGH
        elif top.score >= self._high and (top.score - second) >= 10:
            tier = Tier.HIGH
        elif top.score >= self._medium:
            tier = Tier.MEDIUM
        else:
            tier = Tier.LOW

        return Decision(
            tier=tier,
            top_candidates=all_candidates[:3],
            ref_hit=parsed_ref,
        )
