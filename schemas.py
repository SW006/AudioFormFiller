"""
Pydantic field schemas for the six Voice Form Filler document types.
"""

from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator


DocumentType = Literal[
    "leave_application_office",
    "leave_application_university",
    "complaint_letter",
    "bank_request_letter",
    "job_application",
    "certificate_request",
    "unknown",
]

DOCUMENT_TYPE_LABELS: dict[str, str] = {
    "leave_application_office": "Leave Application (Office)",
    "leave_application_university": "Leave Application (University / School)",
    "complaint_letter": "Complaint Letter (Utility / Service)",
    "bank_request_letter": "Bank Request Letter (Account Services)",
    "job_application": "Job Application / Cover Letter",
    "certificate_request": "Character / Experience Certificate Request",
}

# Lines that should be dropped entirely when their key field is empty.
OMITTABLE_LINE_KEYS: dict[str, set[str]] = {
    "leave_application_office": {"employee_id", "department", "contact_number"},
    "leave_application_university": {"department", "semester"},
    "complaint_letter": {"reference_number", "organization_address"},
    "bank_request_letter": {"cnic", "contact_number"},
    "job_application": {"applicant_address"},
    "certificate_request": {"employee_id", "email"},
}


class BaseFormSchema(BaseModel):
    """Shared helpers for missing-field detection."""

    document_type: DocumentType

    def missing_required_fields(self) -> list[str]:
        raise NotImplementedError

    def to_template_values(self) -> dict[str, Any]:
        return self.model_dump(exclude_none=True)


class LeaveApplicationOffice(BaseFormSchema):
    document_type: Literal["leave_application_office"] = "leave_application_office"
    applicant_name: Optional[str] = None
    applicant_designation: Optional[str] = None
    department: Optional[str] = None
    employee_id: Optional[str] = None
    recipient_name: Optional[str] = None
    recipient_designation: Optional[str] = None
    company_name: Optional[str] = None
    leave_type: Optional[str] = None
    start_date: Optional[str] = None
    duration: Optional[str] = None
    reason: Optional[str] = None
    contact_number: Optional[str] = None

    def missing_required_fields(self) -> list[str]:
        required = [
            "applicant_name",
            "applicant_designation",
            "recipient_name",
            "recipient_designation",
            "company_name",
            "leave_type",
            "start_date",
            "duration",
            "reason",
        ]
        return [f for f in required if not getattr(self, f)]


class LeaveApplicationUniversity(BaseFormSchema):
    document_type: Literal["leave_application_university"] = "leave_application_university"
    student_name: Optional[str] = None
    roll_number: Optional[str] = None
    program: Optional[str] = None
    semester: Optional[str] = None
    institution_name: Optional[str] = None
    department: Optional[str] = None
    recipient_designation: Optional[str] = None
    recipient_salutation: Optional[str] = None
    start_date: Optional[str] = None
    duration: Optional[str] = None
    reason: Optional[str] = None

    def missing_required_fields(self) -> list[str]:
        required = [
            "student_name",
            "roll_number",
            "program",
            "institution_name",
            "recipient_designation",
            "recipient_salutation",
            "start_date",
            "duration",
            "reason",
        ]
        return [f for f in required if not getattr(self, f)]


class ComplaintLetter(BaseFormSchema):
    document_type: Literal["complaint_letter"] = "complaint_letter"
    complainant_name: Optional[str] = None
    address: Optional[str] = None
    reference_number: Optional[str] = None
    contact_number: Optional[str] = None
    organization_name: Optional[str] = None
    recipient_designation: Optional[str] = None
    organization_address: Optional[str] = None
    complaint_subject: Optional[str] = None
    issue_description: Optional[str] = None
    issue_start: Optional[str] = None

    def missing_required_fields(self) -> list[str]:
        required = [
            "complainant_name",
            "address",
            "contact_number",
            "organization_name",
            "recipient_designation",
            "complaint_subject",
            "issue_description",
        ]
        return [f for f in required if not getattr(self, f)]


