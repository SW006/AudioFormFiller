"""
Configuration for the Voice-Based Form Filler.
"""

import json
from datetime import date
from pathlib import Path
import os

from dotenv import load_dotenv

load_dotenv()

# Project paths
BASE_DIR = Path(__file__).parent
AUDIO_DIR = BASE_DIR / "audio"
TEMPLATES_DIR = BASE_DIR / "templates"
OUTPUT_DIR = BASE_DIR / "output"
AUDIO_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

# Groq API
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
LLM_MODEL = "llama-3.3-70b-versatile"

# Microphone: capture high-rate, then downsample to 16 kHz for Whisper
CAPTURE_SAMPLE_RATE = 48000
SAMPLE_RATE = 16000
CHANNELS = 1
DEFAULT_RECORD_SECONDS = 5
# Peak level after normalize (quiet mics otherwise hurt Whisper)
AUDIO_PEAK_TARGET = 0.92
# Also lift quiet speech toward this RMS (helps laptop mics)
AUDIO_RMS_TARGET = 0.08
# Drop leading/trailing silence below this fraction of peak RMS
AUDIO_SILENCE_RMS_RATIO = 0.015
AUDIO_PAD_MS = 180
# High-pass cutoff (Hz) — removes desk rumble / DC offset
AUDIO_HIGHPASS_HZ = 80.0

# Groq Whisper STT — multilingual for code-switched Urdu/English
# Options: whisper-large-v3-turbo (faster/cheaper) | whisper-large-v3 (more accurate)
WHISPER_MODEL = "whisper-large-v3"
# Reject a forced-language pass below this score and try the other language
WHISPER_MIN_ACCEPT_SCORE = -1.35
# Prompts must match the forced language (Groq/Whisper guidance)
WHISPER_PROMPT_UR = (
    "یہ اردو بول چال ہے، کبھی کبھار انگریزی الفاظ بھی ہیں۔ "
    "میں درخواست لکھنا چاہتا ہوں۔ چھٹی، مینیجر، طالب علم، سمسٹر، "
    "رول نمبر، شکایت، بجلی، لوڈ شیڈنگ، بینک، اکاؤنٹ نمبر، "
    "نوکری، تجربہ سرٹیفکیٹ، سی این آئی سی، تین دن، کل۔"
)
WHISPER_PROMPT_EN = (
    "This is Pakistani spoken English with occasional Urdu words. "
    "I want to write a leave application. Manager, student, semester, "
    "roll number, complaint, electricity, loadshedding, bank, "
    "account number, job application, experience certificate, CNIC, "
    "three days, tomorrow, chutti."
)
WHISPER_INITIAL_PROMPT = WHISPER_PROMPT_EN

# All filled forms and downloads must be English, even if speech/Q&A is Urdu
ENGLISH_OUTPUT_RULE = """
CRITICAL — English form output:
- The final document is ALWAYS formal English.
- Every extracted field value MUST be written in English (not Urdu script, not Roman Urdu phrases).
- Translate meaning: "teen din" → "3 days", "bukhar" → "fever", "shaadi" → "wedding",
  "chutti" context → leave_type casual/sick/annual, "kal" → tomorrow's ISO date.
- Proper nouns (person names, company names, place names, bank names) keep their usual English spelling
  ONLY when the user actually said them — never substitute a brand you were not told.
- leave_type values: casual | sick | annual
- certificate_type: Experience Certificate | Character Certificate | NOC
- request_type: Account Statement | Cheque Book | ATM Card Replacement | Account Closure
- recipient_salutation: Sir | Madam | Sir/Madam
- Durations: English like "3 days", "1 day", "2 weeks"
- Reasons, subjects, issue descriptions, purposes, education, skills: English only
- Do NOT leave Urdu words in JSON string values except inside proper names when that is the official name.

CRITICAL — never invent entities:
- Do NOT invent or guess organization_name, bank_name, company_name, branch_name,
  institution_name, recipient_name, recipient_designation, address, or any other proper noun.
- If the user did not clearly say a value, OMIT that key (or return null) so the app can ask.
- Never fill a field with a "typical" Pakistani bank, utility, company, or title just because
  it is common — only use what the user said.
""".strip()


DOCUMENT_TYPES = [
    "leave_application_office",
    "leave_application_university",
    "complaint_letter",
    "bank_request_letter",
    "job_application",
    "certificate_request",
]

CLASSIFIER_EXAMPLES = """
Intent sketches (no sample names, brands, or places — classify by meaning only):
1. leave_application_office — employee asking a manager/company for work leave.
2. leave_application_university — student asking for class/academic leave.
3. complaint_letter — reporting a service problem to a provider/utility/organization.
4. bank_request_letter — requesting bank account services (statement, cheque book, ATM, closure, etc.).
5. job_application — applying for a job / writing a cover letter.
6. certificate_request — asking a past employer for an experience/character certificate or NOC.
""".strip()


