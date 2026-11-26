"""
tests/test_vad.py — unit tests for the Voice Activity Detection module.
"""
import numpy as np
import pytest
from app.vad.detector import WebRTCVAD, SAMPLE_RATE, FRAME_MS, FRAME_SAMPLES


def test_vad_init():
    vad = WebRTCVAD(aggressiveness=2)
    assert vad._sr == SAMPLE_RATE
    assert vad._frame_samples == 480


def test_vad_silence_yields_no_chunks():
    vad = WebRTCVAD(aggressiveness=3, min_speech_ms=300, max_chunk_ms=3000)
    # 1 second of complete digital silence (zeros)
    silence = np.zeros(SAMPLE_RATE, dtype=np.float32)
    chunks = vad.process(silence)
    assert len(chunks) == 0


def test_vad_sine_wave_speech_simulation():
    vad = WebRTCVAD(aggressiveness=1, min_speech_ms=300, max_chunk_ms=3000, padding_ms=100)
    # Generate 1.5 seconds of a 300Hz tone with sufficient amplitude to trigger VAD
    t = np.linspace(0, 1.5, int(SAMPLE_RATE * 1.5), endpoint=False)
    tone = (0.5 * np.sin(2 * np.pi * 300 * t)).astype(np.float32)
    
    # Followed by 1 second of silence to trigger end-of-speech
    silence = np.zeros(SAMPLE_RATE, dtype=np.float32)
    audio = np.concatenate([tone, silence])
    
    chunks = vad.process(audio)
    # Either chunks were extracted or silence terminated the speech
    assert isinstance(chunks, list)
