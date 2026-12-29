"""Structured 15-field Paper Analysis component with DOCX and PDF export."""

from __future__ import annotations

import html

import streamlit as st

from components.ui_helpers import (
    render_chips,
    render_empty_state,
    render_llm_notice,
    render_page_header,
)
from config.settings import get_settings
from database.repositories import get_paper_by_id, list_papers
from services.analysis_service import AnalysisService
from services.knowledge_graph_service import KnowledgeGraphService
from utils.exporters import export_report_to_docx, export_report_to_pdf
from utils.helpers import NOT_STATED, sanitize_filename

ANALYSIS_FIELDS = [
    ("research_objectives", "Research Objectives"),
    ("problem_statement", "Problem Statement"),
    ("research_methodology", "Research Methodology"),
    ("experimental_setup", "Experimental Setup"),
    ("main_findings", "Main Findings"),
    ("results_and_metrics", "Results & Performance Metrics"),
    ("research_contributions", "Research Contributions"),
    ("limitations", "Limitations"),
    ("future_directions", "Future Research Directions"),
]


def _render_field_card(label: str, value: str) -> None:
    text = value.strip() if value and value.strip() else NOT_STATED
    muted_style = "color:#718096; font-style:italic;" if text == NOT_STATED else ""
    st.markdown(
        f"""
        <div class="rp-field-card">
            <div class="rp-field-label">{html.escape(label)}</div>
            <div class="rp-field-body" style="{muted_style}">{html.escape(text)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_paper_analysis() -> None:
    render_page_header(
        "AI Paper Analysis",
        "Structured 15-field research extraction validated with Pydantic schemas and strictly grounded in uploaded paper text.",
        eyebrow="AI INTELLIGENCE",
    )
    render_llm_notice()

    papers = list_papers()
    if not papers:
        render_empty_state(
            "🔬",
            "No Papers Available for Analysis",
            "Upload at least one academic PDF in the Research Library to run structured extraction.",
        )
        return

    paper_ids = [p.id for p in papers]
    paper_labels = {p.id: f"{p.title[:85]} ({p.publication_year or 'n.d.'})" for p in papers}
    default_id = st.session_state.get("selected_paper_id")
    default_idx = paper_ids.index(default_id) if default_id in paper_ids else 0

    sc1, sc2, sc3 = st.columns([3.0, 1.2, 1.2])
    with sc1:
        selected_id = st.selectbox(
            "Select paper",
            options=paper_ids,
            index=default_idx,
            format_func=lambda pid: paper_labels[pid],
            key="analysis_paper_selector",
        )
        st.session_state["selected_paper_id"] = selected_id
    settings = get_settings()
    with sc2:
        use_llm = st.checkbox(
            "Use LLM (if configured)",
            value=settings.is_llm_configured,
            disabled=not settings.is_llm_configured,
            key="analysis_use_llm",
        )
    with sc3:
        run_btn = st.button("🔬 Run / Re-run Analysis", type="primary", width="stretch", key="analysis_run_btn")

    if run_btn:
        with st.spinner("Extracting structured 15-field analysis..."):
            res = AnalysisService().analyze_paper(selected_id, use_llm=use_llm)
        if res["success"]:
            KnowledgeGraphService().rebuild_graph()
            st.success(f"Analysis saved (method: **{res['extraction_method']}**).")
            st.rerun()
        else:
            st.error(res["error"])

    paper = get_paper_by_id(selected_id)
    if not paper or not paper.analysis:
        render_empty_state(
            "📋",
            "Not Analyzed Yet",
            "Click 'Run / Re-run Analysis' above to extract all 15 structured research fields from this document.",
        )
        return

    an = paper.analysis

    # Overview metadata banner
    algo_chips = render_chips(an.algorithms_used, "rp-badge-accent") or f'<span style="color:#718096;font-size:12.5px;">{NOT_STATED}</span>'
    ds_chips = render_chips(an.datasets_used, "rp-badge-warn") or f'<span style="color:#718096;font-size:12.5px;">{NOT_STATED}</span>'
    kw_chips = render_chips(paper.keywords[:10], "rp-badge-neutral") or ""

    st.markdown(
        f"""
        <div class="rp-card" style="padding:18px 20px;">
            <div style="margin-bottom:6px;">
                <span class="rp-badge rp-badge-info">{html.escape(an.research_domain)}</span>
                <span class="rp-badge rp-badge-neutral">Year: {html.escape(an.publication_year)}</span>
                <span class="rp-badge rp-badge-success">Method: {html.escape(an.extraction_method)}</span>
            </div>
            <div class="rp-card-title" style="font-size:17px;">{html.escape(an.research_title)}</div>
            <div class="rp-card-meta"><b>Authors:</b> {html.escape(an.authors)}</div>
            <div style="margin-top:8px; font-size:12px;"><b>Algorithms / Models:</b><br>{algo_chips}</div>
            <div style="margin-top:8px; font-size:12px;"><b>Datasets:</b><br>{ds_chips}</div>
            {f'<div style="margin-top:8px; font-size:12px;"><b>Keywords:</b><br>{kw_chips}</div>' if kw_chips else ''}
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Render remaining structured fields cleanly in 2 columns
    left, right = st.columns(2)
    for idx, (field_key, label) in enumerate(ANALYSIS_FIELDS):
        val = getattr(an, field_key, NOT_STATED)
        with (left if idx % 2 == 0 else right):
            _render_field_card(label, str(val))

    # Exports
    export_sections = [
        {"heading": "Paper Overview", "content": f"Title: {an.research_title}\nAuthors: {an.authors}\nYear: {an.publication_year}\nDomain: {an.research_domain}"},
        {"heading": "Algorithms Used", "bullets": an.algorithms_used or [NOT_STATED]},
        {"heading": "Datasets Used", "bullets": an.datasets_used or [NOT_STATED]},
    ] + [{"heading": label, "content": str(getattr(an, fk, NOT_STATED))} for fk, label in ANALYSIS_FIELDS]

    safe_stem = sanitize_filename(paper.title[:50])
    ex1, ex2, _ = st.columns([1.2, 1.2, 2.6])
    with ex1:
        docx_bytes = export_report_to_docx(
            title=f"Paper Analysis: {an.research_title}",
            subtitle="Structured 15-Field Research Extraction Report",
            sections=export_sections,
            metadata={"Method": an.extraction_method, "Domain": an.research_domain},
        )
        st.download_button(
            "⬇ Export DOCX",
            data=docx_bytes,
            file_name=f"{safe_stem}_analysis.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            width="stretch",
            key="analysis_dl_docx",
        )
    with ex2:
        pdf_bytes = export_report_to_pdf(
            title=f"Paper Analysis: {an.research_title}",
            subtitle="Structured 15-Field Research Extraction Report",
            sections=export_sections,
            metadata={"Method": an.extraction_method, "Domain": an.research_domain},
        )
        st.download_button(
            "⬇ Export PDF",
            data=pdf_bytes,
            file_name=f"{safe_stem}_analysis.pdf",
            mime="application/pdf",
            width="stretch",
            key="analysis_dl_pdf",
        )
