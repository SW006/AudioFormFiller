"""
Step 2: Convert speech to text with Groq Whisper.

Urdu and English are transcribed as separate forced-language passes.
Auto mode runs both and keeps the higher-confidence result.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

from groq import Groq

from config import (
    GROQ_API_KEY,
    WHISPER_INITIAL_PROMPT,
    WHISPER_MODEL,
    WHISPER_PROMPT_EN,
    WHISPER_PROMPT_UR,
)

SpeechLanguage = Literal["ur", "en", "auto"]

LANGUAGE_LABELS: dict[str, str] = {
    "ur": "Urdu",
    "en": "English",
    "auto": "Auto",
}


def _client() -> Groq:
    if not GROQ_API_KEY:
        raise ValueError(
            "GROQ_API_KEY is missing. Add it to your .env file "
            "(see .env.example)."
        )
    return Groq(api_key=GROQ_API_KEY)


def _prompt_for_language(language: str | None) -> str:
    if language == "ur":
        return WHISPER_PROMPT_UR
    if language == "en":
        return WHISPER_PROMPT_EN
    return WHISPER_INITIAL_PROMPT


def _seg_attr(seg, key: str, default=None):
    if isinstance(seg, dict):
        return seg.get(key, default)
    return getattr(seg, key, default)


def _score_result(transcript: str, segments) -> float:
    """Higher is better — logprob minus silence/hallucination penalties."""
    text = (transcript or "").strip()
    if not text:
        return -999.0

    logprobs: list[float] = []
    no_speech: list[float] = []
    ratios: list[float] = []
    for seg in segments or []:
        lp = _seg_attr(seg, "avg_logprob")
        if lp is not None:
            logprobs.append(float(lp))
        ns = _seg_attr(seg, "no_speech_prob")
        if ns is not None:
            no_speech.append(float(ns))
        cr = _seg_attr(seg, "compression_ratio")
        if cr is not None:
            ratios.append(float(cr))

    avg_logprob = sum(logprobs) / len(logprobs) if logprobs else -1.5
    avg_no_speech = sum(no_speech) / len(no_speech) if no_speech else 0.5
    avg_ratio = sum(ratios) / len(ratios) if ratios else 1.0

    if avg_no_speech > 0.7:
        avg_logprob -= 1.5
    if avg_ratio > 2.4:
        avg_logprob -= 1.0

    length_bonus = min(len(text) / 80.0, 0.25)
    return avg_logprob - (1.75 * avg_no_speech) + length_bonus


def _clean_transcript(text: str) -> str:
    text = (text or "").strip()
    if not text:
        return ""
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    words = text.split()
    if len(words) >= 12:
        chunk = " ".join(words[:4]).lower()
        repeats = sum(
            1
            for i in range(0, len(words) - 3, 4)
            if " ".join(words[i : i + 4]).lower() == chunk
        )
        if repeats >= 3 and len(set(w.lower() for w in words)) <= 8:
            return ""
    return text.strip(" \n\t")


def _transcribe_once(
    audio_path: str,
    language: str | None,
) -> tuple[str, float]:
    """One Groq Whisper pass. Returns (transcript, confidence_score)."""
    path = Path(audio_path)
    kwargs: dict = {
        "model": WHISPER_MODEL,
        "prompt": _prompt_for_language(language),
        "response_format": "verbose_json",
        "temperature": 0.0,
    }
    if language:
        kwargs["language"] = language

    with path.open("rb") as audio_file:
        result = _client().audio.transcriptions.create(
            file=(path.name, audio_file.read()),
            **kwargs,
        )

    transcript = _clean_transcript(getattr(result, "text", None) or "")
    segments = getattr(result, "segments", None) or []
    return transcript, _score_result(transcript, segments)


def transcribe_with_language(
    audio_path: str,
    speech_language: SpeechLanguage = "auto",
) -> tuple[str, str]:
    """
    Transcribe audio with an explicit language mode.

    Args:
        audio_path: Path to the WAV/audio file.
        speech_language: ``ur`` / ``en`` force that language; ``auto`` runs
            separate Urdu and English passes and keeps the better one.

    Returns:
        (transcript, language_used) where language_used is ``ur`` or ``en``
        (empty transcript → language_used still reflects the mode tried).
    """
    if speech_language in {"ur", "en"}:
        text, _score = _transcribe_once(audio_path, speech_language)
        return text, speech_language

    # Detect separately: dedicated Urdu pass vs dedicated English pass
    ur_text, ur_score = _transcribe_once(audio_path, "ur")
    en_text, en_score = _transcribe_once(audio_path, "en")

    if not ur_text and not en_text:
        return "", "auto"
    if not en_text:
        return ur_text, "ur"
    if not ur_text:
        return en_text, "en"

    # Close scores → slight Urdu preference for local code-switching
    if ur_score >= en_score - 0.12 and len(ur_text) >= len(en_text) * 0.65:
        return ur_text, "ur"
    if en_score > ur_score:
        return en_text, "en"
    return ur_text, "ur"


def transcribe(audio_path: str, language: str | None = None) -> str:
    """
    Back-compat wrapper.

    ``language`` of ``ur``/``en`` forces that pass; ``None`` uses auto detect.
    """
    mode: SpeechLanguage = "auto"
    if language in {"ur", "en"}:
        mode = language  # type: ignore[assignment]
    text, _used = transcribe_with_language(audio_path, mode)
    return text
