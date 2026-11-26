"""app.audio — microphone capture and audio-file input."""
from __future__ import annotations

import queue
import threading
from pathlib import Path
from typing import Callable

import numpy as np
import sounddevice as sd
import soundfile as sf


SAMPLE_RATE = 16_000  # Hz — model requirement


class AudioCapture:
    """Stream microphone audio into *out_queue* as float32 numpy frames."""

    def __init__(
        self,
        out_queue: queue.Queue,
        sample_rate: int = SAMPLE_RATE,
        blocksize: int = 512,
        device: int | str | None = None,
    ) -> None:
        self._q = out_queue
        self._sample_rate = sample_rate
        self._blocksize = blocksize
        self._device = device
        self._stream: sd.InputStream | None = None

    # ------------------------------------------------------------------
    def start(self) -> None:
        try:
            self._stream = sd.InputStream(
                samplerate=self._sample_rate,
                channels=1,
                dtype="float32",
                blocksize=self._blocksize,
                device=self._device,
                callback=self._callback,
            )
            self._stream.start()
        except Exception as exc:
            self._stream = None
            raise RuntimeError(
                f"Failed to open microphone: {exc}. "
                "Ensure a microphone is connected and enabled in Windows Settings > Privacy & security > Microphone."
            ) from exc

    def stop(self) -> None:
        if self._stream:
            self._stream.stop()
            self._stream.close()

    def _callback(
        self, indata: np.ndarray, frames: int, time, status
    ) -> None:  # noqa: ANN001
        if status:
            print(f"[audio] {status}")
        self._q.put(indata[:, 0].copy())

    # ------------------------------------------------------------------
    @staticmethod
    def list_devices() -> list[dict]:
        return sd.query_devices()


def load_audio_file(path: str | Path, target_sr: int = SAMPLE_RATE) -> np.ndarray:
    """Load an audio file and resample to *target_sr* mono float32."""
    data, sr = sf.read(str(path), dtype="float32", always_2d=False)
    if data.ndim == 2:
        data = data.mean(axis=1)
    if sr != target_sr:
        # Basic linear-interpolation resample (replace with librosa for quality)
        length = int(len(data) * target_sr / sr)
        data = np.interp(
            np.linspace(0, len(data) - 1, length),
            np.arange(len(data)),
            data,
        )
    return data
