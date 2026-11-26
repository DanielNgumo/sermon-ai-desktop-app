"""
app.asr — Speech recognition wrapper.
All backends expose the same interface:
    transcribe(audio: np.ndarray) -> TranscriptResult
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

import numpy as np


@dataclass
class TranscriptResult:
    text: str
    confidence: float = 1.0          # 0.0 – 1.0 if the backend provides it
    language: str | None = None
    segments: list[dict] = field(default_factory=list)


class ASRBackend(Protocol):
    def transcribe(self, audio: np.ndarray) -> TranscriptResult: ...


# ---------------------------------------------------------------------------
# faster-whisper backend
# ---------------------------------------------------------------------------

class FasterWhisperASR:
    """
    Wraps faster-whisper (CTranslate2).
    Install: pip install faster-whisper
    """

    def __init__(
        self,
        model_id: str = "openai/whisper-small",
        device: str = "cpu",
        compute_type: str = "int8",
        language: str | None = "sw",   # swap to "kik" when model confirmed
    ) -> None:
        from faster_whisper import WhisperModel  # deferred import

        # Map 'openai/whisper-small' -> 'small' for faster-whisper standard hub models
        resolved_model = model_id
        if resolved_model.startswith("openai/whisper-"):
            resolved_model = resolved_model.replace("openai/whisper-", "")

        self._model = WhisperModel(resolved_model, device=device, compute_type=compute_type)
        self._language = language

    def transcribe(self, audio: np.ndarray) -> TranscriptResult:
        segments, info = self._model.transcribe(
            audio,
            language=self._language,
            beam_size=5,
        )
        segs = list(segments)
        text = " ".join(s.text for s in segs).strip()
        confidence = float(np.exp(info.language_probability)) if info else 1.0
        return TranscriptResult(
            text=text,
            confidence=confidence,
            language=info.language if info else self._language,
            segments=[{"start": s.start, "end": s.end, "text": s.text} for s in segs],
        )


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------

def build_asr(cfg: dict) -> ASRBackend:
    backend = cfg.get("backend", "faster-whisper")
    if backend == "faster-whisper":
        return FasterWhisperASR(
            model_id=cfg.get("model_id", "openai/whisper-small"),
            device=cfg.get("device", "cpu"),
            compute_type=cfg.get("compute_type", "int8"),
            language=cfg.get("language", "sw"),
        )
    raise ValueError(f"Unknown ASR backend: {backend!r}")
