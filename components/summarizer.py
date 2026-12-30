"""AI Summarizer — Focused academic reading canvas across 6 summary formats."""

from __future__ import annotations

import html

import streamlit as st

from components.ui_helpers import render_empty_state, render_llm_notice, render_page_header
from config.settings import get_settings
from database.repositories import get_paper_by_id, list_papers
from services.analysis_service import SUMMARY_FORMATS, AnalysisService
from utils.exporters import export_report_to_docx, export_report_to_pdf, markdown_to_sections
from utils.helpers import sanitize_filename


def render_summarizer() -> None:
    render_page_header(
        "AI Summarizer",
        "Generate executive, detailed, technical, methodology, findings, and limitations syntheses on a clean reading canvas.",
        eyebrow="AI INTELLIGENCE",
    )
    render_llm_notice()

    papers = list_papers()
    if not papers:
        render_empty_state(
            "SUM",
            "No Papers Available to Summarize",
            "Upload PDFs in My Sources or save papers from Discover Research to generate structured academic summaries.",
        )
        return

    paper_ids = [p.id for p in papers]
    paper_labels = {p.id: f"{p.title[:85]} ({p.publication_year or 'n.d.'})" for p in papers}
    default_id = st.session_state.get("selected_paper_id")
    default_idx = paper_ids.index(default_id) if default_id in paper_ids else 0

    c1, c2, c3, c4 = st.columns([2.4, 1.4, 0.85, 1.2], vertical_alignment="bottom")
    with c1:
        selected_id = st.selectbox(
            "Paper",
            options=paper_ids,
            index=default_idx,
            format_func=lambda pid: paper_labels[pid],
            key="sum_paper_sel",
        )
        st.session_state["selected_paper_id"] = selected_id
    with c2:
        fmt_key = st.selectbox(
            "Summary format",
            options=list(SUMMARY_FORMATS.keys()),
            format_func=lambda k: SUMMARY_FORMATS[k],
            key="sum_format_sel",
        )
    settings = get_settings()
    with c3:
        use_llm = st.checkbox(
            "LLM",
            value=settings.is_llm_configured,
            disabled=not settings.is_llm_configured,
            key="sum_use_llm",
        )
    with c4:
        gen_btn = st.button("Generate", icon=":material/auto_awesome:", type="primary", width="stretch", key="sum_generate_btn")

    paper = get_paper_by_id(selected_id)
    if gen_btn:
        with st.spinner(f"Generating {SUMMARY_FORMATS[fmt_key]}..."):
            res = AnalysisService().generate_summary(selected_id, summary_format=fmt_key, use_llm=use_llm)
        if res["success"]:
            st.success(f"Generated **{res['format_label']}** ({res['method_used']}).")
            st.session_state[f"last_sum_method_{selected_id}_{fmt_key}"] = res["method_used"]
            st.rerun()
        else:
            st.error(res["error"])

    tabs = st.tabs(list(SUMMARY_FORMATS.values()))
    analysis = paper.analysis if paper else None

    for tab, (key, label) in zip(tabs, SUMMARY_FORMATS.items()):
        with tab:
            content = getattr(analysis, f"summary_{key}", "") if analysis else ""
            if not content:
                st.caption(f"No {label.lower()} generated yet. Choose **{label}** above and click **Generate**.")
                continue

            st.markdown(
                f'<div class="rp-reading-pane" style="padding:14px 20px 8px 20px; margin-bottom:4px;">'
                f'<div class="rp-reading-kicker">{html.escape(label)} · {html.escape((paper.title if paper else "")[:75])}</div>'
                f"</div>",
                unsafe_allow_html=True,
            )
            st.markdown(content)
            st.space("small")

            sections = markdown_to_sections(content, default_heading=label)
            safe_stem = sanitize_filename((paper.title if paper else "paper")[:50])
            ec1, ec2, _ = st.columns([1.2, 1.2, 2.6])
            with ec1:
                docx_bytes = export_report_to_docx(
                    title=paper.title if paper else "Research Paper Summary",
                    subtitle=label,
                    sections=sections,
                    metadata={"Authors": paper.authors_text if paper else "", "Year": str(paper.publication_year or "n.d.") if paper else ""},
                )
                st.download_button(
                    f"DOCX ({label.split()[0]})",
                    data=docx_bytes,
                    file_name=f"{safe_stem}_{key}_summary.docx",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    icon=":material/download:",
                    width="stretch",
                    key=f"sum_dl_docx_{selected_id}_{key}",
                )
            with ec2:
                pdf_bytes = export_report_to_pdf(
                    title=paper.title if paper else "Research Paper Summary",
                    subtitle=label,
                    sections=sections,
                    metadata={"Authors": paper.authors_text if paper else "", "Year": str(paper.publication_year or "n.d.") if paper else ""},
                )
                st.download_button(
                    f"PDF ({label.split()[0]})",
                    data=pdf_bytes,
                    file_name=f"{safe_stem}_{key}_summary.pdf",
                    mime="application/pdf",
                    icon=":material/download:",
                    width="stretch",
                    key=f"sum_dl_pdf_{selected_id}_{key}",
                )
