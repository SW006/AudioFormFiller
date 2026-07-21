"""
Step 1: Record audio from the microphone using sounddevice.

Captures at a high sample rate, then resamples/normalizes/trims to a clean
16 kHz mono WAV for Whisper.
"""

from pathlib import Path
from threading import Lock

import numpy as np
import sounddevice as sd
from scipy.io.wavfile import write as write_wav
from scipy.signal import resample_poly

from config import (
    AUDIO_DIR,
    AUDIO_PAD_MS,
    AUDIO_PEAK_TARGET,
    AUDIO_SILENCE_RMS_RATIO,
    CAPTURE_SAMPLE_RATE,
    CHANNELS,
    SAMPLE_RATE,
)


def _to_mono(audio: np.ndarray) -> np.ndarray:
    if audio.ndim == 1:
        return audio.astype(np.float32, copy=False)
    return audio.mean(axis=1).astype(np.float32)


def _resample_to_whisper(audio: np.ndarray, capture_rate: int) -> np.ndarray:
    if capture_rate == SAMPLE_RATE:
        return audio
    # Rational resample (e.g. 48000 → 16000 = down by 3)
    from math import gcd

    g = gcd(capture_rate, SAMPLE_RATE)
    up = SAMPLE_RATE // g
    down = capture_rate // g
    return resample_poly(audio, up, down).astype(np.float32)


def _peak_normalize(audio: np.ndarray, target: float = AUDIO_PEAK_TARGET) -> np.ndarray:
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    if peak < 1e-6:
        return audio
    return (audio * (target / peak)).astype(np.float32)


def _trim_silence(
    audio: np.ndarray,
    sample_rate: int = SAMPLE_RATE,
    rms_ratio: float = AUDIO_SILENCE_RMS_RATIO,
    pad_ms: int = AUDIO_PAD_MS,
) -> np.ndarray:
    """Trim leading/trailing quiet frames; keep a small pad around speech."""
    if audio.size < sample_rate // 10:
        return audio

    frame = max(1, int(sample_rate * 0.02))  # 20 ms
    n = (len(audio) // frame) * frame
    if n == 0:
        return audio
    frames = audio[:n].reshape(-1, frame)
    rms = np.sqrt(np.mean(frames * frames, axis=1) + 1e-12)
    peak_rms = float(np.max(rms))
    if peak_rms < 1e-6:
        return audio

    mask = rms >= (peak_rms * rms_ratio)
    if not np.any(mask):
        return audio

    first = int(np.argmax(mask))
    last = int(len(mask) - 1 - np.argmax(mask[::-1]))
    pad = int(sample_rate * pad_ms / 1000)
    start = max(0, first * frame - pad)
    end = min(len(audio), (last + 1) * frame + pad)
    return audio[start:end]


def prepare_whisper_audio(
    audio: np.ndarray,
    capture_rate: int = CAPTURE_SAMPLE_RATE,
) -> np.ndarray:
    """Mono → resample 16 kHz → normalize → trim silence → int16."""
    mono = _to_mono(audio)
    mono = _resample_to_whisper(mono, capture_rate)
    mono = _peak_normalize(mono)
    mono = _trim_silence(mono)
    clipped = np.clip(mono, -1.0, 1.0)
    return (clipped * 32767.0).astype(np.int16)


class AudioRecorder:
    """Nonblocking microphone recorder backed by a sounddevice input stream."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._stream: sd.InputStream | None = None
        self._chunks: list[np.ndarray] = []
        self._capture_rate = CAPTURE_SAMPLE_RATE

    def start(self) -> None:
        """Start capturing audio from the default microphone."""
        with self._lock:
            if self._stream is not None:
                return

            self._chunks = []
            # Prefer 48 kHz capture; fall back to 16 kHz if device rejects it
            for rate in (CAPTURE_SAMPLE_RATE, SAMPLE_RATE):
                try:
                    self._stream = sd.InputStream(
                        samplerate=rate,
                        channels=CHANNELS,
                        dtype="float32",
                        blocksize=0,
                        callback=self._callback,
                    )
                    self._stream.start()
                    self._capture_rate = rate
                    return
                except Exception:
                    self._stream = None
            raise RuntimeError("Could not open microphone input stream.")

    def stop(self, filename: str = "recording.wav") -> Path:
        """Stop capture and write a Whisper-ready WAV to disk."""
        with self._lock:
            if self._stream is None:
                raise RuntimeError("Recording has not been started.")

            self._stream.stop()
            self._stream.close()
            self._stream = None
            capture_rate = self._capture_rate

            output_path = AUDIO_DIR / filename
            if not self._chunks:
                empty_audio = np.zeros((0,), dtype=np.int16)
                write_wav(str(output_path), SAMPLE_RATE, empty_audio)
                return output_path

            raw = np.concatenate(self._chunks, axis=0)
            self._chunks = []
            prepared = prepare_whisper_audio(raw, capture_rate=capture_rate)
            write_wav(str(output_path), SAMPLE_RATE, prepared)
            return output_path

    def is_recording(self) -> bool:
        """Return whether audio capture is currently active."""
        with self._lock:
            return self._stream is not None

    def _callback(self, indata, frames, time, status) -> None:
        del frames, time, status
        with self._lock:
            self._chunks.append(indata.copy())
