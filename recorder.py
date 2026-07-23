"""
Step 1: Record audio from the microphone using sounddevice.

Captures at a high sample rate, then cleans/resamples/normalizes to a
Whisper-ready 16 kHz mono WAV.
"""

from pathlib import Path
from threading import Lock

import numpy as np
import sounddevice as sd
from scipy.io.wavfile import write as write_wav
from scipy.signal import butter, filtfilt, resample_poly

from config import (
    AUDIO_DIR,
    AUDIO_HIGHPASS_HZ,
    AUDIO_PAD_MS,
    AUDIO_PEAK_TARGET,
    AUDIO_RMS_TARGET,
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
    from math import gcd

    g = gcd(capture_rate, SAMPLE_RATE)
    up = SAMPLE_RATE // g
    down = capture_rate // g
    return resample_poly(audio, up, down).astype(np.float32)


def _highpass(audio: np.ndarray, sample_rate: int = SAMPLE_RATE) -> np.ndarray:
    """Remove rumble / DC that confuses Whisper on laptop mics."""
    if audio.size < sample_rate // 5:
        return audio
    cutoff = min(AUDIO_HIGHPASS_HZ, sample_rate * 0.45)
    b, a = butter(2, cutoff / (0.5 * sample_rate), btype="high")
    try:
        return filtfilt(b, a, audio).astype(np.float32)
    except ValueError:
        return audio


def _pre_emphasize(audio: np.ndarray, coef: float = 0.97) -> np.ndarray:
    """Mild pre-emphasis — improves consonant clarity for STT."""
    if audio.size < 2:
        return audio
    out = np.empty_like(audio)
    out[0] = audio[0]
    out[1:] = audio[1:] - coef * audio[:-1]
    return out


def _peak_normalize(audio: np.ndarray, target: float = AUDIO_PEAK_TARGET) -> np.ndarray:
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    if peak < 1e-6:
        return audio
    return (audio * (target / peak)).astype(np.float32)


def _rms_normalize(audio: np.ndarray, target: float = AUDIO_RMS_TARGET) -> np.ndarray:
    """Lift quiet speech without clipping peaks too hard."""
    if audio.size == 0:
        return audio
    rms = float(np.sqrt(np.mean(audio * audio) + 1e-12))
    if rms < 1e-5:
        return audio
    gain = min(target / rms, 12.0)  # cap boost for near-silence
    boosted = audio * gain
    peak = float(np.max(np.abs(boosted)))
    if peak > AUDIO_PEAK_TARGET:
        boosted *= AUDIO_PEAK_TARGET / peak
    return boosted.astype(np.float32)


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
    """Mono → resample → denoise filters → normalize → trim → int16 WAV samples."""
    mono = _to_mono(audio)
    mono = _resample_to_whisper(mono, capture_rate)
    mono = _highpass(mono)
    mono = _pre_emphasize(mono)
    mono = _rms_normalize(mono)
    mono = _peak_normalize(mono)
    mono = _trim_silence(mono)
    # Soft clip residual peaks
    mono = np.tanh(mono * 1.15) / np.tanh(1.15)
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
                        latency="low",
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
