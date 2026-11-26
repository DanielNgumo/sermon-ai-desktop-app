"""app.vad — Voice Activity Detection: cut audio stream into speech chunks."""
from __future__ import annotations

import queue
from collections import deque
from typing import Generator

import numpy as np
import webrtcvad


FRAME_MS = 30          # ms — 10, 20, or 30 only for webrtcvad
SAMPLE_RATE = 16_000
FRAME_SAMPLES = SAMPLE_RATE * FRAME_MS // 1000   # 480 at 16 kHz / 30 ms


class WebRTCVAD:
    """
    Wraps webrtcvad to convert a raw float32 audio stream (pushed frame-by-frame)
    into speech segments suitable for ASR.
    """

    def __init__(
        self,
        aggressiveness: int = 1,
        min_speech_ms: int = 300,
        max_chunk_ms: int = 5000,
        padding_ms: int = 300,
        silence_ms: int = 300,
        sample_rate: int = SAMPLE_RATE,
    ) -> None:
        self._vad = webrtcvad.Vad(aggressiveness)
        self._sr = sample_rate
        frame_ms = FRAME_MS
        self._frame_samples = sample_rate * frame_ms // 1000
        self._padding_frames = padding_ms // frame_ms
        self._silence_frames = silence_ms // frame_ms
        self._min_frames = min_speech_ms // frame_ms
        self._max_frames = max_chunk_ms // frame_ms
        self._ring: deque[np.ndarray] = deque(maxlen=self._padding_frames)
        self._triggered = False
        self._voiced_frames: list[np.ndarray] = []
        self._unvoiced_count = 0
        self._residual = np.empty(0, dtype=np.float32)

    def process(self, pcm_float32: np.ndarray) -> list[np.ndarray]:
        """
        Feed raw float32 audio (any length). Returns a list of speech chunks
        (each is a float32 array) whenever a speech segment completes.
        """
        if self._residual.size > 0:
            samples = np.concatenate([self._residual, pcm_float32])
        else:
            samples = pcm_float32

        chunks: list[np.ndarray] = []
        frame_size = self._frame_samples
        n_complete = len(samples) - (len(samples) % frame_size)

        for start in range(0, n_complete, frame_size):
            frame = samples[start : start + frame_size]
            pcm16 = np.clip(frame * 32767.0, -32768.0, 32767.0).astype(np.int16).tobytes()
            is_speech = self._vad.is_speech(pcm16, self._sr)
            self._ring.append(frame)
            if not self._triggered:
                if is_speech:
                    self._triggered = True
                    self._voiced_frames = list(self._ring)
                    self._unvoiced_count = 0
            else:
                self._voiced_frames.append(frame)
                if is_speech:
                    self._unvoiced_count = 0
                else:
                    self._unvoiced_count += 1

                # Conclude chunk if trailing silence hangover is met or max chunk length reached
                if (
                    self._unvoiced_count >= self._silence_frames
                    or len(self._voiced_frames) >= self._max_frames
                ):
                    if len(self._voiced_frames) >= self._min_frames:
                        chunks.append(np.concatenate(self._voiced_frames))
                    self._triggered = False
                    self._voiced_frames = []
                    self._unvoiced_count = 0

        remainder = len(samples) - n_complete
        if remainder > 0:
            self._residual = samples[n_complete:].copy()
        else:
            self._residual = np.empty(0, dtype=np.float32)

        return chunks

    def flush(self) -> list[np.ndarray]:
        """Flush any currently buffered voiced speech when stream stops."""
        chunks: list[np.ndarray] = []
        if self._triggered and len(self._voiced_frames) >= self._min_frames:
            chunks.append(np.concatenate(self._voiced_frames))
        self._triggered = False
        self._voiced_frames = []
        self._unvoiced_count = 0
        self._residual = np.empty(0, dtype=np.float32)
        return chunks
