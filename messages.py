"""
UI/Q&A chat messages in Urdu or English (not both).

Language follows the microphone speech-language selector.
The final downloaded letter stays English-only.
"""

from __future__ import annotations

from typing import Literal

UiLang = Literal["ur", "en"]
Pair = tuple[str, str]  # (urdu, english)


def resolve_ui_language(
    speech_language: str | None = None,
    last_detected: str | None = None,
) -> UiLang:
    """
    Map speech mode to chat UI language.

    - ``ur`` / ``en`` → that language
    - ``auto`` → last detected transcript language, else English
    """
    if speech_language in {"ur", "en"}:
        return speech_language  # type: ignore[return-value]
    if last_detected in {"ur", "en"}:
        return last_detected  # type: ignore[return-value]
    return "en"


def localize(urdu: str, english: str, lang: UiLang = "en") -> str:
    """Return a single-language string."""
    return (urdu if lang == "ur" else english).strip()


def localize_pair(pair: Pair, lang: UiLang = "en") -> str:
    return localize(pair[0], pair[1], lang)


# Clarification questions — (Urdu, English)
FIELD_QUESTIONS: dict[str, Pair] = {
    "applicant_name": (
        "آپ کا پورا نام کیا ہے؟",
        "What is your full name?",
    ),
    "applicant_designation": (
        "آپ کا عہدہ / ڈیزگنیشن کیا ہے؟",
        "What is your job title or designation?",
    ),
    "department": (
        "آپ کس ڈیپارٹمنٹ میں ہیں؟",
        "Which department are you in?",
    ),
    "employee_id": (
        "آپ کی ایمپلائی آئی ڈی کیا ہے؟",
        "What is your employee ID?",
    ),
    "recipient_name": (
        "خط کس کے نام پر لکھا جائے؟ (نام بتائیں)",
        "Who should this letter be addressed to (name)?",
    ),
    "recipient_designation": (
        "وصول کنندہ کا عہدہ کیا ہے؟",
        "What is the recipient's designation?",
    ),
    "company_name": (
        "کمپنی کا نام کیا ہے؟",
        "What is the company name?",
    ),
    "leave_type": (
        "چھٹی کیسی ہے — casual، sick، یا annual؟",
        "Is this casual, sick, or annual leave?",
    ),
    "start_date": (
        "چھٹی کی شروع تاریخ کیا ہے؟",
        "What is the leave start date?",
    ),
    "duration": (
        "چھٹی کتنے دن کی ہے؟",
        "How long is the leave?",
    ),
    "reason": (
        "چھٹی کی وجہ کیا ہے؟",
        "What is the reason for leave?",
    ),
    "contact_number": (
        "رابطہ نمبر کیا ہے؟",
        "What contact number should we include?",
    ),
    "student_name": (
        "آپ کا پورا نام کیا ہے؟",
        "What is your full name?",
    ),
    "roll_number": (
        "آپ کا رول نمبر کیا ہے؟",
        "What is your roll number?",
    ),
    "program": (
        "آپ کس پروگرام میں ہیں؟",
        "Which program are you enrolled in?",
    ),
    "semester": (
        "آپ کس سمسٹر میں ہیں؟",
        "Which semester are you in?",
    ),
    "institution_name": (
        "یونیورسٹی / ادارے کا نام کیا ہے؟",
        "What is the name of your institution?",
    ),
    "recipient_salutation": (
        "خط میں Sir، Madam، یا Sir/Madam لکھا جائے؟",
        "Should the letter say Sir, Madam, or Sir/Madam?",
    ),
    "complainant_name": (
        "آپ کا پورا نام کیا ہے؟",
        "What is your full name?",
    ),
    "address": (
        "آپ کا پورا پتہ کیا ہے؟",
        "What is your full address?",
    ),
    "reference_number": (
        "کنزیومر / ریفرنس نمبر کیا ہے؟",
        "What is your consumer or reference number?",
    ),
    "organization_name": (
        "شکایت کس ادارے کو بھیجنی ہے؟",
        "Which organization are you complaining to?",
    ),
    "organization_address": (
        "ادارے کا پتہ کیا ہے؟",
        "What is the organization's address?",
    ),
    "complaint_subject": (
        "شکایت کا مختصر موضوع کیا ہے؟",
        "In a short phrase, what is the complaint about?",
    ),
    "issue_description": (
        "مسئلہ مختصر طور پر بیان کریں۔",
        "Please briefly describe the issue.",
    ),
    "issue_start": (
        "مسئلہ کب سے شروع ہوا؟",
        "When did the issue start?",
    ),
    "account_holder_name": (
        "اکاؤنٹ ہولڈر کا پورا نام کیا ہے؟",
        "What is the account holder's full name?",
    ),
    "account_number": (
        "اکاؤنٹ نمبر کیا ہے؟ ہندسے صاف بولیں۔",
        "What is your account number? Please speak the digits clearly.",
    ),
    "cnic": (
        "آپ کا CNIC نمبر کیا ہے؟",
        "What is your CNIC number?",
    ),
    "bank_name": (
        "کس بینک کے لیے خط چاہیے؟",
        "Which bank is this for?",
    ),
    "branch_name": (
        "برانچ کا نام کیا ہے؟",
        "Which branch?",
    ),
    "request_type": (
        "کیا چاہیے — account statement، cheque book، ATM card، یا account closure؟",
        "What do you need — account statement, cheque book, ATM card replacement, or account closure?",
    ),
    "period_start": (
        "بیان کی شروع تاریخ کیا ہے؟",
        "What is the statement period start date?",
    ),
    "period_end": (
        "بیان کی آخری تاریخ کیا ہے؟",
        "What is the statement period end date?",
    ),
    "purpose": (
        "اس درخواست کا مقصد کیا ہے؟",
        "What is the purpose of this request?",
    ),
    "applicant_address": (
        "آپ کا پتہ یا شہر کیا ہے؟",
        "What is your address or city?",
    ),
    "email": (
        "ای میل ایڈریس کیا ہے؟",
        "What email address should we include?",
    ),
    "position_title": (
        "کس عہدے کے لیے درخواست ہے؟",
        "What position are you applying for?",
    ),
    "education": (
        "آپ کی تعلیم کیا ہے؟",
        "What is your highest education?",
    ),
    "experience_highlights": (
        "کون سے پروجیکٹس یا تجربہ لکھیں؟",
        "What projects or experience should we highlight?",
    ),
    "skills": (
        "کون سی skills شامل کریں؟",
        "Any skills you would like to mention?",
    ),
    "certificate_type": (
        "کون سا سرٹیفکیٹ چاہیے — Experience Certificate، Character Certificate، یا NOC؟",
        "Which certificate do you need — Experience Certificate, Character Certificate, or NOC?",
    ),
    "former_designation": (
        "وہاں آپ کا عہدہ کیا تھا؟",
        "What was your designation there?",
    ),
    "tenure_start": (
        "ملازمت کب شروع ہوئی؟ (مہینہ اور سال کافی ہے)",
        "When did your tenure start? (month and year is fine)",
    ),
    "tenure_end": (
        "ملازمت کب ختم ہوئی؟ (مہینہ اور سال کافی ہے)",
        "When did your tenure end? (month and year is fine)",
    ),
}


