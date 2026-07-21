"""
Groq helpers: classify document type, extract fields, clarify, generate body text.
"""

from __future__ import annotations

import json
import re
from typing import Any

from groq import Groq

from config import (
    GROQ_API_KEY,
    LLM_MODEL,
    build_body_prompt,
    build_classify_prompt,
    build_extract_prompt,
    build_field_update_prompt,
    build_voice_edit_prompt,
    dumps_compact,
    schema_fields_for_prompt,
)
from classifier import heuristic_hint_block, top_heuristic
from extraction import enrich_extracted_fields
from schemas import BaseFormSchema, merge_fields, parse_extracted_fields


ALLOWED_DOC_TYPES = {
    "leave_application_office",
    "leave_application_university",
    "complaint_letter",
    "bank_request_letter",
    "job_application",
    "certificate_request",
    "unknown",
}


def _client() -> Groq:
    if not GROQ_API_KEY:
        raise ValueError(
            "GROQ_API_KEY is missing. Add it to your .env file "
            "(see .env.example)."
        )
    return Groq(api_key=GROQ_API_KEY)


def _complete_chat(
    system_prompt: str,
    user_prompt: str,
    *,
    temperature: float = 0.2,
    max_tokens: int = 1024,
) -> str:
    completion = _client().chat.completions.create(
        model=LLM_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=temperature,
        max_tokens=max_tokens,
    )
    return completion.choices[0].message.content or ""


