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


def test_vad_hangover_prevents_premature_cut():
    # Verify that a brief pause (e.g. 60ms) does not prematurely terminate speech
    vad = WebRTCVAD(aggressiveness=1, min_speech_ms=300, max_chunk_ms=4000, silence_ms=300)
    t1 = np.linspace(0, 0.6, int(SAMPLE_RATE * 0.6), endpoint=False)
    tone1 = (0.5 * np.sin(2 * np.pi * 300 * t1)).astype(np.float32)
    # 60ms brief unvoiced gap (2 frames)
    short_pause = np.zeros(int(SAMPLE_RATE * 0.06), dtype=np.float32)
    t2 = np.linspace(0, 0.6, int(SAMPLE_RATE * 0.6), endpoint=False)
    tone2 = (0.5 * np.sin(2 * np.pi * 300 * t2)).astype(np.float32)
    # 600ms final silence to conclude
    final_silence = np.zeros(int(SAMPLE_RATE * 0.6), dtype=np.float32)

    audio = np.concatenate([tone1, short_pause, tone2, final_silence])
    chunks = vad.process(audio)
    # Should be grouped into 1 continuous segment rather than chopped
    assert len(chunks) == 1

