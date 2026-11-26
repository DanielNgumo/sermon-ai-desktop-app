"""
eval.run_eval — Comprehensive evaluation pipeline for Kikuyu Scripture Detection.

Measures:
  - Word Error Rate (WER) using jiwer (when audio & ASR transcripts are available)
  - Scripture Reference Detection (Precision, Recall, F1)
  - Scripture Quote Matching (Top-1 Accuracy, Top-3 Accuracy)
  - End-to-end Latency (milliseconds)
  - Breakdown by speech type (clean read-aloud vs. spontaneous preaching)
"""
from __future__ import annotations

import argparse
import csv
import json
import sqlite3
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Optional

import jiwer

from app.decide.engine import Decision, DecisionEngine, Tier
from app.match.matcher import Matcher, VerseCandidate
from app.refs.parser import ReferenceParser, VerseRef
from app.store.db import Database


@dataclass
class EvalMetrics:
    total_samples: int = 0
    ref_samples: int = 0
    ref_true_positives: int = 0
    ref_false_positives: int = 0
    ref_false_negatives: int = 0
    ref_precision: float = 0.0
    ref_recall: float = 0.0
    ref_f1: float = 0.0

    quote_samples: int = 0
    quote_top1_hits: int = 0
    quote_top3_hits: int = 0
    quote_top1_accuracy: float = 0.0
    quote_top3_accuracy: float = 0.0

    tier_high_count: int = 0
    tier_medium_count: int = 0
    tier_low_count: int = 0

    avg_latency_ms: float = 0.0
    mean_wer: float = 0.0


@dataclass
class EvalReport:
    overall: EvalMetrics = field(default_factory=EvalMetrics)
    by_speech_type: dict[str, EvalMetrics] = field(default_factory=dict)
    detailed_results: list[dict[str, Any]] = field(default_factory=list)


def compute_wer(reference: str, hypothesis: str) -> float:
    """Compute Word Error Rate (WER) using jiwer."""
    if not reference.strip() and not hypothesis.strip():
        return 0.0
    if not reference.strip():
        return 1.0
    return float(jiwer.wer(reference, hypothesis))