DISAMBIGUATION_RULES = """
Decision rules (apply in order — pick the BEST matching type from meaning, not a single keyword):

A. leave_application_university — when the speaker is a STUDENT asking for class/academic leave.
   Cues: student, semester, roll number, class, lecture, university, college, school, teacher,
   HOD, coursework, degree program, missing class.
   NOT office leave even if they say "application" or "chutti".

B. leave_application_office — when an EMPLOYEE asks a manager/company for work leave.
   Cues: manager, office, company, employee ID, designation, casual/sick/annual leave, boss, HR,
   family leave for work, handover of tasks.
   If both student AND office cues appear, prefer university when roll/semester/class are present.

C. complaint_letter — reporting a SERVICE PROBLEM to a provider/organization.
   Cues: complaint/shikayat, outage, service failure, consumer/reference number, area issue.
   NOT a leave request and NOT a bank letter.

D. bank_request_letter — asking a BANK for account services.
   Cues: bank, account statement, cheque book, ATM card, account number, branch.

E. job_application — APPLYING for a new job / cover letter.
   Cues: job application, apply for position, vacancy, resume/CV, hiring company, role title.
   NOT an experience certificate from a past employer.

F. certificate_request — asking a PAST employer/org for Experience / Character certificate or NOC.
   Cues: experience letter/certificate, character certificate, NOC, former employee, previous office,
   tenure at previous company.
   Asking for an experience letter = certificate_request, NOT job_application.

G. unknown — only when the utterance does not clearly match any type above
   (greeting only, or "I need a letter" with no context).
""".strip()


def today_iso() -> str:
    return date.today().isoformat()


def format_display_date(iso_value: str | None) -> str:
    """Render ISO YYYY-MM-DD or YYYY-MM as a readable date string."""
    if not iso_value:
        return ""
    text = iso_value.strip()
    try:
        if len(text) == 7 and text[4] == "-":
            year, month = text.split("-")
            month_names = [
                "January", "February", "March", "April", "May", "June",
                "July", "August", "September", "October", "November", "December",
            ]
            return f"{month_names[int(month) - 1]} {year}"
        parsed = date.fromisoformat(text[:10])
        return parsed.strftime("%-d %B %Y") if os.name != "nt" else parsed.strftime("%#d %B %Y")
    except ValueError:
        return text

def build_classify_prompt() -> str:
    return f"""You are the intent classifier for a Pakistani voice form filler.
Your job: choose the single best document type from the user's spoken request
(Urdu, English, or code-switched). Base the decision on CONTEXT and INTENT, not isolated words.

Supported types:
- leave_application_office
- leave_application_university
- complaint_letter
- bank_request_letter
- job_application
- certificate_request
- unknown

{DISAMBIGUATION_RULES}

{CLASSIFIER_EXAMPLES}

Output rules:
- Return ONLY valid JSON:
  {{"document_type": "<type>", "confidence": <0.0-1.0>, "reason": "<one short sentence>"}}
- Prefer a concrete type whenever context is enough (even if some fields are missing).
- Use "unknown" ONLY when intent is genuinely unclear — never when two leave types compete;
  pick university vs office using the student vs employee cues above.
- Confidence guide: clear match ≥ 0.85; plausible match 0.65–0.84; otherwise unknown.
- Never invent a type outside the list.
- Code-switched Urdu/English is normal — understand meaning, ignore transliteration noise."""


def build_extract_prompt(document_type: str, schema_fields: list[str]) -> str:
    today = today_iso()
    type_hints = {
        "certificate_request": """
Certificate-request field mapping:
- former_designation = the speaker's OWN past job title only if spoken.
  NEVER put that title in recipient_designation.
- recipient_designation = letter recipient's title ONLY if spoken — never invent one.
- organization_name = previous company ONLY if spoken — never invent one.
- certificate_type: experience/character/NOC wording → matching English certificate type.
- If duration is spoken without calendar dates, leave tenure_start/tenure_end null.
""",
        "leave_application_office": """
Office leave: extract only fields clearly spoken (recipient, duration, reason, leave_type, etc.).
Do NOT invent company_name, recipient_name, or recipient_designation.
""",
        "leave_application_university": """
University leave: extract only fields clearly spoken (roll, program, semester, reason, duration, etc.).
Do NOT invent institution_name or recipient_designation.
""",
        "complaint_letter": """
Complaint: extract organization_name, address, issue_description, reference_number ONLY if spoken.
Never invent an organization name. If not named, omit organization_name.
""",
        "bank_request_letter": """
Bank: extract bank_name, account_number, branch_name, request_type, periods ONLY if spoken.
Never invent a bank or branch name. If unnamed, omit bank_name.
""",
        "job_application": """
Job application: extract company_name, position_title, education, experience_highlights ONLY if spoken.
Never invent company_name or recipient_designation.
""",
    }
    hint = type_hints.get(document_type, "")
    return f"""You extract structured fields from spoken Urdu, English, or code-switched speech
for an ENGLISH formal letter generator.

Document type: {document_type}
Today's date: {today}

Extract EVERY field that is clearly present in the utterance — do not only classify.
Keys: {", ".join(schema_fields)}

{ENGLISH_OUTPUT_RULE}

{hint}

Normalization rules:
- Dates → ISO YYYY-MM-DD when day known, else YYYY-MM. Never invent dates not implied by speech.
- Relative dates: 'kal' / کل in a future leave request = tomorrow.
- Duration: 'teen din' / تین دن → '3 days'; 'do saal' → note duration but do not invent tenure years.
- leave_type: illness/bukhar → sick; wedding/shaadi → casual.
- Urdu job titles MUST fill former_designation / applicant_designation as English titles.
- For complaint_letter, invent a concise ENGLISH complaint_subject from the issue ONLY when the issue was spoken.
- For job_application, experience_highlights and skills are ENGLISH string arrays.
- Numbers (account, roll, phone) → digits carefully.
- Omit keys you cannot confidently extract. Do not invent personal names, years, banks, utilities, or companies.
- current_date is system-injected — never extract it.

Return ONLY a JSON object with the extracted ENGLISH fields (no markdown)."""