def field_question(field_name: str, lang: UiLang = "en") -> str:
    pair = FIELD_QUESTIONS.get(field_name)
    if pair:
        return localize_pair(pair, lang)
    return msg_field_fallback(field_name, lang)


def msg_ask_document_type(lang: UiLang = "en") -> str:
    return localize(
        "آپ کو کس قسم کا دستاویز چاہیے؟ مثلاً: دفتر کی چھٹی، یونیورسٹی چھٹی، شکایت، بینک خط، نوکری کی درخواست، یا تجربہ سرٹیفکیٹ۔",
        "What kind of document do you need? For example: office leave, university leave, complaint, bank request, job application, or experience certificate.",
        lang,
    )


def msg_ask_document_type_again(lang: UiLang = "en") -> str:
    return localize(
        "ابھی واضح نہیں۔ بتائیں: office leave، university leave، complaint، bank letter، job application، یا certificate request؟",
        "Still unclear. Please say which document you need: office leave, university leave, complaint, bank letter, job application, or certificate request.",
        lang,
    )


def msg_ready_confirm(lang: UiLang = "en") -> str:
    return localize(
        "تمام ضروری معلومات مل گئیں۔ فارم انگریزی میں بھرا جائے گا — نیچے چیک کریں، پھر Generate دبائیں۔",
        "I have all required fields. The form will be filled in English — review below, then press Generate.",
        lang,
    )


