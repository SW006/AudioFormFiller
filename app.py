"""
Voice-Based Form Filler (Streamlit UI).

End-to-end GenAI lifecycle:
  Speak → Transcribe (Whisper) → Classify + extract (LLM → JSON) →
  Clarification loop → Hybrid generate → Preview / voice-edit → PDF & Word

Assistant replies are text only (no TTS).
"""

from __future__ import annotations

import streamlit as st

from config import GROQ_API_KEY
from exporters import write_exports
from generator import render_document
from extraction import summarize_extracted
from llm import (
    apply_extra_details,
    apply_voice_edits,
    classify_document,
    extract_fields,
    generate_body_sections,
    update_field_from_reply,
)
from messages import (
    field_question,
    msg_ask_document_type,
    msg_ask_document_type_again,
    msg_ask_extra,
    msg_detected_form,
    msg_edit_by_audio_hint,
    msg_fields_updated,
    msg_letter_ready,
    msg_letter_updated,
    msg_ready_confirm,
    msg_thanks_confirm,
    resolve_ui_language,
)
from recorder import AudioRecorder
from schemas import (
    DOCUMENT_TYPE_LABELS,
    SCHEMA_BY_TYPE,
)
from transcriber import LANGUAGE_LABELS, transcribe_with_language
from ui import inject_styles, render_brand, render_stage_banner, render_step_rail