class BankRequestLetter(BaseFormSchema):
    document_type: Literal["bank_request_letter"] = "bank_request_letter"
    account_holder_name: Optional[str] = None
    account_number: Optional[str] = None
    cnic: Optional[str] = None
    contact_number: Optional[str] = None
    bank_name: Optional[str] = None
    branch_name: Optional[str] = None
    request_type: Optional[str] = None
    period_start: Optional[str] = None
    period_end: Optional[str] = None
    purpose: Optional[str] = None

    @field_validator("request_type")
    @classmethod
    def normalize_request_type(cls, value: Optional[str]) -> Optional[str]:
        return value.strip() if isinstance(value, str) else value

    def _is_statement_request(self) -> bool:
        if not self.request_type:
            return False
        return "statement" in self.request_type.lower()

    def missing_required_fields(self) -> list[str]:
        required = [
            "account_holder_name",
            "account_number",
            "bank_name",
            "branch_name",
            "request_type",
        ]
        missing = [f for f in required if not getattr(self, f)]
        if self._is_statement_request():
            if not self.period_start:
                missing.append("period_start")
            if not self.period_end:
                missing.append("period_end")
        return missing

    @model_validator(mode="after")
    def validate_conditional_periods(self) -> "BankRequestLetter":
        # Soft validation only — missing fields drive clarification, not hard fail.
        return self


class JobApplication(BaseFormSchema):
    document_type: Literal["job_application"] = "job_application"
    applicant_name: Optional[str] = None
    applicant_address: Optional[str] = None
    email: Optional[str] = None
    contact_number: Optional[str] = None
    company_name: Optional[str] = None
    recipient_designation: Optional[str] = None
    position_title: Optional[str] = None
    education: Optional[str] = None
    experience_highlights: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)

    def missing_required_fields(self) -> list[str]:
        required = [
            "applicant_name",
            "email",
            "contact_number",
            "company_name",
            "recipient_designation",
            "position_title",
            "education",
        ]
        missing = [f for f in required if not getattr(self, f)]
        if not self.experience_highlights:
            missing.append("experience_highlights")
        return missing


class CertificateRequest(BaseFormSchema):
    document_type: Literal["certificate_request"] = "certificate_request"
    applicant_name: Optional[str] = None
    certificate_type: Optional[str] = None
    organization_name: Optional[str] = None
    recipient_designation: Optional[str] = None
    former_designation: Optional[str] = None
    tenure_start: Optional[str] = None
    tenure_end: Optional[str] = None
    employee_id: Optional[str] = None
    purpose: Optional[str] = None
    contact_number: Optional[str] = None
    email: Optional[str] = None

    def missing_required_fields(self) -> list[str]:
        required = [
            "applicant_name",
            "certificate_type",
            "organization_name",
            "recipient_designation",
            "former_designation",
            "tenure_start",
            "tenure_end",
            "contact_number",
        ]
        return [f for f in required if not getattr(self, f)]


SCHEMA_BY_TYPE: dict[str, type[BaseFormSchema]] = {
    "leave_application_office": LeaveApplicationOffice,
    "leave_application_university": LeaveApplicationUniversity,
    "complaint_letter": ComplaintLetter,
    "bank_request_letter": BankRequestLetter,
    "job_application": JobApplication,
    "certificate_request": CertificateRequest,
}


def create_empty_schema(document_type: str) -> BaseFormSchema:
    model = SCHEMA_BY_TYPE[document_type]
    return model(document_type=document_type)  # type: ignore[call-arg]


def parse_extracted_fields(document_type: str, data: dict[str, Any]) -> BaseFormSchema:
    model = SCHEMA_BY_TYPE[document_type]
    payload = {**data, "document_type": document_type}
    return model.model_validate(payload)


def merge_fields(existing: BaseFormSchema, updates: dict[str, Any]) -> BaseFormSchema:
    current = existing.model_dump()
    for key, value in updates.items():
        if key == "document_type" or value is None:
            continue
        if isinstance(value, str) and not value.strip():
            continue
        if isinstance(value, list) and not value:
            continue
        current[key] = value
    return parse_extracted_fields(existing.document_type, current)
