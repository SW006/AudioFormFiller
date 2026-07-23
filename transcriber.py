"""
Step 2: Convert speech to text with Groq Whisper.

Urdu and English are transcribed as separate forced-language passes.
Auto mode runs both, scores them, and uses script cues to pick the better one.
Low-confidence forced passes fall back to the other language.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

from groq import Groq

from config import (
    GROQ_API_KEY,
    WHISPER_INITIAL_PROMPT,
    WHISPER_MIN_ACCEPT_SCORE,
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

_ARABIC_RE = re.compile(r"[\u0600-\u06FF]")
_LATIN_RE = re.compile(r"[A-Za-z]")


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


def _script_bias(text: str) -> float:
    """
    Positive → more Urdu/Arabic script; negative → more Latin.
    Used to break ties in auto mode.
    """
    arabic = len(_ARABIC_RE.findall(text))
    latin = len(_LATIN_RE.findall(text))
    total = arabic + latin
    if total == 0:
        return 0.0
    return (arabic - latin) / total


def _score_result(transcript: str, segments, language: str | None = None) -> float:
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

    if avg_no_speech > 0.65:
        avg_logprob -= 1.2 + (avg_no_speech - 0.65)
    if avg_ratio > 2.4:
        avg_logprob -= 1.0
    if avg_ratio < 0.4 and len(text) > 40:
        avg_logprob -= 0.4

    length_bonus = min(len(text) / 70.0, 0.3)

    # Reward script that matches the forced language
    bias = _script_bias(text)
    script_bonus = 0.0
    if language == "ur":
        script_bonus = 0.18 * max(bias, 0.0)
    elif language == "en":
        script_bonus = 0.18 * max(-bias, 0.0)

    return avg_logprob - (1.6 * avg_no_speech) + length_bonus + script_bonus


def _clean_transcript(text: str) -> str:
    text = (text or "").strip()
    if not text:
        return ""
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    # Drop obvious loop hallucinations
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
    return text.strip(" \n\t.,;:")


def _transcribe_once(
    audio_path: str,
    language: str | None,
) -> tuple[str, float]:
    """One Groq Whisper pass. Returns (transcript, confidence_score)."""
    path = Path(audio_path)
    audio_bytes = path.read_bytes()
    kwargs: dict = {
        "model": WHISPER_MODEL,
        "prompt": _prompt_for_language(language),
        "response_format": "verbose_json",
        "temperature": 0.0,
        "timestamp_granularities": ["segment"],
    }
    if language:
        kwargs["language"] = language

    result = _client().audio.transcriptions.create(
        file=(path.name, audio_bytes, "audio/wav"),
        **kwargs,
    )

    transcript = _clean_transcript(getattr(result, "text", None) or "")
    segments = getattr(result, "segments", None) or []
    return transcript, _score_result(transcript, segments, language)


def _pick_best(
    candidates: list[tuple[str, float, str]],
) -> tuple[str, str]:
    """Pick best (text, lang) using score + script agreement."""
    if not candidates:
        return "", "auto"

    scored: list[tuple[float, str, str]] = []
    for text, score, lang in candidates:
        bias = _script_bias(text)
        adjusted = score
        if lang == "ur":
            adjusted += 0.12 * max(bias, 0.0)
            if bias < -0.55:
                adjusted -= 0.25  # Latin-heavy under Urdu pass → suspicious
        elif lang == "en":
            adjusted += 0.12 * max(-bias, 0.0)
            if bias > 0.55:
                adjusted -= 0.25
        scored.append((adjusted, text, lang))

    scored.sort(key=lambda item: item[0], reverse=True)
    _best_adj, best_text, best_lang = scored[0]
    return best_text, best_lang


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
        text, score = _transcribe_once(audio_path, speech_language)
        # Low confidence → try the other language as a safety net
        if text and score >= WHISPER_MIN_ACCEPT_SCORE:
            return text, speech_language

        other = "en" if speech_language == "ur" else "ur"
        alt_text, alt_score = _transcribe_once(audio_path, other)
        if alt_text and alt_score > score + 0.08:
            return alt_text, other
        if text:
            return text, speech_language
        if alt_text:
            return alt_text, other
        return "", speech_language

    # Auto: dedicated Urdu pass + dedicated English pass
    candidates: list[tuple[str, float, str]] = []
    for lang in ("ur", "en"):
        text, score = _transcribe_once(audio_path, lang)
        if text:
            candidates.append((text, score, lang))

    return _pick_best(candidates)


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
