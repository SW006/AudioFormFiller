"""
Post-LLM enrichment so the first spoken utterance fills English form fields.

Handles Urdu script + Roman Urdu cues the model sometimes skips
(e.g. انجینئر → former_designation).
"""

from __future__ import annotations

import re
from typing import Any


def _clean_empty(data: dict[str, Any]) -> dict[str, Any]:
    cleaned: dict[str, Any] = {}
    for key, value in data.items():
        if value is None:
            continue
        if isinstance(value, str) and not value.strip():
            continue
        if isinstance(value, list) and not value:
            continue
        cleaned[key] = value.strip() if isinstance(value, str) else value
    return cleaned


def _has(data: dict[str, Any], key: str) -> bool:
    value = data.get(key)
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, list):
        return bool(value)
    return True


def _set_if_missing(data: dict[str, Any], key: str, value: str | None) -> None:
    if value and not _has(data, key):
        data[key] = value


def _normalize_certificate_type(text: str, current: str | None) -> str | None:
    if current and current.strip():
        lowered = current.lower()
        if "experience" in lowered:
            return "Experience Certificate"
        if "character" in lowered:
            return "Character Certificate"
        if "noc" in lowered:
            return "NOC"
        return current.strip()

    # Misheard "acceptance" / ایکسیپٹنس / experience letter from past company
    if re.search(
        r"(experience|acceptance|acceptens|ایکسیپٹنس|تجربہ|experience\s*letter|"
        r"experience\s*certificate|ایکسپیرینس)",
        text,
        re.I,
    ):
        return "Experience Certificate"
    if re.search(r"(character\s*certificate|کردار)", text, re.I):
        return "Character Certificate"
    if re.search(r"\bnoc\b|نوک", text, re.I):
        return "NOC"
    return None


def _extract_former_designation(text: str) -> str | None:
    """Pull job title the speaker held (not the letter recipient)."""
    # Urdu: سوپروائزر / انجینئر patterns
    urdu_titles = []
    if re.search(r"سوپروائزر|سپروائزر|supervisor", text, re.I):
        urdu_titles.append("Supervisor")
    if re.search(r"انجینئر|انجینیر|engineer", text, re.I):
        urdu_titles.append("Engineer")
    if re.search(r"سافٹ ویئر\s*انجینئر|software\s*engineer", text, re.I):
        return "Software Engineer"
    if re.search(r"مینیجر|manager", text, re.I) and re.search(
        r"(کام کیا|worked|tha|تھا|تھی)", text, re.I
    ):
        urdu_titles.append("Manager")

    if urdu_titles:
        # Prefer "Supervisor / Engineer" style when both said
        return " / ".join(dict.fromkeys(urdu_titles))

    # English-ish: "I worked as a X"
    match = re.search(
        r"(?:worked as|as a|as an|kam kiya|کا کام کیا)\s+([A-Za-z][A-Za-z /-]{2,40})",
        text,
        re.I,
    )
    if match:
        title = match.group(1).strip(" .,")
        title = re.split(r"\b(at|from|for|in|se|at)\b", title, maxsplit=1)[0].strip()
        if title and title.lower() not in {"hr", "manager"}:  # avoid recipient
            return title.title()
    return None


def _extract_organization(text: str) -> str | None:
    # "پچھلی کمپنی ، رور گرافٹ سے" / "previous company X"
    patterns = [
        r"پچھلی\s*کمپنی\s*[,،]?\s*([^\n۔.]{2,40}?)\s*سے",
        r"(?:previous|former|pichli|pichle)\s+(?:company|office)\s*[,:]?\s*([A-Za-z0-9][A-Za-z0-9 .&-]{1,40})",
        r"(?:company|کمپنی)\s*[,،]?\s*([A-Za-z\u0600-\u06FF][A-Za-z0-9\u0600-\u06FF .&-]{1,40}?)\s*سے",
        r"from\s+([A-Za-z][A-Za-z0-9 .&-]{1,40})",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.I)
        if match:
            name = match.group(1).strip(" .,،")
            # Drop filler words
            name = re.sub(r"^(se|from|کی|کا)\s+", "", name, flags=re.I)
            if len(name) >= 2:
                return name
    return None


def _extract_duration_years(text: str) -> str | None:
    match = re.search(r"(دو|تین|چار|پانچ|ایک|1|2|3|4|5|do|teen|char|ek)\s*(سال|saal|years?)", text, re.I)
    if not match:
        return None
    word = match.group(1).lower()
    mapping = {
        "ایک": "1",
        "ek": "1",
        "1": "1",
        "دو": "2",
        "do": "2",
        "2": "2",
        "تین": "3",
        "teen": "3",
        "3": "3",
        "چار": "4",
        "char": "4",
        "4": "4",
        "پانچ": "5",
        "5": "5",
    }
    years = mapping.get(word)
    if years:
        return f"{years} years"
    return None


