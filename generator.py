"""
Hybrid document generation: fixed templates + LLM body paragraphs.
Missing optional fields cause their entire template line to be omitted.
"""

from __future__ import annotations

import re
from pathlib import Path

from config import TEMPLATES_DIR, format_display_date, today_iso
from schemas import OMITTABLE_LINE_KEYS, BaseFormSchema


TEMPLATE_FILES = {
    "leave_application_office": "leave_application_office.txt",
    "leave_application_university": "leave_application_university.txt",
    "complaint_letter": "complaint_letter.txt",
    "bank_request_letter": "bank_request_letter.txt",
    "job_application": "job_application.txt",
    "certificate_request": "certificate_request.txt",
}

DATE_KEYS = {
    "start_date",
    "issue_start",
    "period_start",
    "period_end",
    "tenure_start",
    "tenure_end",
    "current_date",
}

# Entire line dropped when this key is blank (labeled optional rows).
LABELED_OPTIONAL = {
    "employee_id",
    "reference_number",
    "cnic",
    "organization_address",
    "contact_number",
    "applicant_address",
}


def load_template(document_type: str) -> str:
    path = TEMPLATES_DIR / TEMPLATE_FILES[document_type]
    return path.read_text(encoding="utf-8")


def _is_blank(value: object) -> bool:
    if value is None:
        return True
    if isinstance(value, str) and not value.strip():
        return True
    if isinstance(value, list) and not value:
        return True
    return False


def _render_value(key: str, value: object) -> str:
    if isinstance(value, list):
        return ", ".join(str(item) for item in value)
    text = str(value)
    if key in DATE_KEYS:
        return format_display_date(text) or text
    return text


def _line_should_omit(line: str, values: dict, omittable: set[str]) -> bool:
    placeholders = re.findall(r"\{(\w+)\}", line)
    if not placeholders:
        return False

    # All placeholders blank → drop the line.
    if all(_is_blank(values.get(p)) for p in placeholders):
        return True

    # Single labeled optional field blank → drop (avoid "Employee ID: ").
    if len(placeholders) == 1:
        key = placeholders[0]
        if key in omittable and _is_blank(values.get(key)):
            return True
        if key in LABELED_OPTIONAL and _is_blank(values.get(key)):
            return True

    # "Department of {department}" with blank department
    if placeholders == ["department"] and _is_blank(values.get("department")):
        return True

    # "…, Semester {semester}" when semester blank — handled by cleanup, keep line
    return False


def _tidy_partial_line(line: str) -> str:
    """Clean artifacts left by blank optional placeholders."""
    # Contact: 0300 |   or   Contact:  | email
    line = re.sub(r"\s*\|\s*$", "", line)
    line = re.sub(r":\s*\|\s*", ": ", line)
    # "Software Engineer, " with missing department
    line = re.sub(r",\s*$", "", line)
    # "BSCS, Semester" with missing semester number already empty → "BSCS, Semester"
    line = re.sub(r",\s*Semester\s*$", "", line)
    # Empty labeled leftovers
    if re.fullmatch(
        r"(Contact|Employee ID|CNIC|Consumer/Reference No):\s*",
        line,
    ):
        return ""
    if re.fullmatch(r"Department of\s*", line):
        return ""
    # Collapse whitespace
    line = re.sub(r"[ \t]{2,}", " ", line).strip()
    return line


def render_document(schema: BaseFormSchema, body_sections: dict[str, str]) -> str:
    template = load_template(schema.document_type)
    values: dict[str, object] = schema.model_dump()
    values["current_date"] = today_iso()
    values.update(body_sections)

    for key in DATE_KEYS:
        if key in values and not _is_blank(values[key]):
            values[key] = _render_value(key, values[key])

    if isinstance(values.get("leave_type"), str):
        values["leave_type"] = str(values["leave_type"]).strip().capitalize()

    omittable = OMITTABLE_LINE_KEYS.get(schema.document_type, set())
    output_lines: list[str] = []

    for raw_line in template.splitlines():
        if not raw_line.strip():
            output_lines.append("")
            continue

        if _line_should_omit(raw_line, values, omittable):
            continue

        had_blank_placeholder = False

        def replacer(match: re.Match[str]) -> str:
            nonlocal had_blank_placeholder
            key = match.group(1)
            value = values.get(key)
            if _is_blank(value):
                had_blank_placeholder = True
                return ""
            return _render_value(key, value)

        filled = re.sub(r"\{(\w+)\}", replacer, raw_line)
        # Only tidy when an optional placeholder was blank (keep "Yours sincerely,")
        if had_blank_placeholder:
            filled = _tidy_partial_line(filled)
        else:
            filled = filled.rstrip()

        if not filled.strip():
            continue

        output_lines.append(filled)

    text = "\n".join(output_lines)
    text = re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"
    return text


def save_document(text: str, filename: str) -> Path:
    from config import OUTPUT_DIR

    path = OUTPUT_DIR / filename
    path.write_text(text, encoding="utf-8")
    return path
