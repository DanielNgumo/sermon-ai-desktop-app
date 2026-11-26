"""
app.pipeline.worker — QThread workers that run the real-time pipeline.

Threading model (matches §4.1 of the documentation):
  AudioThread     ──audio_q──▶  ASRWorker (QThread)
                                    │ transcript text
                                    ▼
                              MatchWorker (QThread)
                                    │ Decision (via Qt signal)
                                    ▼
                           OperatorWindow  (UI thread)

The pipeline is entirely queue-driven; the UI thread never blocks.
"""
from __future__ import annotations

import queue
import threading
from pathlib import Path
from typing import Optional

import numpy as np
from PySide6.QtCore import QObject, QThread, Signal, Slot

from app.asr.engine import ASRBackend, TranscriptResult, build_asr
from app.audio.capture import AudioCapture
from app.decide.engine import Decision, DecisionEngine
from app.match.matcher import Matcher
from app.refs.parser import ReferenceParser
from app.store.db import Database
from app.text.normalizer import normalize
from app.vad.detector import WebRTCVAD


# ---------------------------------------------------------------------------
# ASR Worker — runs in its own QThread
# ---------------------------------------------------------------------------

class ASRWorker(QObject):
    """Consumes raw audio chunks and emits transcript text."""

    transcript_ready = Signal(str, float)   # (text, confidence)
    error_occurred   = Signal(str)
    status_update    = Signal(str)          # informational status messages

    def __init__(self, cfg: dict, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._cfg = cfg
        self._audio_q: queue.Queue[np.ndarray | None] = queue.Queue(maxsize=20)
        self._running = False
        self._asr: Optional[ASRBackend] = None

    # -- called from UI thread -------------------------------------------------
    def push_audio(self, chunk: np.ndarray) -> None:
        """Thread-safe: put a speech chunk onto the queue."""
        try:
            self._audio_q.put_nowait(chunk)
        except queue.Full:
            pass  # drop oldest if backed up

    def request_stop(self) -> None:
        self._running = False
        self._audio_q.put(None)   # unblock the loop

    # -- slot: runs inside the QThread -----------------------------------------
    @Slot()
    def run(self) -> None:
        try:
            self.status_update.emit("⏳ Loading ASR model…")
            self._asr = build_asr(self._cfg)
            self.status_update.emit("✅ ASR model ready — waiting for audio…")
        except Exception as exc:
            self.error_occurred.emit(f"ASR load error: {exc}")
            return

        self._running = True
        _heard_first = [False]   # mutable container so nested scope can mutate
        while self._running:
            try:
                chunk = self._audio_q.get(timeout=0.5)
            except queue.Empty:
                continue
            if chunk is None:
                break
            try:
                result: TranscriptResult = self._asr.transcribe(chunk)
                if result.text.strip():
                    if not _heard_first[0]:
                        self.status_update.emit("🎙 Listening…")
                        _heard_first[0] = True
                    self.transcript_ready.emit(result.text.strip(), result.confidence)
            except Exception as exc:
                self.error_occurred.emit(f"ASR error: {exc}")


# ---------------------------------------------------------------------------
# Match Worker — runs in its own QThread
# ---------------------------------------------------------------------------

class MatchWorker(QObject):
    """Consumes transcript text, runs parser + matcher + decision engine."""

    decision_ready = Signal(object, str)   # (Decision, transcript)
    error_occurred = Signal(str)

    def __init__(
        self,
        db: Database,
        cfg: dict,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self._db = db
        self._cfg = cfg
        self._text_q: queue.Queue[str | None] = queue.Queue(maxsize=20)
        self._running = False
        self._parser: Optional[ReferenceParser] = None
        self._matcher: Optional[Matcher] = None
        self._engine: Optional[DecisionEngine] = None

    # -- called from ASRWorker (via Qt signal connection) ---------------------
    @Slot(str, float)
    def push_transcript(self, text: str, confidence: float) -> None:
        try:
            self._text_q.put_nowait(text)
        except queue.Full:
            pass

    def request_stop(self) -> None:
        self._running = False
        self._text_q.put(None)

    # -- slot: runs inside the QThread ----------------------------------------
    @Slot()
    def run(self) -> None:
        # Initialise components (inside the worker thread)
        alias_map = self._db.alias_map()
        self._parser  = ReferenceParser(alias_map)
        match_cfg     = self._cfg.get("match", {})
        self._matcher = Matcher(self._db.conn, fts_top_k=match_cfg.get("fts_top_k", 20))
        self._engine  = DecisionEngine(
            score_high=match_cfg.get("score_high", 90.0),
            score_medium=match_cfg.get("score_medium", 70.0),
        )

        self._running = True
        while self._running:
            try:
                text = self._text_q.get(timeout=0.5)
            except queue.Empty:
                continue
            if text is None:
                break
            try:
                refs = self._parser.parse(text)
                ref_cands = (
                    self._matcher.by_reference(refs[0].book_id, refs[0].chapter, refs[0].verse)
                    if refs else []
                )
                quote_cands = self._matcher.by_quote(text)
                decision: Decision = self._engine.evaluate(
                    ref_cands, quote_cands, refs[0] if refs else None
                )
                self.decision_ready.emit(decision, text)
            except Exception as exc:
                self.error_occurred.emit(f"Match error: {exc}")


# ---------------------------------------------------------------------------
# Audio Thread — thin wrapper that runs AudioCapture in a daemon thread
# ---------------------------------------------------------------------------

class AudioThread(threading.Thread):
    """
    Captures audio in a daemon thread and feeds speech chunks
    to the ASRWorker queue via the VAD. Supports live microphone
    capture or streaming from a recorded audio file.

    Error reporting: emits via ``asr_worker.error_occurred`` which is a
    Qt signal — safe to call from any thread (Qt queues the delivery).
    """

    def __init__(
        self,
        asr_worker: ASRWorker,
        cfg: dict,
        audio_file: Optional[str | Path] = None,
    ) -> None:
        super().__init__(daemon=True, name="AudioThread")
        self._asr = asr_worker
        self._cfg = cfg
        self._audio_file = Path(audio_file) if audio_file else None
        self._stop_event = threading.Event()
        self._mic_ok = False          # set True once mic opens successfully

    def run(self) -> None:
        from app.audio.capture import AudioCapture, SAMPLE_RATE, load_audio_file
        import time as _time

        audio_cfg = self._cfg.get("audio", {})
        vad_cfg   = self._cfg.get("vad", {})
        gain      = float(audio_cfg.get("gain", 1.0))

        vad = WebRTCVAD(
            aggressiveness=vad_cfg.get("aggressiveness", 1),
            min_speech_ms=vad_cfg.get("min_speech_ms", 400),
            max_chunk_ms=vad_cfg.get("max_chunk_ms", 6000),
            padding_ms=vad_cfg.get("padding_ms", 300),
            silence_ms=vad_cfg.get("silence_ms", 300),
        )

        if self._audio_file and self._audio_file.exists():
            import time
            audio_data = load_audio_file(
                self._audio_file, target_sr=audio_cfg.get("sample_rate", SAMPLE_RATE)
            )
            blocksize = audio_cfg.get("blocksize", 512)
            sr = audio_cfg.get("sample_rate", SAMPLE_RATE)
            for i in range(0, len(audio_data), blocksize):
                if self._stop_event.is_set():
                    break
                block = audio_data[i : i + blocksize]
                if gain != 1.0:
                    block = np.clip(block * gain, -1.0, 1.0)
                for chunk in vad.process(block):
                    self._asr.push_audio(chunk)
                time.sleep(len(block) / sr * 0.9)
        else:
            raw_q: queue.Queue[np.ndarray] = queue.Queue(maxsize=50)
            device = audio_cfg.get("device") or None

            try:
                capture = AudioCapture(
                    out_queue=raw_q,
                    sample_rate=audio_cfg.get("sample_rate", SAMPLE_RATE),
                    blocksize=audio_cfg.get("blocksize", 512),
                    device=device,
                )
                capture.start()
                self._mic_ok = True
                # Signal UI that mic opened successfully
                self._asr.status_update.emit("🎙 Microphone active — listening…")
            except Exception as exc:
                self._asr.error_occurred.emit(
                    f"Microphone unavailable — {exc}\n"
                    "Fix: Windows Settings › Privacy & security › Microphone → enable access.\n"
                    "Or run:  python -m app.main --audio path/to/sermon.wav"
                )
                while not self._stop_event.is_set():
                    self._stop_event.wait(timeout=0.5)
                return

            while not self._stop_event.is_set():
                try:
                    block = raw_q.get(timeout=0.1)
                except queue.Empty:
                    continue
                if gain != 1.0:
                    block = np.clip(block * gain, -1.0, 1.0)
                for chunk in vad.process(block):
                    self._asr.push_audio(chunk)

            capture.stop()

        # Flush any buffered speech
        for chunk in vad.flush():
            self._asr.push_audio(chunk)

    def stop(self) -> None:
        self._stop_event.set()
