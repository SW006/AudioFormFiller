"""
Export generated letters to Word (.docx) and PDF.
"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from docx import Document
from docx.enum.text import WD_LINE_SPACING
from docx.shared import Pt, Inches
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from config import OUTPUT_DIR


def _paragraphs(text: str) -> list[str]:
    """Split letter text into paragraphs, preserving blank lines as spacing."""
    blocks: list[str] = []
    current: list[str] = []
    for line in text.splitlines():
        if line.strip() == "":
            if current:
                blocks.append("\n".join(current))
                current = []
            blocks.append("")
        else:
            current.append(line.rstrip())
    if current:
        blocks.append("\n".join(current))
    return blocks


def export_docx(text: str, filename: str | None = None) -> bytes:
    """Build a .docx in memory (and optionally write to output/)."""
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)

    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(12)
    style.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    style.paragraph_format.space_after = Pt(0)

    for block in _paragraphs(text):
        if block == "":
            doc.add_paragraph("")
            continue
        lines = block.split("\n")
        para = doc.add_paragraph(lines[0])
        for extra in lines[1:]:
            para.add_run("\n" + extra)

    buffer = BytesIO()
    doc.save(buffer)
    data = buffer.getvalue()

    if filename:
        (OUTPUT_DIR / filename).write_bytes(data)
    return data


def export_pdf(text: str, filename: str | None = None) -> bytes:
    """Build a PDF in memory (and optionally write to output/)."""
    buffer = BytesIO()
    pdf = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=inch,
        rightMargin=inch,
        topMargin=inch,
        bottomMargin=inch,
    )
    styles = getSampleStyleSheet()
    body = ParagraphStyle(
        "LetterBody",
        parent=styles["Normal"],
        fontName="Times-Roman",
        fontSize=12,
        leading=16,
        spaceAfter=0,
    )

    story: list = []
    for block in _paragraphs(text):
        if block == "":
            story.append(Spacer(1, 10))
            continue
        safe = (
            block.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace("\n", "<br/>")
        )
        story.append(Paragraph(safe, body))
        story.append(Spacer(1, 4))

    pdf.build(story)
    data = buffer.getvalue()

    if filename:
        (OUTPUT_DIR / filename).write_bytes(data)
    return data


def write_exports(text: str, stem: str) -> dict[str, Path | bytes]:
    """Write .txt / .docx / .pdf under output/ and return paths + bytes."""
    txt_path = OUTPUT_DIR / f"{stem}.txt"
    txt_path.write_text(text, encoding="utf-8")
    docx_bytes = export_docx(text, f"{stem}.docx")
    pdf_bytes = export_pdf(text, f"{stem}.pdf")
    return {
        "txt": txt_path,
        "docx": OUTPUT_DIR / f"{stem}.docx",
        "pdf": OUTPUT_DIR / f"{stem}.pdf",
        "docx_bytes": docx_bytes,
        "pdf_bytes": pdf_bytes,
    }