def enrich_certificate_fields(utterance: str, data: dict[str, Any]) -> dict[str, Any]:
    text = utterance
    data = _clean_empty(data)

    _set_if_missing(data, "certificate_type", _normalize_certificate_type(text, data.get("certificate_type")))
    _set_if_missing(data, "former_designation", _extract_former_designation(text))
    _set_if_missing(data, "organization_name", _extract_organization(text))

    # Never keep hallucinated bare years like "2000" without month when user only said "2 years"
    tenure_start = data.get("tenure_start")
    if isinstance(tenure_start, str) and re.fullmatch(r"19\d{2}|20\d{2}", tenure_start.strip()):
        if not re.search(rf"\b{re.escape(tenure_start.strip())}\b", text):
            data.pop("tenure_start", None)

    tenure_end = data.get("tenure_end")
    if isinstance(tenure_end, str) and re.fullmatch(r"19\d{2}|20\d{2}", tenure_end.strip()):
        if not re.search(rf"\b{re.escape(tenure_end.strip())}\b", text):
            data.pop("tenure_end", None)

    # If model wrongly put the speaker's job title into recipient_designation, move it
    recip = str(data.get("recipient_designation", "") or "")
    if recip and re.search(r"engineer|supervisor|انجینئر|سوپروائزر", recip, re.I):
        if not _has(data, "former_designation"):
            data["former_designation"] = recip
        data.pop("recipient_designation", None)

    # Store spoken duration as purpose hint only if purpose empty
    duration = _extract_duration_years(text)
    if duration and not _has(data, "purpose"):
        data["purpose"] = f"new employment process (served {duration})"

    return data


def enrich_extracted_fields(document_type: str, utterance: str, data: dict[str, Any]) -> dict[str, Any]:
    data = _clean_empty(data)
    if document_type == "certificate_request":
        return enrich_certificate_fields(utterance, data)

    # Optional employee / employer ID if spoken and schema uses it
    if not _has(data, "employee_id"):
        eid = _extract_employee_id(utterance)
        if eid:
            data["employee_id"] = eid

    # Generic: map common leave / role words if missing
    if document_type == "leave_application_office":
        if not _has(data, "reason"):
            if re.search(r"shaadi|شادی|wedding", utterance, re.I):
                data["reason"] = "sister's wedding" if re.search(r"sister|بہن", utterance, re.I) else "wedding"
            elif re.search(r"bukhar|بخار|fever", utterance, re.I):
                data["reason"] = "fever"
        if not _has(data, "leave_type"):
            if re.search(r"bukhar|بخار|fever|sick|بیمار", utterance, re.I):
                data["leave_type"] = "sick"
            elif re.search(r"shaadi|شادی|wedding|casual", utterance, re.I):
                data["leave_type"] = "casual"
        if not _has(data, "duration"):
            m = re.search(r"(ایک|دو|تین|چار|پانچ|1|2|3|4|5|ek|do|teen)\s*(دن|din|days?)", utterance, re.I)
            if m:
                num = {"ایک": "1", "ek": "1", "دو": "2", "do": "2", "تین": "3", "teen": "3",
                       "چار": "4", "پانچ": "5"}.get(m.group(1).lower(), m.group(1))
                data["duration"] = f"{num} days"

    if document_type == "leave_application_university":
        if not _has(data, "reason") and re.search(r"bukhar|بخار|fever", utterance, re.I):
            data["reason"] = "fever"
        if not _has(data, "duration") and re.search(r"(ایک|ek|1)\s*(دن|din|day)", utterance, re.I):
            data["duration"] = "1 day"

    return data


def _extract_employee_id(text: str) -> str | None:
    match = re.search(
        r"(?:employee|employer|emp(?:loyee)?)\s*(?:id|ID|number|no\.?)\s*[,:#\-]?\s*"
        r"([A-Za-z0-9][A-Za-z0-9.\-/]{0,24})",
        text,
        re.I,
    )
    if match:
        return match.group(1).strip(" .,")
    match = re.search(
        r"\b(?:id|ID)\s*[,:#\-]?\s*([A-Za-z]\d[\w.\-/]{0,20}|\d[\w.\-/]{1,20})\b",
        text,
    )
    if match and re.search(r"(employee|employer|emp|staff|add\s+my)", text, re.I):
        return match.group(1).strip(" .,")
    return None


def summarize_extracted(
    document_type: str,
    data: dict[str, Any],
    lang: str = "en",
) -> str:
    """Short summary of fields taken from the first utterance (UI language)."""
    from messages import msg_captured_intro, msg_no_fields_captured

    ui = "ur" if lang == "ur" else "en"
    interesting = {
        k: v
        for k, v in data.items()
        if k != "document_type" and v not in (None, "", [])
    }
    if not interesting:
        return msg_no_fields_captured(ui)  # type: ignore[arg-type]

    lines = [msg_captured_intro(ui)]  # type: ignore[arg-type]
    for key, value in interesting.items():
        if isinstance(value, list):
            shown = ", ".join(str(x) for x in value)
        else:
            shown = str(value)
        label = key.replace("_", " ").title()
        lines.append(f"- **{label}:** {shown}")
    return "\n".join(lines)
