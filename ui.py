"""
Shared Streamlit visual theme for Voice Form Filler.
Ink-and-paper look: deep forest accent on mist parchment.
"""

import streamlit as st

CUSTOM_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,700&family=Source+Sans+3:wght@400;500;600;700&display=swap');

:root {
  --ink: #17231f;
  --ink-soft: #3a4a44;
  --paper: #f2eee6;
  --paper-deep: #e5dfd3;
  --leaf: #1f6f5b;
  --leaf-deep: #155445;
  --leaf-soft: #d7ebe3;
  --warn: #9a5b1a;
  --danger: #8b2e2e;
  --line: rgba(23, 35, 31, 0.12);
  --radius: 10px;
}

html, body, [class*="css"] {
  font-family: "Source Sans 3", "Segoe UI", sans-serif;
  color: var(--ink);
}

.stApp {
  background:
    radial-gradient(1200px 500px at 8% -10%, #dceee7 0%, transparent 55%),
    radial-gradient(900px 420px at 100% 0%, #efe6d4 0%, transparent 50%),
    linear-gradient(180deg, #f7f4ee 0%, var(--paper) 45%, #ebe5d9 100%);
}

[data-testid="stHeader"] {
  background: transparent;
}

[data-testid="stToolbar"] {
  right: 1rem;
}

section[data-testid="stSidebar"] {
  background: linear-gradient(180deg, #1a2b26 0%, #12201c 100%);
  border-right: 1px solid rgba(255,255,255,0.06);
}

section[data-testid="stSidebar"] * {
  color: #e8f2ee !important;
}

section[data-testid="stSidebar"] .stMarkdown h2,
section[data-testid="stSidebar"] .stMarkdown h3 {
  color: #ffffff !important;
  font-family: "Fraunces", Georgia, serif !important;
  letter-spacing: 0.01em;
}

section[data-testid="stSidebar"] hr {
  border-color: rgba(255,255,255,0.12);
}

section[data-testid="stSidebar"] .stButton > button {
  background: transparent;
  border: 1px solid rgba(255,255,255,0.28);
  color: #fff !important;
}

section[data-testid="stSidebar"] .stButton > button:hover {
  background: rgba(255,255,255,0.08);
  border-color: rgba(255,255,255,0.45);
}

.block-container {
  padding-top: 1.4rem !important;
  padding-bottom: 3rem !important;
  max-width: 1180px;
}

.brand-wrap {
  margin: 0 0 1.35rem 0;
  padding: 0.2rem 0 1.1rem 0;
  border-bottom: 1px solid var(--line);
  animation: rise 520ms ease-out both;
}

.brand-mark {
  display: inline-block;
  font-size: 0.72rem;
  font-weight: 600;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  color: var(--leaf);
  margin-bottom: 0.45rem;
}

.brand-title {
  font-family: "Fraunces", Georgia, serif;
  font-weight: 700;
  font-size: clamp(2rem, 4vw, 2.75rem);
  line-height: 1.1;
  color: var(--ink);
  margin: 0 0 0.45rem 0;
}

.brand-sub {
  margin: 0;
  max-width: 38rem;
  color: var(--ink-soft);
  font-size: 1.02rem;
  line-height: 1.45;
}

.step-rail {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 0.45rem;
  margin: 0.4rem 0 1.2rem 0;
  animation: rise 640ms ease-out both;
}

.step-pill {
  background: rgba(255,255,255,0.55);
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: 0.55rem 0.6rem;
  text-align: center;
  font-size: 0.78rem;
  font-weight: 600;
  color: var(--ink-soft);
  transition: background 180ms ease, color 180ms ease, border-color 180ms ease;
}

.step-pill.active {
  background: var(--leaf);
  border-color: var(--leaf);
  color: #fff;
}

.step-pill.done {
  background: var(--leaf-soft);
  border-color: #b7d8cc;
  color: var(--leaf-deep);
}

.stage-banner {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 0.55rem 1rem;
  margin: 0 0 1.15rem 0;
  padding: 0.85rem 1rem;
  background: rgba(255,255,255,0.62);
  border-left: 4px solid var(--leaf);
  border-radius: 0 10px 10px 0;
  animation: rise 700ms ease-out both;
}

.stage-banner .doc-type {
  font-family: "Fraunces", Georgia, serif;
  font-weight: 700;
  font-size: 1.15rem;
  color: var(--ink);
}

.stage-banner .stage-text {
  color: var(--ink-soft);
  font-size: 0.95rem;
}

.panel {
  background: rgba(255,255,255,0.72);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  padding: 1rem 1.05rem 1.1rem;
  height: 100%;
}

.panel-title {
  font-family: "Fraunces", Georgia, serif;
  font-size: 1.2rem;
  font-weight: 700;
  margin: 0 0 0.35rem 0;
  color: var(--ink);
}

.panel-hint {
  color: var(--ink-soft);
  font-size: 0.9rem;
  margin: 0 0 0.85rem 0;
  line-height: 1.4;
}

.recording-live {
  margin-top: 0.75rem;
  padding: 0.65rem 0.8rem;
  background: #f7e8d4;
  border: 1px solid #e2c08a;
  border-radius: 8px;
  color: var(--warn);
  font-weight: 600;
  font-size: 0.92rem;
}

.letter-sheet {
  background: #fffcf7;
  border: 1px solid #d9d0c0;
  border-radius: 4px;
  box-shadow:
    0 1px 0 rgba(23,35,31,0.04),
    0 18px 40px rgba(23,35,31,0.08);
  padding: 0.2rem;
}

div[data-testid="stChatMessage"] {
  background: rgba(255,255,255,0.55);
  border: 1px solid var(--line);
  border-radius: 10px;
  padding: 0.35rem 0.55rem;
}

.stButton > button {
  border-radius: 8px !important;
  font-weight: 600 !important;
  font-family: "Source Sans 3", sans-serif !important;
  border: 1px solid transparent !important;
  transition: transform 120ms ease, background 160ms ease, border-color 160ms ease;
}

.stButton > button:hover {
  transform: translateY(-1px);
}

.stButton > button[kind="primary"],
.stButton > button[data-testid="baseButton-primary"] {
  background: var(--leaf) !important;
  color: #fff !important;
}

.stButton > button[kind="primary"]:hover,
.stButton > button[data-testid="baseButton-primary"]:hover {
  background: var(--leaf-deep) !important;
}

.stButton > button[kind="secondary"],
.stButton > button[data-testid="baseButton-secondary"] {
  background: rgba(255,255,255,0.7) !important;
  color: var(--ink) !important;
  border: 1px solid var(--line) !important;
}

.stTextInput input, .stTextArea textarea {
  background: #fffcf7 !important;
  border-radius: 8px !important;
  border-color: #cfc6b6 !important;
}

.stProgress > div > div > div > div {
  background-color: var(--leaf) !important;
}

[data-testid="stAlert"] {
  border-radius: 8px;
}

.sidebar-label {
  font-size: 0.72rem;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  opacity: 0.7;
  margin-bottom: 0.35rem;
}

.sidebar-item {
  font-size: 0.9rem;
  line-height: 1.35;
  margin: 0.28rem 0;
  opacity: 0.92;
}

@keyframes rise {
  from { opacity: 0; transform: translateY(8px); }
  to { opacity: 1; transform: translateY(0); }
}

@media (max-width: 768px) {
  .step-rail {
    grid-template-columns: repeat(2, 1fr);
  }
  .brand-title {
    font-size: 1.85rem;
  }
}
"""


STEP_ORDER = ["listen", "classify", "clarify", "confirm", "done"]
STEP_LABELS = {
    "listen": "Speak",
    "classify": "Understand",
    "clarify": "Clarify",
    "confirm": "Confirm",
    "done": "Deliver",
}


def inject_styles() -> None:
    st.markdown(f"<style>{CUSTOM_CSS}</style>", unsafe_allow_html=True)


def render_brand() -> None:
    st.markdown(
        """
        <div class="brand-wrap">
          <div class="brand-mark">Voice Form Filler</div>
          <h1 class="brand-title">From spoken Urdu-English to a formal letter</h1>
          <p class="brand-sub">
            Speak in Urdu or English. We fill a formal <strong>English</strong> letter,
            ask missing details in Urdu if needed, then give you Word and PDF.
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_step_rail(current_step: str) -> None:
    # Map generate into confirm visually (transient)
    visual = "confirm" if current_step == "generate" else current_step
    try:
        active_idx = STEP_ORDER.index(visual)
    except ValueError:
        active_idx = 0

    pills = []
    for i, key in enumerate(STEP_ORDER):
        cls = "step-pill"
        if i < active_idx:
            cls += " done"
        elif i == active_idx:
            cls += " active"
        pills.append(f'<div class="{cls}">{STEP_LABELS[key]}</div>')

    st.markdown(f'<div class="step-rail">{"".join(pills)}</div>', unsafe_allow_html=True)


def render_stage_banner(doc_label: str | None, stage_text: str) -> None:
    doc_html = f'<span class="doc-type">{doc_label}</span>' if doc_label else ""
    st.markdown(
        f"""
        <div class="stage-banner">
          {doc_html}
          <span class="stage-text">{stage_text}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
