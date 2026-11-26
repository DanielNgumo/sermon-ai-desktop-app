"""
tests/test_eval.py — unit and integration tests for the evaluation pipeline.
"""
from pathlib import Path
import pytest

from eval.run_eval import compute_wer, calculate_metrics, run_evaluation, EvalMetrics

DB_PATH = Path(__file__).parent.parent / "data" / "kikuyu_bible.db"
LABELS_PATH = Path(__file__).parent.parent / "eval" / "labels.csv"


def test_compute_wer_identical():
    assert compute_wer("johana gatatu", "johana gatatu") == 0.0


def test_compute_wer_difference():
    wer = compute_wer("johana gatatu", "johana ithatu")
    assert 0.0 < wer <= 1.0


def test_compute_wer_empty():
    assert compute_wer("", "") == 0.0
    assert compute_wer("test", "") == 1.0


def test_calculate_metrics_mock():
    samples = [
        {
            "id": "1",
            "speech_type": "clean",
            "citation_type": "explicit_ref",
            "target_book_id": 43,
            "target_chapter": 3,
            "target_verse": 16,
            "decision_tier": "HIGH",
            "detected_refs": [{"book_id": 43, "chapter": 3, "verse": 16}],
            "top_candidates": [{"book_id": 43, "chapter": 3, "verse": 16, "score": 100.0}],
            "latency_ms": 12.5,
            "wer": 0.05,
        },
        {
            "id": "2",
            "speech_type": "spontaneous",
            "citation_type": "none",
            "target_book_id": 0,
            "target_chapter": 0,
            "target_verse": 0,
            "decision_tier": "LOW",
            "detected_refs": [],
            "top_candidates": [],
            "latency_ms": 8.0,
            "wer": 0.10,
        },
    ]
    m = calculate_metrics(samples)
    assert m.total_samples == 2
    assert m.ref_samples == 1
    assert m.ref_true_positives == 1
    assert m.ref_false_positives == 0
    assert m.ref_precision == 1.0
    assert m.ref_recall == 1.0
    assert m.ref_f1 == 1.0
    assert m.tier_high_count == 1
    assert m.tier_low_count == 1
    assert 10.0 <= m.avg_latency_ms <= 11.0


@pytest.mark.skipif(not DB_PATH.exists() or not LABELS_PATH.exists(), reason="DB or labels.csv missing")
def test_run_evaluation_benchmark():
    """Runs evaluation across the actual Kikuyu sermon benchmark set."""
    report = run_evaluation(LABELS_PATH, DB_PATH)
    assert report.overall.total_samples >= 10
    assert report.overall.ref_precision >= 0.8
    assert report.overall.ref_recall >= 0.8
    assert report.overall.avg_latency_ms < 500.0   # Must be well within real-time requirement
    assert "clean" in report.by_speech_type
    assert "spontaneous" in report.by_speech_type
