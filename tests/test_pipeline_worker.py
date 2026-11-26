"""
tests/test_pipeline_worker.py
Unit tests for ASRWorker and MatchWorker – no actual ASR model required.

Qt signals emitted from plain Python threads (not QThreads) are delivered
as *queued* cross-thread calls.  To receive them in the test thread we must
run the Qt event loop briefly via qapp.processEvents().
"""
from __future__ import annotations

import threading
import time
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from app.asr.engine import TranscriptResult
from app.pipeline.worker import ASRWorker, MatchWorker


# ---------------------------------------------------------------------------
# Mock ASR backend that immediately returns a canned transcript
# ---------------------------------------------------------------------------

class _MockASR:
    def __init__(self, canned_text: str = "Johana 3:16") -> None:
        self._text = canned_text

    def transcribe(self, audio: np.ndarray) -> TranscriptResult:
        return TranscriptResult(text=self._text, confidence=0.95)


# ---------------------------------------------------------------------------
# Helper: pump the Qt event loop until predicate is true or timeout
# ---------------------------------------------------------------------------

def _pump(predicate, timeout: float = 2.0, interval: float = 0.05) -> bool:
    """Process Qt events until predicate() returns True or timeout expires."""
    from PySide6.QtCore import QCoreApplication

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        QCoreApplication.processEvents()
        if predicate():
            return True
        time.sleep(interval)
    return False


# ---------------------------------------------------------------------------
# ASRWorker tests
# ---------------------------------------------------------------------------

def test_asr_worker_push_audio_emits_signal(qapp):
    """push_audio + run → transcript_ready fires with canned text.

    Uses DirectConnection so the slot fires in the emitter's plain thread.
    """
    from PySide6.QtCore import Qt

    received: list[tuple[str, float]] = []

    worker = ASRWorker(cfg={})
    worker.transcript_ready.connect(
        lambda t, c: received.append((t, c)),
        Qt.ConnectionType.DirectConnection,
    )

    with patch("app.pipeline.worker.build_asr", return_value=_MockASR("Johana 3:16")):
        t = threading.Thread(target=worker.run, daemon=True)
        t.start()
        time.sleep(0.1)   # let the loop start

        audio = np.zeros(16000, dtype=np.float32)
        worker.push_audio(audio)

        # Give worker thread up to 3 s to emit
        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline and not received:
            time.sleep(0.05)

        worker.request_stop()
        t.join(timeout=2)

    assert len(received) >= 1, "transcript_ready was not emitted within timeout"
    assert received[0][0] == "Johana 3:16"
    assert 0.0 <= received[0][1] <= 1.0


def test_asr_worker_drop_audio_when_queue_full():
    """push_audio silently drops frames when the internal queue is at capacity."""
    worker = ASRWorker(cfg={})
    dummy = np.zeros(100, dtype=np.float32)
    for _ in range(25):   # 5 more than maxsize=20
        worker.push_audio(dummy)
    assert worker._audio_q.qsize() <= 20


# ---------------------------------------------------------------------------
# MatchWorker tests (uses real DB)
# ---------------------------------------------------------------------------

from pathlib import Path
import sqlite3

DB_PATH = Path(__file__).parent.parent / "data" / "kikuyu_bible.db"


@pytest.fixture(scope="module")
def mock_db():
    if not DB_PATH.exists():
        pytest.skip("data/kikuyu_bible.db not found – run scripts/load_bible.py first")
    db = MagicMock()
    # check_same_thread=False is required because MatchWorker.run() uses the
    # connection from a different thread than the one that created it here.
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    db.conn = conn
    db.alias_map.return_value = {
        r[0].lower(): r[1]
        for r in conn.execute("SELECT alias, book_id FROM aliases").fetchall()
    }
    return db


def test_match_worker_processes_explicit_ref(mock_db):
    """MatchWorker converts 'Johana 3:16' transcript to a HIGH-tier decision.

    Uses Qt.DirectConnection so the slot fires in the emitter's thread
    (plain threading.Thread) without needing a Qt event loop.
    """
    from PySide6.QtCore import Qt

    decisions: list = []

    worker = MatchWorker(db=mock_db, cfg={"match": {}})
    # DirectConnection: slot called immediately in the emitting thread,
    # no event-loop delivery needed.
    worker.decision_ready.connect(
        lambda d, t: decisions.append((d, t)),
        Qt.ConnectionType.DirectConnection,
    )

    t = threading.Thread(target=worker.run, daemon=True)
    t.start()
    time.sleep(0.1)

    worker.push_transcript("Johana 3:16", 0.9)

    # Give the worker thread up to 5 s to process the transcript
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline and not decisions:
        time.sleep(0.05)

    worker.request_stop()
    t.join(timeout=2)

    assert len(decisions) >= 1, "decision_ready was not emitted within timeout"
    decision, transcript = decisions[0]
    from app.decide.engine import Tier
    assert decision.tier == Tier.HIGH
    assert transcript == "Johana 3:16"


def test_audio_thread_file_input(tmp_path):
    """AudioThread reads a recorded .wav file and pushes speech chunks to ASRWorker."""
    import soundfile as sf
    from app.pipeline.worker import AudioThread

    sr = 16000
    t = np.linspace(0, 1.5, int(sr * 1.5), endpoint=False)
    tone = (0.5 * np.sin(2 * np.pi * 300 * t)).astype(np.float32)
    silence = np.zeros(sr, dtype=np.float32)
    audio = np.concatenate([tone, silence])

    wav_file = tmp_path / "test_sermon.wav"
    sf.write(str(wav_file), audio, sr)

    worker = ASRWorker(cfg={})
    audio_thread = AudioThread(
        asr_worker=worker,
        cfg={"vad": {"aggressiveness": 1, "padding_ms": 100}, "audio": {"sample_rate": 16000, "blocksize": 480}},
        audio_file=wav_file,
    )
    audio_thread.start()
    audio_thread.join(timeout=4.0)

    assert worker._audio_q.qsize() > 0