def _parse_json_object(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        data = json.loads(cleaned)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if match:
        data = json.loads(match.group(0))
        if isinstance(data, dict):
            return data
    raise ValueError(f"Could not parse JSON from model response: {text[:200]}")


def classify_document(utterance: str) -> tuple[str, float]:
    """
    Return (document_type, confidence).

    Uses LLM classification grounded by speech-context heuristics so similar
    forms (office vs university leave, job vs certificate) are disambiguated.
    """
    hint = heuristic_hint_block(utterance)
    heur_type, heur_score, _scores = top_heuristic(utterance)

    try:
        raw = _complete_chat(
            build_classify_prompt(),
            (
                f"Utterance:\n{utterance}\n\n"
                f"{hint}\n\n"
                "Classify the utterance. If heuristics suggest a type and the "
                "utterance meaning agrees, prefer that type."
            ),
            temperature=0.0,
            max_tokens=200,
        )
        data = _parse_json_object(raw)
        doc_type = str(data.get("document_type", "unknown")).strip()
        confidence = float(data.get("confidence", 0.0))
    except (ValueError, TypeError, json.JSONDecodeError):
        doc_type, confidence = "unknown", 0.0

    if doc_type not in ALLOWED_DOC_TYPES:
        doc_type, confidence = "unknown", 0.0

    # If LLM is unsure but heuristics have a clear winner, trust speech cues.
    if doc_type == "unknown" and heur_type and heur_score >= 2.0:
        return heur_type, min(0.75 + min(heur_score, 4.0) * 0.05, 0.92)

    # If LLM picked a type with low confidence but heuristics strongly agree, boost.
    if (
        doc_type != "unknown"
        and heur_type == doc_type
        and heur_score >= 2.0
        and confidence < 0.6
    ):
        return doc_type, max(confidence, 0.72)

    # Leave-type conflict: if LLM says office but student cues dominate, override.
    if (
        doc_type == "leave_application_office"
        and heur_type == "leave_application_university"
        and heur_score >= 2.5
    ):
        return "leave_application_university", max(confidence, 0.8)

    if (
        doc_type == "leave_application_university"
        and heur_type == "leave_application_office"
        and heur_score >= 2.5
    ):
        return "leave_application_office", max(confidence, 0.8)

    # Job vs certificate conflict using tenure/past-employer cues
    if (
        doc_type == "job_application"
        and heur_type == "certificate_request"
        and heur_score >= 2.5
    ):
        return "certificate_request", max(confidence, 0.8)

    if doc_type == "unknown" or confidence < 0.55:
        # Slightly softer floor when heuristics weakly support LLM choice
        if doc_type != "unknown" and heur_type == doc_type and heur_score >= 1.5:
            return doc_type, max(confidence, 0.62)
        return "unknown", confidence

    return doc_type, confidence


def extract_fields(document_type: str, utterance: str) -> BaseFormSchema:
    """Extract English form fields from the spoken utterance (Urdu/English)."""
    fields = schema_fields_for_prompt(document_type)
    raw = _complete_chat(
        build_extract_prompt(document_type, fields),
        (
            f"Utterance (extract ALL facts from this first message):\n{utterance}\n\n"
            "Fill every field supported by the utterance. "
            "For certificate requests: speaker's job title → former_designation; "
            "company name → organization_name; letter type → certificate_type."
        ),
        temperature=0.0,
        max_tokens=1024,
    )
    try:
        data = _parse_json_object(raw)
    except ValueError:
        data = {}
    data.pop("document_type", None)
    data.pop("current_date", None)
    data = enrich_extracted_fields(document_type, utterance, data)
    return parse_extracted_fields(document_type, data)


def update_field_from_reply(
    schema: BaseFormSchema,
    field_name: str,
    reply: str,
    *,
    original_utterance: str = "",
) -> BaseFormSchema:
    """
    Update the pending field from a clarification reply.

    Also merges any other optional/required fields the user mentioned in the
    same reply (e.g. name + designation, or employee ID as an extra detail).
    """
    raw = _complete_chat(
        build_field_update_prompt(field_name),
        f"User reply:\n{reply}",
        temperature=0.0,
        max_tokens=512,
    )
    try:
        data = _parse_json_object(raw)
    except ValueError:
        data = {}
    data.pop("document_type", None)
    data.pop("current_date", None)

    # Keep only keys that exist on this schema
    allowed = set(schema.model_fields)
    data = {k: v for k, v in data.items() if k in allowed}

    schema = merge_fields(schema, data)

    # Freeform extras / multi-field replies (e.g. "add employee ID C1.0")
    try:
        schema = apply_voice_edits(schema, reply)
    except (ValueError, TypeError, json.JSONDecodeError):
        pass

    if original_utterance:
        enriched = enrich_extracted_fields(
            schema.document_type,
            original_utterance,
            schema.model_dump(),
        )
        schema = parse_extracted_fields(schema.document_type, enriched)
    return schema


def apply_extra_details(schema: BaseFormSchema, utterance: str) -> BaseFormSchema:
    """Merge optional / freeform extra details into any matching form fields."""
    schema = apply_voice_edits(schema, utterance)
    enriched = enrich_extracted_fields(
        schema.document_type,
        utterance,
        schema.model_dump(),
    )
    return parse_extracted_fields(schema.document_type, enriched)


def apply_voice_edits(schema: BaseFormSchema, utterance: str) -> BaseFormSchema:
    """Merge freeform spoken corrections / optional details into the schema."""
    fields = schema_fields_for_prompt(schema.document_type)
    current = {
        k: v
        for k, v in schema.model_dump().items()
        if v not in (None, "", [])
    }
    raw = _complete_chat(
        build_voice_edit_prompt(schema.document_type, fields, dumps_compact(current)),
        (
            f"Spoken correction or extra detail:\n{utterance}\n\n"
            "Map every fact the user gave onto the allowed fields above "
            "(including optional ones like employee_id, department, contact_number)."
        ),
        temperature=0.0,
        max_tokens=512,
    )
    try:
        data = _parse_json_object(raw)
    except ValueError:
        data = {}
    data.pop("document_type", None)
    data.pop("current_date", None)
    allowed = set(schema.model_fields)
    data = {k: v for k, v in data.items() if k in allowed}
    return merge_fields(schema, data)


def generate_body_sections(schema: BaseFormSchema) -> dict[str, str]:
    payload = {
        k: v
        for k, v in schema.model_dump().items()
        if v not in (None, "", [])
    }
    raw = _complete_chat(
        build_body_prompt(schema.document_type, dumps_compact(payload)),
        "Write the body paragraph(s).",
        temperature=0.4,
        max_tokens=700,
    )
    data = _parse_json_object(raw)
    if schema.document_type == "job_application":
        return {
            "body_paragraph_intro": str(data.get("body_paragraph_intro", "")).strip(),
            "body_paragraph_qualifications": str(
                data.get("body_paragraph_qualifications", "")
            ).strip(),
        }
    return {"body_paragraph": str(data.get("body_paragraph", "")).strip()}
