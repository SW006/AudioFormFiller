"""
Context-aware document-type classification.

Combines keyword/context heuristics (Urdu-English code-switch friendly)
with the LLM classifier so the right form is chosen from speech meaning.
"""

from __future__ import annotations

import re
from collections import defaultdict


# Cue phrases → document type. Weights are additive; stronger cues win.
# Designed for Pakistani Urdu/English mixed speech.
TYPE_CUES: dict[str, list[tuple[str, float]]] = {
    "leave_application_university": [
        (r"\b(student|semester|roll\s*no|roll\s*number|class\s*teacher|hod|head of department)\b", 2.5),
        (r"\b(university|college|school|campus|coursework|lecture|class)\b", 2.0),
        (r"\b(program|degree|matriculation|assignment)\b", 1.5),
        (r"\b(sir|madam)\b.*\b(application|leave|chutti)\b", 1.5),
        (r"\b(class|lecture)\b.*\b(attend|nahi|miss)\b", 2.0),
        (r"\b(roll|semester)\b", 1.5),
    ],
    "leave_application_office": [
        (r"\b(manager|employee\s*id|office|company|boss|hr)\b", 2.5),
        (r"\b(designation|department|colleague|handover|pending\s*tasks)\b", 2.0),
        (r"\b(casual\s*leave|sick\s*leave|annual\s*leave|earned\s*leave)\b", 2.0),
        (r"\b(chutti|leave)\b.*\b(manager|office|company|boss)\b", 2.5),
        (r"\b(family)\b.*\b(chutti|leave)\b", 1.0),
        (r"\b(chutti|leave)\b", 0.8),
    ],
    "complaint_letter": [
        (r"\b(complaint|complain|shikayat)\b", 3.0),
        (r"\b(utility|provider|service\s*provider)\b", 2.0),
        (r"\b(load\s*shedding|loadshedding|outage|no\s*electricity|bijli|gas\s*pressure)\b", 2.5),
        (r"\b(internet|wifi|connection)\b.*\b(down|slow|issue|problem)\b", 2.0),
        (r"\b(consumer\s*(number|no)|reference\s*(number|no))\b", 2.0),
        (r"\b(area|block)\b.*\b(load|bijli|gas|water|service)\b", 1.5),
    ],
    "bank_request_letter": [
        (r"\b(bank)\b", 2.5),
        (r"\b(account\s*(statement|number|no)|cheque\s*book|atm\s*card|account\s*closure)\b", 3.0),
        (r"\b(branch\s*manager|branch)\b", 1.5),
        (r"\b(cnic)\b.*\b(account|bank)\b", 1.5),
        (r"\b(statement)\b.*\b(account)\b", 2.0),
    ],
    "job_application": [
        (r"\b(job\s*application|cover\s*letter|apply|applying|hiring)\b", 3.0),
        (r"\b(position|vacancy|role|junior|senior|intern)\b", 2.0),
        (r"\b(resume|cv|interview)\b", 2.0),
        (r"\b(ke\s*liye)\b.*\b(job|position|apply)\b", 2.0),
    ],
    "certificate_request": [
        (r"\b(experience\s*(letter|certificate)|character\s*certificate|noc)\b", 3.5),
        (r"\b(certificate|letter)\b.*\b(experience|character|noc)\b", 3.0),
        (r"\b(former\s*employee|pichle\s*(office|company)|previous\s*(job|employer|company))\b", 2.5),
        (r"\b(tenure|served|worked)\b.*\b(from|se)\b", 1.5),
        (r"\b(experience)\b.*\b(chahiye|request|letter)\b", 2.5),
    ],
}


def _normalize(text: str) -> str:
    text = text.lower().replace("’", "'")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def score_document_types(utterance: str) -> dict[str, float]:
    """Return heuristic scores per document type from speech cues."""
    text = _normalize(utterance)
    scores: dict[str, float] = defaultdict(float)

    for doc_type, cues in TYPE_CUES.items():
        for pattern, weight in cues:
            if re.search(pattern, text, flags=re.IGNORECASE):
                scores[doc_type] += weight

    # Soft conflict resolution between the two leave forms
    uni = scores.get("leave_application_university", 0.0)
    office = scores.get("leave_application_office", 0.0)
    if uni > 0 and office > 0:
        if uni >= office:
            scores["leave_application_office"] *= 0.35
        else:
            scores["leave_application_university"] *= 0.35

    # Job application vs certificate: "experience" alone is ambiguous
    if scores.get("job_application", 0) and scores.get("certificate_request", 0):
        if re.search(r"\b(experience\s*(letter|certificate)|pichle\s*office|former)\b", text):
            scores["job_application"] *= 0.4
        elif re.search(r"\b(job|apply|position|vacancy|cover\s*letter)\b", text):
            scores["certificate_request"] *= 0.4

    return dict(scores)


def top_heuristic(utterance: str) -> tuple[str | None, float, dict[str, float]]:
    """Return (best_type, score, all_scores) or (None, 0, {}) if no cues."""
    scores = score_document_types(utterance)
    if not scores:
        return None, 0.0, {}
    best_type = max(scores, key=scores.get)
    best_score = scores[best_type]
    # Require a minimum signal; weak "chutti" alone is not enough
    if best_score < 1.5:
        return None, best_score, scores
    return best_type, best_score, scores


def heuristic_hint_block(utterance: str) -> str:
    """Short hint block to inject into the LLM classify prompt."""
    best, score, scores = top_heuristic(utterance)
    if not scores:
        return "Heuristic cues: none strong enough."
    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    lines = ", ".join(f"{t}={s:.1f}" for t, s in ranked[:4])
    lead = f"top={best} ({score:.1f})" if best else "no clear top"
    return f"Heuristic cues ({lead}): {lines}"
