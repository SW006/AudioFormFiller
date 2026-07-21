# Voice-Based Form Filler

Bridge informal Urdu/English speech and formal documents (leave applications,
complaint letters, bank requests, university forms, job applications, certificates).

End-to-end GenAI lifecycle: speech recognition → structured LLM JSON →
clarification loop → hybrid document generation → Word/PDF delivery.

## Setup

```bash
py -3.12 -m venv venv
venv\Scripts\activate          # Windows
python.exe -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env         # then add your Groq API key
streamlit run app.py
```

## Core user flow

1. **Speak** — record a voice note (Urdu/English code-switching supported).
2. **Transcribe** — Groq Whisper converts audio to text (Urdu/English dual pass).
3. **Understand** — LLM classifies document type and extracts fields into JSON (Pydantic).
4. **Clarify** — system asks follow-ups for missing required fields (text in chat).
5. **Generate** — hybrid template + LLM body paragraph builds the formal letter.
6. **Deliver** — preview, edit by voice, download as **Word (.docx)** or **PDF**.

## System architecture

| Stage | Component | Implementation |
|-------|-----------|----------------|
| 1. Speech-to-Text | Groq Whisper | `transcriber.py` (`whisper-large-v3-turbo`) |
| 2. Intent + entities | LLM → JSON schema | `llm.py` + `schemas.py` |
| 3. Clarification loop | Missing-field Q&A (text) | `app.py` |
| 4. Document generation | Template + LLM body | `generator.py` + `templates/` |
| 5. Delivery | Preview / voice-edit / export | `exporters.py` (Word + PDF) |

## Document types

| ID | Form |
|----|------|
| `leave_application_office` | Office leave application |
| `leave_application_university` | University / school leave |
| `complaint_letter` | Utility / service complaint |
| `bank_request_letter` | Bank account services request |
| `job_application` | Job application / cover letter |
| `certificate_request` | Experience / character certificate / NOC |

## Project layout

| File / folder | Role |
|---------------|------|
| `app.py` | Streamlit UI — full pipeline orchestration |
| `schemas.py` | Pydantic models + missing-field helpers |
| `templates/` | Formal letter templates with `{placeholders}` |
| `generator.py` | Hybrid fill; omits blank optional lines |
| `exporters.py` | Word (.docx) and PDF export |
| `llm.py` | Classify, extract, clarify, voice-edit, body gen (Groq) |
| `config.py` | API key, prompts, audio settings |
| `recorder.py` | Microphone capture |
| `transcriber.py` | Groq Whisper STT |
| `output/` | Generated `.txt` / `.docx` / `.pdf` |