def build_field_update_prompt(field_name: str) -> str:
    return f"""You extract field values from the user's reply (Urdu, English, or mixed)
for an ENGLISH formal letter.

Primary target field: {field_name}
Today's date: {today_iso()}

{ENGLISH_OUTPUT_RULE}

Rules:
- Always try to fill "{field_name}" from the reply.
- If the reply ALSO mentions other form facts (name, designation, employee/employer ID,
  department, dates, phone, etc.), include those keys too — do not drop optional details.
- Synonyms: employer ID / employee ID / emp id / staff id → employee_id;
  designation / job title → applicant_designation (or former_designation if that fits);
  my name → the name field appropriate to the form.
- Return ONLY a JSON object of fields to set (English values).
- Normalize dates to YYYY-MM-DD or YYYY-MM.
- For list fields (experience_highlights, skills), return a JSON array of English strings.
- Never invent a bank, utility, company, branch, or title — use only what the user said.
- If nothing usable was provided, return {{"{field_name}": null}}."""


def build_voice_edit_prompt(document_type: str, schema_fields: list[str], current_json: str) -> str:
    return f"""You apply spoken corrections or EXTRA optional details (Urdu/English)
to an already-extracted ENGLISH form.

Document type: {document_type}
Today's date: {today_iso()}
Allowed fields: {", ".join(schema_fields)}

Current field values (JSON — already English):
{current_json}

The user may:
- Correct existing values (name, dates, duration, etc.)
- ADD optional details that were empty (employee_id, department, contact_number,
  email, branch_name, purpose, skills, etc.)

Synonym mapping (use the allowed field names only):
- employer ID / employee ID / emp id / staff id / ID number → employee_id
- my name / name is → applicant_name, student_name, complainant_name, or account_holder_name
- designation / job title / post → applicant_designation or former_designation
- phone / mobile / contact → contact_number
- company / office name → company_name or organization_name

Use only values they actually say — never invent replacements.
Fill optional fields when the user provides them; do not ignore them.

{ENGLISH_OUTPUT_RULE}

Rules:
- Return ONLY a JSON object with the fields that should change or be added (English values).
- Do not include unchanged fields.
- Normalize dates to YYYY-MM-DD or YYYY-MM.
- For list fields, return the full updated array in English.
- If nothing actionable was said, return {{}}.
- Never invent unrelated fields."""



def build_body_prompt(document_type: str, fields_json: str) -> str:
    if document_type == "job_application":
        return f"""You write formal English paragraphs for a job application / cover letter.
The downloaded document must be entirely in English.

Extracted fields (JSON):
{fields_json}

Return ONLY valid JSON with exactly these keys:
{{
  "body_paragraph_intro": "<1 short paragraph: interest in the role and company>",
  "body_paragraph_qualifications": "<1 short paragraph: education + highlights + skills, confident but not exaggerated>"
}}

Rules:
- Formal professional English ONLY — never Urdu.
- Do not invent employers, degrees, or projects not present in the JSON.
- No markdown, no greeting, no sign-off — paragraphs only."""

    return f"""You write ONE formal English body paragraph for a letter template.
The downloaded document must be entirely in English.

Document type: {document_type}
Extracted fields (JSON):
{fields_json}

Return ONLY valid JSON:
{{"body_paragraph": "<one polished paragraph>"}}

Rules:
- Formal professional English ONLY — never Urdu or Roman Urdu.
- Suitable for Pakistani office/university correspondence.
- Use the facts in the JSON; do not invent new personal details.
- Do not include greeting or closing — only the body paragraph.
- For leave letters, include dates/duration/reason naturally.
- For complaints, describe the issue and impact.
- For bank requests, restate the request clearly.
- For certificate requests, mention tenure, designation, and certificate type."""


def schema_fields_for_prompt(document_type: str) -> list[str]:
    from schemas import SCHEMA_BY_TYPE

    model = SCHEMA_BY_TYPE[document_type]
    return [
        name
        for name in model.model_fields
        if name != "document_type"
    ]


def dumps_compact(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)

