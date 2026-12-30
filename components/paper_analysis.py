"""Structured 15-field Paper Analysis Dossier with DOCX and PDF export."""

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
    ("research_objectives", "01 · Research Objectives"),
    ("problem_statement", "02 · Problem Statement"),
    ("research_methodology", "03 · Research Methodology"),
    ("experimental_setup", "04 · Experimental Setup"),
    ("main_findings", "05 · Main Findings"),
    ("results_and_metrics", "06 · Results & Performance Metrics"),
    ("research_contributions", "07 · Research Contributions"),
    ("limitations", "08 · Limitations"),
    ("future_directions", "09 · Future Research Directions"),
]


def _render_dossier_cell(label: str, value: str) -> None:
    text = value.strip() if value and value.strip() else NOT_STATED
    muted_style = "color:#697386; font-style:italic;" if text == NOT_STATED else ""
    st.markdown(
        f'<div class="rp-dossier-cell">'
        f'<div class="rp-dossier-label">{html.escape(label)}</div>'
        f'<div class="rp-dossier-body" style="{muted_style}">{html.escape(text)}</div>'
        f"</div>",
        unsafe_allow_html=True,
    )


def render_paper_analysis() -> None:
    render_page_header(
        "Paper Analysis",
        "Structured 15-field research extraction validated against Pydantic schemas and strictly grounded in uploaded paper text.",
        eyebrow="STRUCTURED ACADEMIC DOSSIER",
    )
    render_llm_notice()

    papers = list_papers()
    if not papers:
        render_empty_state(
            "15F",
            "No Papers Available for Analysis",
            "Upload PDFs in My Sources or save papers from Discover Research to run structured 15-field extraction.",
        )
        return

    paper_ids = [p.id for p in papers]
    paper_labels = {p.id: f"{p.title[:85]} ({p.publication_year or 'n.d.'})" for p in papers}
    default_id = st.session_state.get("selected_paper_id")
    default_idx = paper_ids.index(default_id) if default_id in paper_ids else 0

    sc1, sc2, sc3 = st.columns([3.0, 1.2, 1.25], vertical_alignment="bottom")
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
        run_btn = st.button("Run / Re-run Analysis", icon=":material/biotech:", type="primary", width="stretch", key="analysis_run_btn")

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
            "DOC",
            "Not Analyzed Yet",
            "Click 'Run / Re-run Analysis' above to extract all 15 structured research fields from this document.",
        )
        return

    an = paper.analysis

    algo_chips = render_chips(an.algorithms_used, "rp-badge-accent") or f'<span style="color:#697386;font-size:13.5px;">{NOT_STATED}</span>'
    ds_chips = render_chips(an.datasets_used, "rp-badge-warn") or f'<span style="color:#697386;font-size:13.5px;">{NOT_STATED}</span>'
    kw_chips = render_chips(paper.keywords[:10], "rp-badge-neutral") or ""

    # Clean Editorial Study Header (Spotlight anchor without redundant boxes below)
    st.markdown(
        f'<div class="rp-spotlight" style="margin-top:8px;">'
        f'<div style="margin-bottom:6px;">'
        f'<span class="rp-badge rp-badge-info">{html.escape(an.research_domain)}</span>'
        f'<span class="rp-badge rp-badge-neutral">Year {html.escape(an.publication_year)}</span>'
        f'<span class="rp-badge rp-badge-success">Method {html.escape(an.extraction_method)}</span>'
        f"</div>"
        f'<div class="rp-spotlight-title">{html.escape(an.research_title)}</div>'
        f'<div class="rp-spotlight-meta"><b>Authors:</b> {html.escape(an.authors)}</div>'
        f'<div style="display:grid; grid-template-columns:repeat(2, minmax(0, 1fr)); gap:14px; margin-top:10px; padding-top:10px; border-top:1px solid var(--rp-hairline);">'
        f'<div><div class="rp-mini-label" style="margin:0 0 4px 0;">Algorithms &amp; Models</div>{algo_chips}</div>'
        f'<div><div class="rp-mini-label" style="margin:0 0 4px 0;">Datasets</div>{ds_chips}</div>'
        f"</div>"
        f'{f"<div style=margin-top:10px;><div class=rp-mini-label style=margin:0 0 4px 0;>Keywords</div>{kw_chips}</div>" if kw_chips else ""}'
        f"</div>",
        unsafe_allow_html=True,
    )

    # Open 2-column Dossier Specification Cells (Top hairlines instead of 9 identical boxes)
    left, right = st.columns(2, gap="large")
    for idx, (field_key, label) in enumerate(ANALYSIS_FIELDS):
        val = getattr(an, field_key, NOT_STATED)
        with (left if idx % 2 == 0 else right):
            _render_dossier_cell(label, str(val))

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
            "Export DOCX",
            data=docx_bytes,
            file_name=f"{safe_stem}_analysis.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            icon=":material/download:",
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
            "Export PDF",
            data=pdf_bytes,
            file_name=f"{safe_stem}_analysis.pdf",
            mime="application/pdf",
            icon=":material/download:",
            width="stretch",
            key="analysis_dl_pdf",
        )