def msg_thanks_confirm(lang: UiLang = "en") -> str:
    return localize(
        "شکریہ۔ تفصیلات انگریزی فارم میں نیچے confirm کریں۔",
        "Thanks. Please confirm the details in the English form below.",
        lang,
    )


def msg_fields_updated(lang: UiLang = "en") -> str:
    return localize(
        "فیلڈز اپڈیٹ ہو گئی ہیں۔ فارم چیک کریں، پھر Generate دبائیں۔",
        "Fields updated. Review the form, then generate when ready.",
        lang,
    )


def msg_letter_ready(lang: UiLang = "en") -> str:
    return localize(
        "آپ کا انگریزی خط تیار ہے۔ Preview کریں، آڈیو سے ترمیم کریں، یا Word/PDF ڈاؤن لوڈ کریں۔",
        "Your English letter is ready. Preview it, edit by audio, or download Word/PDF.",
        lang,
    )


def msg_letter_updated(lang: UiLang = "en") -> str:
    return localize(
        "اپڈیٹ ہو گیا۔ خط دوبارہ تیار ہے — نیچے دیکھیں، آڈیو سے پھر ترمیم کریں، یا ڈاؤن لوڈ کریں۔",
        "Updated. Your letter has been regenerated — preview, edit by audio again, or download below.",
        lang,
    )


def msg_edit_by_audio_hint(lang: UiLang = "en") -> str:
    return localize(
        "اگر کچھ غلط ہے تو ریکارڈ دبا کر بولیں — فیلڈز اپڈیٹ ہو کر خط دوبارہ بنے گا۔",
        "If something is wrong, record a correction — fields update and the letter regenerates.",
        lang,
    )


def msg_ask_extra(lang: UiLang = "en") -> str:
    return localize(
        "خط بنانے سے پہلے کوئی اور تفصیل شامل کرنا چاہتے ہیں؟",
        "Any other detail you would like to add before we generate the letter?",
        lang,
    )


def msg_detected_form(label: str, confidence: float, lang: UiLang = "en") -> str:
    return localize(
        f"فارم کی قسم: **{label}** (اعتماد {confidence:.0%})۔ معلومات انگریزی فیلڈز میں نکالی جا رہی ہیں۔",
        f"Detected form: **{label}** (confidence {confidence:.0%}). Extracting fields into English…",
        lang,
    )


def msg_field_fallback(field_name: str, lang: UiLang = "en") -> str:
    nice = field_name.replace("_", " ")
    return localize(
        f"براہ کرم اپنی {nice} بتائیں۔",
        f"Please provide your {nice}.",
        lang,
    )


def msg_no_fields_captured(lang: UiLang = "en") -> str:
    return localize(
        "پہلی آڈیو سے ابھی فیلڈز نہیں ملے — مزید تفصیل پوچھیں گے۔",
        "No fields were captured from the first audio yet — I will ask for more details.",
        lang,
    )


def msg_captured_intro(lang: UiLang = "en") -> str:
    return localize(
        "پہلی آڈیو سے یہ معلومات لی گئیں (انگریزی فارم کے لیے):",
        "Captured from your first audio (for the English form):",
        lang,
    )