st.set_page_config(
    page_title="Voice Form Filler",
    page_icon="VF",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_styles()
render_brand()


def _ensure_state(key: str, default_value):
    if key not in st.session_state:
        st.session_state[key] = default_value


def _reset_session() -> None:
    st.session_state.step = "listen"
    st.session_state.utterance = ""
    st.session_state.document_type = None
    st.session_state.confidence = 0.0
    st.session_state.schema_data = None
    st.session_state.pending_field = None
    st.session_state.generated_document = ""
    st.session_state.docx_bytes = None
    st.session_state.pdf_bytes = None
    st.session_state.recording_error = ""
    st.session_state.chat_messages = []
    st.session_state.body_sections = {}


def _get_recorder() -> AudioRecorder:
    recorder = st.session_state.get("audio_recorder")
    if recorder is None:
        recorder = AudioRecorder()
        st.session_state.audio_recorder = recorder
    return recorder


def _append_chat(role: str, content: str) -> None:
    st.session_state.chat_messages.append({"role": role, "content": content})


def _schema_from_state():
    data = st.session_state.schema_data
    if not data:
        return None
    doc_type = data["document_type"]
    return SCHEMA_BY_TYPE[doc_type].model_validate(data)


def _save_schema(schema) -> None:
    st.session_state.schema_data = schema.model_dump()


def _next_missing_field(schema) -> str | None:
    missing = schema.missing_required_fields()
    return missing[0] if missing else None


def _ui_lang():
    return resolve_ui_language(
        st.session_state.get("speech_language"),
        st.session_state.get("last_detected_language"),
    )


EXTRA_DETAIL_PENDING = "__extra__"


def _ask_for_field(field_name: str) -> None:
    question = field_question(field_name, _ui_lang())
    st.session_state.pending_field = field_name
    st.session_state.step = "clarify"
    _append_chat("assistant", question)


def _ask_for_extra_details() -> None:
    """Prompt for optional extras; reply is merged into any matching fields."""
    st.session_state.pending_field = EXTRA_DETAIL_PENDING
    st.session_state.step = "clarify"
    _append_chat("assistant", msg_ask_extra(_ui_lang()))



def _generate_and_export(schema) -> None:
    """Stage 4: hybrid template + LLM body, then Word/PDF delivery artifacts."""
    with st.spinner("Writing formal body paragraph(s)…"):
        body = generate_body_sections(schema)
    st.session_state.body_sections = body

    with st.spinner("Filling template and building Word/PDF…"):
        document = render_document(schema, body)
        exports = write_exports(document, schema.document_type)

    st.session_state.generated_document = document
    st.session_state.docx_bytes = exports["docx_bytes"]
    st.session_state.pdf_bytes = exports["pdf_bytes"]
    st.session_state.step = "done"


def _process_initial_utterance(text: str) -> None:
    _append_chat("user", text)
    st.session_state.utterance = text
    lang = _ui_lang()

    with st.spinner("Classifying document type…"):
        doc_type, confidence = classify_document(text)
    st.session_state.confidence = confidence

    if doc_type == "unknown":
        st.session_state.document_type = None
        st.session_state.step = "classify"
        _append_chat("assistant", msg_ask_document_type(lang))
        return

    st.session_state.document_type = doc_type
    label = DOCUMENT_TYPE_LABELS.get(doc_type, doc_type)
    _append_chat("assistant", msg_detected_form(label, confidence, lang))

    with st.spinner("Extracting fields from your speech…"):
        schema = extract_fields(doc_type, text)
    _save_schema(schema)
    _append_chat("assistant", summarize_extracted(doc_type, schema.model_dump(), lang))

    pending = _next_missing_field(schema)
    if pending:
        _ask_for_field(pending)
    else:
        st.session_state.pending_field = None
        st.session_state.step = "confirm"
        _append_chat("assistant", msg_ready_confirm(lang))


def _process_clarification_reply(text: str) -> None:
    _append_chat("user", text)
    schema = _schema_from_state()
    field_name = st.session_state.pending_field
    lang = _ui_lang()

    if st.session_state.step == "classify" or schema is None:
        with st.spinner("Classifying document type…"):
            doc_type, confidence = classify_document(text)
        st.session_state.confidence = confidence
        if doc_type == "unknown":
            _append_chat("assistant", msg_ask_document_type_again(lang))
            return

        st.session_state.document_type = doc_type
        combined = " ".join(
            part for part in [st.session_state.utterance, text] if part
        ).strip()
        with st.spinner("Extracting fields…"):
            schema = extract_fields(doc_type, combined)
        _save_schema(schema)
        _append_chat("assistant", summarize_extracted(doc_type, schema.model_dump(), lang))
        pending = _next_missing_field(schema)
        if pending:
            _ask_for_field(pending)
        else:
            st.session_state.step = "confirm"
            _append_chat("assistant", msg_ready_confirm(lang))
        return

    # Optional extras: merge into any matching fields (employee_id, name, etc.)
    if field_name == EXTRA_DETAIL_PENDING:
        with st.spinner("Adding extra details to the form…"):
            schema = apply_extra_details(schema, text)
        _save_schema(schema)
        st.session_state.pending_field = None
        st.session_state.step = "confirm"
        _append_chat("assistant", msg_fields_updated(lang))
        return

    with st.spinner(f"Updating {field_name}…"):
        schema = update_field_from_reply(
            schema,
            field_name,
            text,
            original_utterance=st.session_state.utterance,
        )
    _save_schema(schema)

    pending = _next_missing_field(schema)
    if pending:
        _ask_for_field(pending)
    else:
        st.session_state.pending_field = None
        st.session_state.step = "confirm"
        _append_chat("assistant", msg_thanks_confirm(lang))


def _process_voice_edit(text: str, *, regenerate: bool) -> None:
    """Apply freeform spoken corrections on confirm or after generation."""
    _append_chat("user", text)
    schema = _schema_from_state()
    if schema is None:
        st.warning("No form loaded yet.")
        return

    with st.spinner("Applying voice edits…"):
        schema = apply_voice_edits(schema, text)
    _save_schema(schema)

    pending = _next_missing_field(schema)
    if pending:
        _ask_for_field(pending)
        return

    lang = _ui_lang()
    if regenerate:
        _generate_and_export(schema)
        _append_chat("assistant", msg_letter_updated(lang))
    else:
        st.session_state.step = "confirm"
        _append_chat("assistant", msg_fields_updated(lang))


def _record_and_transcribe() -> str | None:
    recorder = _get_recorder()
    try:
        wav_path = recorder.stop()
        st.session_state.recording_error = ""
    except Exception as exc:  # noqa: BLE001
        st.session_state.recording_error = f"Could not stop recording: {exc}"
        return None

    mode = st.session_state.get("speech_language", "auto")
    label = LANGUAGE_LABELS.get(mode, mode)
    with st.spinner(f"Transcribing ({label})…"):
        text, used = transcribe_with_language(str(wav_path), mode)
    st.session_state.last_detected_language = used if text else ""
    return text.strip() if text else None


def _handle_user_text(text: str) -> None:
    step = st.session_state.step
    if step == "listen":
        _process_initial_utterance(text)
    elif step in {"classify", "clarify"}:
        _process_clarification_reply(text)
    elif step == "confirm":
        _process_voice_edit(text, regenerate=False)
    elif step == "done":
        _process_voice_edit(text, regenerate=True)


# --- Session defaults ---
_ensure_state("step", "listen")
_ensure_state("utterance", "")
_ensure_state("document_type", None)
_ensure_state("confidence", 0.0)
_ensure_state("schema_data", None)
_ensure_state("pending_field", None)
_ensure_state("generated_document", "")
_ensure_state("docx_bytes", None)
_ensure_state("pdf_bytes", None)
_ensure_state("recording_error", "")
_ensure_state("audio_recorder", None)
_ensure_state("chat_messages", [])
_ensure_state("body_sections", {})
_ensure_state("speech_language", "auto")
_ensure_state("last_detected_language", "")

# --- Sidebar ---
with st.sidebar:
    st.markdown("## Voice Form Filler")
    st.markdown('<div class="sidebar-label">Pipeline</div>', unsafe_allow_html=True)
    for item in (
        "Speech → text",
        "Classify + extract JSON",
        "Clarify missing fields",
        "Template + LLM → Word/PDF",
    ):
        st.markdown(f'<div class="sidebar-item">{item}</div>', unsafe_allow_html=True)

    st.markdown("---")
    st.markdown('<div class="sidebar-label">Document types</div>', unsafe_allow_html=True)
    for label in DOCUMENT_TYPE_LABELS.values():
        st.markdown(f'<div class="sidebar-item">{label}</div>', unsafe_allow_html=True)

    st.markdown("---")
    if st.button("Start over", use_container_width=True):
        _reset_session()
        st.rerun()

if not GROQ_API_KEY:
    st.error("Missing `GROQ_API_KEY`. Add it to a `.env` file in the project root.")
    st.stop()

step = st.session_state.step
stage_labels = {
    "listen": "Choose Urdu or English (or Auto), then record your request.",
    "classify": "Tell us which document you need.",
    "clarify": "Answer the missing field below.",
    "confirm": "Review fields, edit by voice, then generate.",
    "generate": "Building your formal letter…",
    "done": "Preview your letter, edit by audio if needed, then download Word / PDF.",
}
doc_label = (
    DOCUMENT_TYPE_LABELS.get(st.session_state.document_type)
    if st.session_state.document_type
    else None
)

render_step_rail(step)
render_stage_banner(doc_label, stage_labels.get(step, ""))

can_record = step in {"listen", "classify", "clarify", "confirm", "done"}
recorder = _get_recorder()

# --- Main: conversation + mic ---
chat_col, mic_col = st.columns([1.35, 1], gap="large")

with chat_col:
    st.markdown(
        '<div class="panel-title">Conversation</div>'
        '<p class="panel-hint">Ask, clarify, and confirm — all in one thread.</p>',
        unsafe_allow_html=True,
    )
    if st.session_state.chat_messages:
        for message in st.session_state.chat_messages:
            with st.chat_message(message["role"]):
                st.write(message["content"])
    else:
        st.markdown(
            "Speak or type what kind of letter you need, then answer any follow-up questions."
        )

with mic_col:
    st.markdown(
        '<div class="panel-title">Microphone</div>'
        '<p class="panel-hint">Pick speech language, then start / stop recording.</p>',
        unsafe_allow_html=True,
    )

    st.markdown('<div class="sidebar-label">Speech language</div>', unsafe_allow_html=True)
    lang_ur, lang_en, lang_auto = st.columns(3)
    current_lang = st.session_state.speech_language
    if lang_ur.button(
        "اردو",
        use_container_width=True,
        type="primary" if current_lang == "ur" else "secondary",
        disabled=recorder.is_recording(),
        help="Force Urdu transcription",
        key="lang_btn_ur",
    ):
        st.session_state.speech_language = "ur"
        st.rerun()
    if lang_en.button(
        "English",
        use_container_width=True,
        type="primary" if current_lang == "en" else "secondary",
        disabled=recorder.is_recording(),
        help="Force English transcription",
        key="lang_btn_en",
    ):
        st.session_state.speech_language = "en"
        st.rerun()
    if lang_auto.button(
        "Auto",
        use_container_width=True,
        type="primary" if current_lang == "auto" else "secondary",
        disabled=recorder.is_recording(),
        help="Run Urdu and English separately, keep the better match",
        key="lang_btn_auto",
    ):
        st.session_state.speech_language = "auto"
        st.rerun()

    mode_hint = {
        "ur": "Urdu only — best when you speak mostly Urdu.",
        "en": "English only — best when you speak mostly English.",
        "auto": "Auto — detects Urdu vs English separately each time.",
    }.get(current_lang, "")
    st.caption(mode_hint)
    if st.session_state.last_detected_language in {"ur", "en"}:
        st.caption(
            f"Last transcript language: "
            f"**{LANGUAGE_LABELS[st.session_state.last_detected_language]}**"
        )

    b1, b2 = st.columns(2)
    if b1.button(
        "Start recording",
        type="primary",
        use_container_width=True,
        disabled=not can_record or recorder.is_recording(),
    ):
        try:
            recorder.start()
            st.session_state.recording_error = ""
        except Exception as exc:  # noqa: BLE001
            st.session_state.recording_error = f"Could not start recording: {exc}"

    if b2.button(
        "Stop recording",
        use_container_width=True,
        disabled=not recorder.is_recording(),
    ):
        text = _record_and_transcribe()
        if not text:
            st.warning("No speech detected. Try again and speak clearly.")
        else:
            _handle_user_text(text)
            st.rerun()

    if recorder.is_recording():
        st.markdown(
            '<div class="recording-live">Recording… click Stop when finished.</div>',
            unsafe_allow_html=True,
        )

    with st.expander("Type instead"):
        typed = st.text_area("Your message", key="typed_input", height=100)
        if st.button("Submit text", disabled=not can_record or not typed.strip()):
            _handle_user_text(typed.strip())
            st.rerun()

    if st.session_state.recording_error:
        st.error(st.session_state.recording_error)

# --- Confirm / edit fields ---
if step == "confirm" and st.session_state.schema_data:
    st.markdown("---")
    st.markdown(
        '<div class="panel-title">Confirm fields (English form)</div>'
        '<p class="panel-hint">Values are stored in English for the letter. '
        "Urdu se bol kar bhi theek kar sakte hain.</p>",
        unsafe_allow_html=True,
    )

    schema = _schema_from_state()
    edited: dict = {"document_type": schema.document_type}
    model = SCHEMA_BY_TYPE[schema.document_type]

    field_items = [
        (name, info)
        for name, info in model.model_fields.items()
        if name != "document_type"
    ]
    left_fields, right_fields = st.columns(2)
    for idx, (field_name, _field_info) in enumerate(field_items):
        col = left_fields if idx % 2 == 0 else right_fields
        current = getattr(schema, field_name)
        label = field_name.replace("_", " ").title()
        with col:
            if field_name in {"experience_highlights", "skills"}:
                as_text = "\n".join(current or [])
                text_val = st.text_area(label, value=as_text, key=f"edit_{field_name}")
                edited[field_name] = [
                    line.strip() for line in text_val.splitlines() if line.strip()
                ]
            else:
                default = "" if current is None else str(current)
                edited[field_name] = (
                    st.text_input(label, value=default, key=f"edit_{field_name}") or None
                )

    missing = model.model_validate(edited).missing_required_fields()
    if missing:
        st.warning("Still missing: " + ", ".join(missing))

    gen_col, back_col = st.columns([1.2, 1])
    if gen_col.button(
        "Generate letter",
        type="primary",
        use_container_width=True,
        disabled=bool(missing),
    ):
        cleaned = {
            k: (v.strip() if isinstance(v, str) else v)
            for k, v in edited.items()
            if v not in (None, "")
        }
        for list_key in ("experience_highlights", "skills"):
            if list_key in cleaned and not cleaned[list_key]:
                cleaned.pop(list_key)

        schema = model.model_validate({**schema.model_dump(), **cleaned})
        _save_schema(schema)
        st.session_state.step = "generate"
        _generate_and_export(schema)
        _append_chat("assistant", msg_letter_ready(_ui_lang()))
        st.rerun()

    if back_col.button("Ask for another detail", use_container_width=True):
        schema = model.model_validate(
            {
                **schema.model_dump(),
                **{
                    k: (v.strip() if isinstance(v, str) else v)
                    for k, v in edited.items()
                },
            }
        )
        _save_schema(schema)
        pending = _next_missing_field(schema)
        if pending:
            _ask_for_field(pending)
        else:
            _ask_for_extra_details()
        st.rerun()

# --- Final document (English only) ---
if step == "done" and st.session_state.generated_document:
    st.markdown("---")
    st.markdown(
        '<div class="panel-title">Your letter (English)</div>'
        '<p class="panel-hint">Final document is English only. '
        "Use Edit by audio below to correct anything, then download.</p>",
        unsafe_allow_html=True,
    )
    st.markdown('<div class="letter-sheet">', unsafe_allow_html=True)
    st.text_area(
        "Document preview",
        value=st.session_state.generated_document,
        height=440,
        key="final_doc_view",
        label_visibility="collapsed",
    )
    st.markdown("</div>", unsafe_allow_html=True)

    # Explicit voice-edit controls on the final screen
    st.markdown(
        '<div class="panel-title">Edit by audio</div>',
        unsafe_allow_html=True,
    )
    st.caption(msg_edit_by_audio_hint(_ui_lang()))
    edit_start, edit_stop = st.columns(2)
    if edit_start.button(
        "Start edit recording",
        type="primary",
        use_container_width=True,
        disabled=recorder.is_recording(),
        key="done_edit_start",
    ):
        try:
            recorder.start()
            st.session_state.recording_error = ""
            st.rerun()
        except Exception as exc:  # noqa: BLE001
            st.session_state.recording_error = f"Could not start recording: {exc}"

    if edit_stop.button(
        "Stop & apply edit",
        use_container_width=True,
        disabled=not recorder.is_recording(),
        key="done_edit_stop",
    ):
        text = _record_and_transcribe()
        if not text:
            st.warning("No speech detected. Try again and speak clearly.")
        else:
            _process_voice_edit(text, regenerate=True)
            st.rerun()

    if recorder.is_recording() and step == "done":
        st.markdown(
            '<div class="recording-live">Recording edit… click Stop &amp; apply when finished.</div>',
            unsafe_allow_html=True,
        )

    with st.expander("Or type an edit"):
        typed_edit = st.text_area(
            "Correction",
            key="done_typed_edit",
            height=90,
            placeholder="e.g. Change my name to … / duration is 5 days",
        )
        if st.button(
            "Apply typed edit",
            disabled=not typed_edit.strip(),
            key="done_typed_edit_btn",
        ):
            _process_voice_edit(typed_edit.strip(), regenerate=True)
            st.rerun()

    stem = st.session_state.document_type or "letter"
    dl1, dl2, dl3, dl4 = st.columns([1, 1, 1, 1.1])
    with dl1:
        st.download_button(
            "Word",
            data=st.session_state.docx_bytes or b"",
            file_name=f"{stem}.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            use_container_width=True,
            disabled=not st.session_state.docx_bytes,
        )
    with dl2:
        st.download_button(
            "PDF",
            data=st.session_state.pdf_bytes or b"",
            file_name=f"{stem}.pdf",
            mime="application/pdf",
            use_container_width=True,
            disabled=not st.session_state.pdf_bytes,
        )
    with dl3:
        st.download_button(
            "Text",
            data=st.session_state.generated_document,
            file_name=f"{stem}.txt",
            mime="text/plain",
            use_container_width=True,
        )
    with dl4:
        if st.button("Create another", use_container_width=True):
            _reset_session()
            st.rerun()
