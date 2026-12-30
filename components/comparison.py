"""Multi-paper Comparison Workbench — Side-by-side matrix & convergence/divergence columns."""

from __future__ import annotations

import html

import pandas as pd
import streamlit as st

from components.ui_helpers import render_empty_state, render_llm_notice, render_page_header
from config.settings import get_settings
from database.repositories import delete_comparison, list_comparisons, list_papers
from services.comparison_service import ComparisonService
from utils.exporters import export_report_to_docx, export_report_to_pdf
from utils.helpers import sanitize_filename


def render_comparison() -> None:
    render_page_header(
        "Paper Comparison",
        "Benchmark two or more research papers side-by-side across objectives, methodologies, algorithms, datasets, metrics, and limitations.",
        eyebrow="RESEARCH SYNTHESIS",
    )
    render_llm_notice()

    papers = list_papers()
    if len(papers) < 2:
        render_empty_state(
            "CMP",
            "Select At Least Two Papers",
            "Upload or save at least two research papers in My Sources to generate side-by-side comparison matrices.",
        )
        return

    paper_map = {p.id: p for p in papers}
    prefill = st.session_state.pop("cmp_prefill_ids", None)
    default_ids = [pid for pid in (prefill or [papers[0].id, papers[1].id]) if pid in paper_map]

    selected_ids = st.multiselect(
        "Select papers to compare (2 or more)",
        options=[p.id for p in papers],
        default=default_ids,
        format_func=lambda pid: f"[P{pid}] {paper_map[pid].title[:75]} ({paper_map[pid].publication_year or 'n.d.'})",
        key="cmp_papers_multi",
    )

    c1, c2, c3 = st.columns([2.4, 1.2, 1.3], vertical_alignment="bottom")
    with c1:
        custom_title = st.text_input(
            "Report title (optional)",
            placeholder="e.g., CNN vs Vision Transformer for Medical Imaging",
            key="cmp_title_input",
        )
    settings = get_settings()
    with c2:
        use_llm = st.checkbox(
            "AI Insights (LLM)",
            value=settings.is_llm_configured,
            disabled=not settings.is_llm_configured,
            key="cmp_use_llm",
        )
    with c3:
        run_btn = st.button(
            "Generate Comparison",
            icon=":material/compare_arrows:",
            type="primary",
            width="stretch",
            key="cmp_run_btn",
        )

    if run_btn:
        if len(selected_ids) < 2:
            st.warning("Please select at least two papers.")
        else:
            with st.spinner("Analyzing and comparing selected papers..."):
                res = ComparisonService().compare_papers(
                    paper_ids=selected_ids,
                    title=custom_title.strip() or None,
                    use_llm=use_llm,
                )
            if res["success"]:
                st.success(f"Comparison saved: **{res['title']}**")
                st.session_state["active_comparison_id"] = res["comparison_id"]
                st.rerun()
            else:
                st.error(res["error"])

    comparisons = list_comparisons()
    if not comparisons:
        return

    st.markdown('<div class="rp-section-label">Saved Comparison Reports</div>', unsafe_allow_html=True)
    comp_map = {c.id: c for c in comparisons}
    active_id = st.session_state.get("active_comparison_id")
    ids = [c.id for c in comparisons]
    default_idx = ids.index(active_id) if active_id in ids else 0

    sel_c1, sel_c2 = st.columns([4.0, 0.9], vertical_alignment="center")
    with sel_c1:
        chosen_id = st.selectbox(
            "Open saved report",
            options=ids,
            index=default_idx,
            format_func=lambda cid: f"{comp_map[cid].title}  ({comp_map[cid].created_at.strftime('%Y-%m-%d %H:%M')})",
            label_visibility="collapsed",
            key="cmp_saved_selector",
        )
    with sel_c2:
        if st.button("Delete", icon=":material/delete:", key="cmp_del_btn", width="stretch"):
            delete_comparison(chosen_id)
            st.rerun()

    report = comp_map[chosen_id]
    rows = report.comparison_table
    if rows:
        df = pd.DataFrame(rows)
        st.dataframe(df, width="stretch", hide_index=True, alt="Side-by-side comparison matrix across selected research papers")

    # Open Editorial Convergence & Divergence Columns (Zero Card Clutter)
    sc1, sc2 = st.columns(2, gap="large")
    with sc1:
        st.markdown('<div class="rp-section-label">Key Similarities</div>', unsafe_allow_html=True)
        sim_items = "".join(
            f'<div class="rp-compare-item">{html.escape(str(s))}</div>' for s in report.similarities
        )
        st.markdown(f'<div class="rp-compare-col" style="border-top-color:#047857;">{sim_items}</div>', unsafe_allow_html=True)

    with sc2:
        st.markdown('<div class="rp-section-label">Key Differences</div>', unsafe_allow_html=True)
        diff_items = "".join(
            f'<div class="rp-compare-item">{html.escape(str(d))}</div>' for d in report.differences
        )
        st.markdown(f'<div class="rp-compare-col" style="border-top-color:#315BDB;">{diff_items}</div>', unsafe_allow_html=True)

    if report.ai_insights:
        st.markdown('<div class="rp-section-label">Comparative Synthesis</div>', unsafe_allow_html=True)
        st.markdown(
            f'<div class="rp-reading-pane" style="max-width:none; padding:12px 20px 6px 20px; margin-bottom:4px;">'
            f'<div class="rp-reading-kicker">Cross-Study Insights · {html.escape(report.title[:70])}</div></div>',
            unsafe_allow_html=True,
        )
        st.markdown(report.ai_insights)

    sections = [
        {"heading": "Comparison Matrix", "table": rows},
        {"heading": "Key Similarities", "bullets": report.similarities},
        {"heading": "Key Differences", "bullets": report.differences},
        {"heading": "Comparative Insights", "content": report.ai_insights},
    ]
    stem = sanitize_filename(report.title[:50])
    ex1, ex2, _ = st.columns([1.2, 1.2, 2.6])
    with ex1:
        docx_data = export_report_to_docx(report.title, "Multi-Paper Comparative Research Matrix", sections)
        st.download_button(
            "Export DOCX",
            data=docx_data,
            file_name=f"{stem}.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            icon=":material/download:",
            width="stretch",
            key="cmp_dl_docx",
        )
    with ex2:
        pdf_data = export_report_to_pdf(report.title, "Multi-Paper Comparative Research Matrix", sections)
        st.download_button(
            "Export PDF",
            data=pdf_data,
            file_name=f"{stem}.pdf",
            mime="application/pdf",
            icon=":material/download:",
            width="stretch",
            key="cmp_dl_pdf",
        )
