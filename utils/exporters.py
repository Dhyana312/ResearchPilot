"""Export utilities for generating downloadable DOCX and PDF reports."""

from __future__ import annotations

import io
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence
from xml.sax.saxutils import escape

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

NAVY = RGBColor(0x17, 0x24, 0x3A)
ROYAL = RGBColor(0x34, 0x57, 0xA4)
MUTED = RGBColor(0x71, 0x80, 0x96)


def _clean_markdown_line(line: str) -> str:
    """Strip basic inline markdown markers for plain PDF/DOCX rendering."""
    line = re.sub(r"\*\*(.*?)\*\*", r"\1", line)
    line = re.sub(r"\*(.*?)\*", r"\1", line)
    line = re.sub(r"`(.*?)`", r"\1", line)
    return line.strip()


def export_report_to_docx(
    title: str,
    subtitle: str,
    sections: Sequence[Dict[str, Any]],
    output_path: Optional[Path] = None,
    metadata: Optional[Dict[str, str]] = None,
) -> bytes:
    """Generate a styled DOCX research report and return bytes (optionally saving to disk)."""
    doc = Document()

    for section in doc.sections:
        section.top_margin = Inches(0.8)
        section.bottom_margin = Inches(0.8)
        section.left_margin = Inches(0.85)
        section.right_margin = Inches(0.85)

    # Branding header
    brand = doc.add_paragraph()
    brand_run = brand.add_run("RESEARCHPILOT  |  ACADEMIC INTELLIGENCE REPORT")
    brand_run.font.size = Pt(9)
    brand_run.font.bold = True
    brand_run.font.color.rgb = ROYAL

    # Title
    h = doc.add_paragraph()
    h_run = h.add_run(title)
    h_run.font.size = Pt(20)
    h_run.font.bold = True
    h_run.font.color.rgb = NAVY

    if subtitle:
        sub = doc.add_paragraph()
        sub_run = sub.add_run(subtitle)
        sub_run.font.size = Pt(11)
        sub_run.font.color.rgb = MUTED

    meta_line = doc.add_paragraph()
    generated_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    parts = [f"Generated: {generated_str}"]
    if metadata:
        for k, v in metadata.items():
            parts.append(f"{k}: {v}")
    meta_run = meta_line.add_run("  •  ".join(parts))
    meta_run.font.size = Pt(9)
    meta_run.font.color.rgb = MUTED

    for sec in sections:
        heading = sec.get("heading", "")
        content = sec.get("content", "")
        bullets = sec.get("bullets", [])
        table_data = sec.get("table")

        if heading:
            sh = doc.add_heading(level=2)
            sr = sh.add_run(heading)
            sr.font.size = Pt(13)
            sr.font.color.rgb = ROYAL

        if content:
            for block in str(content).split("\n\n"):
                text = block.strip()
                if not text:
                    continue
                for line in text.split("\n"):
                    clean = line.strip()
                    if not clean:
                        continue
                    if clean.startswith(("- ", "* ")):
                        p = doc.add_paragraph(style="List Bullet")
                        r = p.add_run(_clean_markdown_line(clean[2:]))
                        r.font.size = Pt(10.5)
                        r.font.color.rgb = NAVY
                    elif clean.startswith("### "):
                        sh3 = doc.add_heading(level=3)
                        sr3 = sh3.add_run(_clean_markdown_line(clean[4:]))
                        sr3.font.size = Pt(11.5)
                        sr3.font.color.rgb = NAVY
                    else:
                        p = doc.add_paragraph()
                        r = p.add_run(_clean_markdown_line(clean))
                        r.font.size = Pt(10.5)
                        r.font.color.rgb = NAVY
                        p.paragraph_format.space_after = Pt(6)

        if bullets:
            for item in bullets:
                p = doc.add_paragraph(style="List Bullet")
                r = p.add_run(str(item))
                r.font.size = Pt(10.5)
                r.font.color.rgb = NAVY

        if table_data and len(table_data) > 0:
            headers = list(table_data[0].keys())
            tbl = doc.add_table(rows=1 + len(table_data), cols=len(headers))
            tbl.style = "Light Grid Accent 1"
            for col_idx, col_name in enumerate(headers):
                cell = tbl.rows[0].cells[col_idx]
                cell.text = str(col_name)
                if cell.paragraphs and cell.paragraphs[0].runs:
                    cell.paragraphs[0].runs[0].font.bold = True
                    cell.paragraphs[0].runs[0].font.size = Pt(9.5)
            for row_idx, row in enumerate(table_data, start=1):
                for col_idx, col_name in enumerate(headers):
                    cell = tbl.rows[row_idx].cells[col_idx]
                    cell.text = str(row.get(col_name, ""))
                    if cell.paragraphs and cell.paragraphs[0].runs:
                        cell.paragraphs[0].runs[0].font.size = Pt(9)
            doc.add_paragraph()

    footer = doc.add_paragraph()
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fr = footer.add_run("Generated by ResearchPilot — AI-Powered Academic Research Intelligence Platform")
    fr.font.size = Pt(8.5)
    fr.font.color.rgb = MUTED

    buffer = io.BytesIO()
    doc.save(buffer)
    data = buffer.getvalue()
    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(data)
    return data