def evaluate_sample(
    transcript: str,
    target_book_id: int,
    target_chapter: int,
    target_verse: int,
    parser: ReferenceParser,
    matcher: Matcher,
    engine: DecisionEngine,
) -> tuple[Decision, list[VerseRef], float]:
    """Run parser, matcher, and decision engine on a single transcript."""
    t0 = time.perf_counter()
    refs = parser.parse(transcript)
    ref_candidates = (
        matcher.by_reference(refs[0].book_id, refs[0].chapter, refs[0].verse)
        if refs
        else []
    )
    quote_candidates = matcher.by_quote(transcript)
    decision = engine.evaluate(
        ref_candidates, quote_candidates, refs[0] if refs else None
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return decision, refs, elapsed_ms


def calculate_metrics(samples: list[dict[str, Any]]) -> EvalMetrics:
    """Calculate aggregated precision, recall, top-1/top-3 accuracy and latency."""
    m = EvalMetrics(total_samples=len(samples))
    if not samples:
        return m

    latencies: list[float] = []
    wers: list[float] = []

    for s in samples:
        target_b = s["target_book_id"]
        target_c = s["target_chapter"]
        target_v = s["target_verse"]
        has_ground_truth_target = target_b > 0 and target_c > 0 and target_v > 0

        latencies.append(s["latency_ms"])
        if "wer" in s and s["wer"] is not None:
            wers.append(s["wer"])

        # Tier counts
        tier = s["decision_tier"]
        if tier == Tier.HIGH.value:
            m.tier_high_count += 1
        elif tier == Tier.MEDIUM.value:
            m.tier_medium_count += 1
        else:
            m.tier_low_count += 1

        # Reference detection precision & recall
        detected_refs = s["detected_refs"]
        if has_ground_truth_target and s["citation_type"] in ("explicit_ref", "both"):
            m.ref_samples += 1
            if detected_refs and (
                detected_refs[0]["book_id"] == target_b
                and detected_refs[0]["chapter"] == target_c
                and (
                    detected_refs[0]["verse"] == target_v
                    or detected_refs[0]["verse"] is None
                )
            ):
                m.ref_true_positives += 1
            else:
                m.ref_false_negatives += 1
        elif detected_refs and not has_ground_truth_target:
            m.ref_false_positives += 1

        # Quote matching Top-1 / Top-3
        if has_ground_truth_target and s["citation_type"] in ("quote_only", "both"):
            m.quote_samples += 1
            cands = s["top_candidates"]
            if cands:
                top1 = cands[0]
                if (
                    top1["book_id"] == target_b
                    and top1["chapter"] == target_c
                    and top1["verse"] == target_v
                ):
                    m.quote_top1_hits += 1

                for c in cands[:3]:
                    if (
                        c["book_id"] == target_b
                        and c["chapter"] == target_c
                        and c["verse"] == target_v
                    ):
                        m.quote_top3_hits += 1
                        break

    # Reference metrics
    denom_p = m.ref_true_positives + m.ref_false_positives
    m.ref_precision = (m.ref_true_positives / denom_p) if denom_p > 0 else 1.0

    denom_r = m.ref_true_positives + m.ref_false_negatives
    m.ref_recall = (m.ref_true_positives / denom_r) if denom_r > 0 else 1.0

    if (m.ref_precision + m.ref_recall) > 0:
        m.ref_f1 = (
            2 * m.ref_precision * m.ref_recall / (m.ref_precision + m.ref_recall)
        )
    else:
        m.ref_f1 = 0.0

    # Quote metrics
    if m.quote_samples > 0:
        m.quote_top1_accuracy = m.quote_top1_hits / m.quote_samples
        m.quote_top3_accuracy = m.quote_top3_hits / m.quote_samples
    else:
        m.quote_top1_accuracy = 1.0
        m.quote_top3_accuracy = 1.0

    m.avg_latency_ms = sum(latencies) / len(latencies) if latencies else 0.0
    m.mean_wer = sum(wers) / len(wers) if wers else 0.0

    return m


def run_evaluation(
    labels_path: str | Path,
    db_path: str | Path,
    score_high: float = 90.0,
    score_medium: float = 70.0,
) -> EvalReport:
    """Run full evaluation suite across the test set in labels_path."""
    db = Database(db_path)
    alias_map = db.alias_map()
    parser = ReferenceParser(alias_map)
    matcher = Matcher(db.conn)
    engine = DecisionEngine(score_high=score_high, score_medium=score_medium)

    labels_p = Path(labels_path)
    samples: list[dict[str, Any]] = []

    with open(labels_p, "r", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            transcript = row["ground_truth_transcript"]
            target_b = int(row.get("target_book_id", 0))
            target_c = int(row.get("target_chapter", 0))
            target_v = int(row.get("target_verse", 0))
            speech_type = row.get("speech_type", "clean")
            citation_type = row.get("citation_type", "both")

            decision, refs, latency = evaluate_sample(
                transcript=transcript,
                target_book_id=target_b,
                target_chapter=target_c,
                target_verse=target_v,
                parser=parser,
                matcher=matcher,
                engine=engine,
            )

            sample_res = {
                "id": row.get("id"),
                "speech_type": speech_type,
                "citation_type": citation_type,
                "transcript": transcript,
                "target_book_id": target_b,
                "target_chapter": target_c,
                "target_verse": target_v,
                "decision_tier": decision.tier.value,
                "detected_refs": [
                    {"book_id": r.book_id, "chapter": r.chapter, "verse": r.verse}
                    for r in refs
                ],
                "top_candidates": [
                    {
                        "book_id": c.book_id,
                        "chapter": c.chapter,
                        "verse": c.verse,
                        "score": c.score,
                    }
                    for c in decision.top_candidates
                ],
                "latency_ms": latency,
                "wer": None,
            }
            samples.append(sample_res)

    db.close()

    overall = calculate_metrics(samples)

    # Group by speech type
    by_type: dict[str, EvalMetrics] = {}
    types = set(s["speech_type"] for s in samples)
    for stype in types:
        sub = [s for s in samples if s["speech_type"] == stype]
        by_type[stype] = calculate_metrics(sub)

    return EvalReport(
        overall=overall,
        by_speech_type=by_type,
        detailed_results=samples,
    )


def print_report(report: EvalReport) -> None:
    """Pretty-print evaluation metrics."""
    ov = report.overall
    print("=" * 64)
    print("  KIKUYU SCRIPTURE DETECTION — EVALUATION REPORT")
    print("=" * 64)
    print(f"Total Test Samples:          {ov.total_samples}")
    print(f"Average Latency:             {ov.avg_latency_ms:.2f} ms")
    print("-" * 64)
    print("REFERENCE DETECTION:")
    print(f"  Target Reference Samples:  {ov.ref_samples}")
    print(f"  Precision:                 {ov.ref_precision * 100:.1f}%")
    print(f"  Recall:                    {ov.ref_recall * 100:.1f}%")
    print(f"  F1 Score:                  {ov.ref_f1 * 100:.1f}%")
    print("-" * 64)
    print("QUOTE MATCHING:")
    print(f"  Target Quote Samples:      {ov.quote_samples}")
    print(f"  Top-1 Accuracy:            {ov.quote_top1_accuracy * 100:.1f}%")
    print(f"  Top-3 Accuracy:            {ov.quote_top3_accuracy * 100:.1f}%")
    print("-" * 64)
    print("CONFIDENCE TIERS:")
    print(f"  HIGH:                      {ov.tier_high_count}")
    print(f"  MEDIUM:                    {ov.tier_medium_count}")
    print(f"  LOW:                       {ov.tier_low_count}")
    print("=" * 64)

    print("\nBREAKDOWN BY SPEECH TYPE:")
    for stype, m in report.by_speech_type.items():
        print(f"  [{stype.upper()}] (n={m.total_samples})")
        print(f"    Ref Precision: {m.ref_precision * 100:.1f}% | Ref Recall: {m.ref_recall * 100:.1f}%")
        print(f"    Quote Top-1:   {m.quote_top1_accuracy * 100:.1f}% | Top-3: {m.quote_top3_accuracy * 100:.1f}%")
        print(f"    Avg Latency:   {m.avg_latency_ms:.2f} ms")


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate scripture detection pipeline.")
    parser.add_argument("--labels", default="eval/labels.csv", help="Path to ground truth labels CSV")
    parser.add_argument("--db", default="data/kikuyu_bible.db", help="Path to SQLite Bible database")
    parser.add_argument("--output", help="Optional JSON path to save evaluation results")
    args = parser.parse_args()

    report = run_evaluation(args.labels, args.db)
    print_report(report)

    if args.output:
        out_p = Path(args.output)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        with open(out_p, "w", encoding="utf-8") as fh:
            data = {
                "overall": asdict(report.overall),
                "by_speech_type": {k: asdict(v) for k, v in report.by_speech_type.items()},
                "detailed_results": report.detailed_results,
            }
            json.dump(data, fh, indent=2)
        print(f"\nDetailed metrics saved to: {out_p}")


if __name__ == "__main__":
    main()
