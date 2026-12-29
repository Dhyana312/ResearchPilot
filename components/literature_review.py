"""Literature Review Generator component with verified references and DOCX/PDF export."""

from __future__ import annotations

import streamlit as st

from components.ui_helpers import render_empty_state, render_llm_notice, render_page_header
from config.settings import get_settings
from database.repositories import delete_literature_review, list_literature_reviews, list_papers
from services.literature_service import LiteratureReviewService
from utils.exporters import export_report_to_docx, export_report_to_pdf, markdown_to_sections
from utils.helpers import sanitize_filename


def render_literature_review() -> None:
    render_page_header(
        "Literature Review Generator",
        "Generate structured academic literature reviews strictly citing your selected uploaded papers — zero fabricated authors, journals, or DOIs.",
        eyebrow="RESEARCH SYNTHESIS",
    )
    render_llm_notice()

    papers = list_papers()
    if not papers:
        render_empty_state(
            "📖",
            "No Papers Available",
            "Upload academic PDFs in the Research Library to synthesize a literature review with verified references.",
        )
        return

    paper_map = {p.id: p for p in papers}
    selected_ids = st.multiselect(
        "Select source papers for this literature review",
        options=[p.id for p in papers],
        default=[p.id for p in papers[: min(4, len(papers))]],
        format_func=lambda pid: f"[P{pid}] {paper_map[pid].title[:75]} ({paper_map[pid].publication_year or 'n.d.'})",
        key="lit_papers_multi",
    )

    c1, c2, c3, c4 = st.columns([2.0, 2.0, 1.0, 1.4])
    with c1:
        topic = st.text_input(
            "Research topic / focus",
            placeholder="e.g., Deep Learning Approaches for Medical Imaging",
            key="lit_topic_input",
        )
    with c2:
        rev_title = st.text_input(
            "Review title (optional)",
            placeholder="Auto-generated if left blank",
            key="lit_title_input",
        )
    settings = get_settings()
    with c3:
        st.markdown("<div style='height:26px'></div>", unsafe_allow_html=True)
        use_llm = st.checkbox(
            "Use LLM",
            value=settings.is_llm_configured,
            disabled=not settings.is_llm_configured,
            key="lit_use_llm",
        )
    with c4:
        st.markdown("<div style='height:22px'></div>", unsafe_allow_html=True)
        gen_btn = st.button("📖 Generate Review", type="primary", width="stretch", key="lit_gen_btn")

    if gen_btn:
        if not selected_ids:
            st.warning("Select at least one paper.")
        else:
            with st.spinner("Synthesizing structured literature review and verifying citations..."):
                res = LiteratureReviewService().generate_review(
                    paper_ids=selected_ids,
                    title=rev_title.strip() or None,
                    topic=topic.strip(),
                    use_llm=use_llm,
                )
            if res["success"]:
                st.success(f"Generated literature review: **{res['title']}** ({res['generation_method']})")
                st.session_state["active_review_id"] = res["review_id"]
                st.rerun()
            else:
                st.error(res["error"])

    reviews = list_literature_reviews()
    if not reviews:
        return

    st.markdown('<div class="rp-section-label" style="margin-top:16px;">Generated Literature Reviews</div>', unsafe_allow_html=True)
    rev_map = {r.id: r for r in reviews}
    ids = [r.id for r in reviews]
    active_id = st.session_state.get("active_review_id")
    default_idx = ids.index(active_id) if active_id in ids else 0

    rc1, rc2 = st.columns([4.0, 0.9])
    with rc1:
        chosen_id = st.selectbox(
            "Select review",
            options=ids,
            index=default_idx,
            format_func=lambda rid: f"{rev_map[rid].title} ({rev_map[rid].generation_method}) — {rev_map[rid].created_at.strftime('%Y-%m-%d %H:%M')}",
            label_visibility="collapsed",
            key="lit_saved_sel",
        )
    with rc2:
        if st.button("🗑️ Delete", key="lit_del_btn", width="stretch"):
            delete_literature_review(chosen_id)
            st.rerun()

    review = rev_map[chosen_id]
    with st.container(border=True):
        st.markdown(review.content_markdown)

    sections = markdown_to_sections(review.content_markdown, default_heading="Literature Review")
    stem = sanitize_filename(review.title[:55])
    ex1, ex2, _ = st.columns([1.2, 1.2, 2.6])
    with ex1:
        docx_bytes = export_report_to_docx(
            title=review.title,
            subtitle=f"Structured Literature Review • {len(review.paper_ids)} Verified Source Paper(s)",
            sections=sections,
            metadata={"Method": review.generation_method},
        )
        st.download_button(
            "⬇ Export DOCX",
            data=docx_bytes,
            file_name=f"{stem}.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            width="stretch",
            key="lit_dl_docx",
        )
    with ex2:
        pdf_bytes = export_report_to_pdf(
            title=review.title,
            subtitle=f"Structured Literature Review • {len(review.paper_ids)} Verified Source Paper(s)",
            sections=sections,
            metadata={"Method": review.generation_method},
        )
        st.download_button(
            "⬇ Export PDF",
            data=pdf_bytes,
            file_name=f"{stem}.pdf",
            mime="application/pdf",
            width="stretch",
            key="lit_dl_pdf",
        )