def export_report_to_pdf(
    title: str,
    subtitle: str,
    sections: Sequence[Dict[str, Any]],
    output_path: Optional[Path] = None,
    metadata: Optional[Dict[str, str]] = None,
) -> bytes:
    """Generate a styled PDF research report using ReportLab and return bytes."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.7 * inch,
        bottomMargin=0.7 * inch,
        title=title,
        author="ResearchPilot",
    )

    styles = getSampleStyleSheet()
    brand_style = ParagraphStyle(
        "RPBrand",
        parent=styles["Normal"],
        fontSize=8.5,
        textColor=colors.HexColor("#3457A4"),
        spaceAfter=6,
        fontName="Helvetica-Bold",
    )
    title_style = ParagraphStyle(
        "RPTitle",
        parent=styles["Title"],
        fontSize=19,
        leading=23,
        textColor=colors.HexColor("#17243A"),
        alignment=0,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "RPSubtitle",
        parent=styles["Normal"],
        fontSize=10.5,
        leading=14,
        textColor=colors.HexColor("#718096"),
        spaceAfter=8,
    )
    meta_style = ParagraphStyle(
        "RPMeta",
        parent=styles["Normal"],
        fontSize=8.5,
        textColor=colors.HexColor("#718096"),
        spaceAfter=10,
    )
    heading_style = ParagraphStyle(
        "RPHeading",
        parent=styles["Heading2"],
        fontSize=12.5,
        leading=16,
        textColor=colors.HexColor("#3457A4"),
        spaceBefore=12,
        spaceAfter=5,
        fontName="Helvetica-Bold",
    )
    body_style = ParagraphStyle(
        "RPBody",
        parent=styles["Normal"],
        fontSize=9.8,
        leading=14,
        textColor=colors.HexColor("#17243A"),
        spaceAfter=6,
    )
    bullet_style = ParagraphStyle(
        "RPBullet",
        parent=body_style,
        leftIndent=14,
        bulletIndent=6,
        spaceAfter=3,
    )
    cell_style = ParagraphStyle(
        "RPCell",
        parent=styles["Normal"],
        fontSize=8,
        leading=10.5,
        textColor=colors.HexColor("#17243A"),
    )

    story: List[Any] = [
        Paragraph("RESEARCHPILOT  |  ACADEMIC INTELLIGENCE REPORT", brand_style),
        Paragraph(escape(title), title_style),
    ]
    if subtitle:
        story.append(Paragraph(escape(subtitle), subtitle_style))

    meta_parts = [f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}"]
    if metadata:
        for k, v in metadata.items():
            meta_parts.append(f"{k}: {v}")
    story.append(Paragraph(escape("  •  ".join(meta_parts)), meta_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#E5EAF2"), spaceAfter=10))

    for sec in sections:
        heading = sec.get("heading", "")
        content = sec.get("content", "")
        bullets = sec.get("bullets", [])
        table_data = sec.get("table")

        if heading:
            story.append(Paragraph(escape(heading), heading_style))

        if content:
            for block in str(content).split("\n\n"):
                for line in block.split("\n"):
                    clean = line.strip()
                    if not clean:
                        continue
                    if clean.startswith(("- ", "* ")):
                        story.append(Paragraph(f"• {escape(_clean_markdown_line(clean[2:]))}", bullet_style))
                    else:
                        story.append(Paragraph(escape(_clean_markdown_line(clean)), body_style))

        if bullets:
            for item in bullets:
                story.append(Paragraph(f"• {escape(str(item))}", bullet_style))

        if table_data and len(table_data) > 0:
            headers = list(table_data[0].keys())
            rows = [[Paragraph(f"<b>{escape(str(h))}</b>", cell_style) for h in headers]]
            for row in table_data:
                rows.append([Paragraph(escape(str(row.get(h, ""))), cell_style) for h in headers])
            col_width = (A4[0] - 1.5 * inch) / max(len(headers), 1)
            tbl = Table(rows, colWidths=[col_width] * len(headers), repeatRows=1)
            tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF2FA")),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#17243A")),
                        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("TOPPADDING", (0, 0), (-1, -1), 4),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                        ("LEFTPADDING", (0, 0), (-1, -1), 5),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ]
                )
            )
            story.append(Spacer(1, 4))
            story.append(tbl)
            story.append(Spacer(1, 8))

    doc.build(story)
    data = buffer.getvalue()
    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(data)
    return data


def markdown_to_sections(markdown_text: str, default_heading: str = "Report") -> List[Dict[str, Any]]:
    """Split markdown text by level-2 headings into exportable report sections."""
    sections: List[Dict[str, Any]] = []
    current_heading = ""
    current_lines: List[str] = []

    for line in (markdown_text or "").splitlines():
        if line.startswith("## "):
            if current_heading or current_lines:
                sections.append({"heading": current_heading, "content": "\n".join(current_lines).strip()})
            current_heading = line[3:].strip()
            current_lines = []
        elif line.startswith("# ") and not current_heading and not current_lines:
            continue
        else:
            current_lines.append(line)

    if current_heading or current_lines:
        sections.append(
            {
                "heading": current_heading or default_heading,
                "content": "\n".join(current_lines).strip(),
            }
        )
    return sections
