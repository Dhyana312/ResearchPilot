"""RAG Research Assistant — Open evidence-grounded dialogue and citation stream."""

from __future__ import annotations

import html
from typing import List, Optional

import streamlit as st

from components.ui_helpers import (
    navigate_to,
    render_empty_state,
    render_llm_notice,
    render_page_header,
)
from database.repositories import get_notebook_paper_ids, list_notebooks, list_papers
from services.rag_service import RAGService


def render_research_assistant() -> None:
    render_page_header(
        "Research Assistant",
        "Ask evidence-based questions grounded strictly in your indexed sources, complete with verified inline citations and page numbers.",
        eyebrow="AI INTELLIGENCE",
    )
    render_llm_notice()

    papers = list_papers()
    if not papers:
        render_empty_state(
            "RAG",
            "Upload or Save Papers to Begin",
            "The Research Assistant retrieves evidence passages strictly from your workspace sources with verifiable page citations.",
        )
        return

    notebooks = list_notebooks()
    paper_map = {p.id: p for p in papers}

    pre_nb_id = st.session_state.pop("rag_selected_notebook_id", None)
    default_scope_idx = 1 if pre_nb_id and notebooks else 0

    sc1, sc2, sc3 = st.columns([1.4, 2.6, 1.0], vertical_alignment="bottom")
    with sc1:
        scope_mode = st.selectbox(
            "Knowledge scope",
            ["All Papers", "One Notebook", "Selected Papers"],
            index=default_scope_idx,
            key="rag_scope_mode",
        )

    scoped_ids: Optional[List[int]] = None
    with sc2:
        if scope_mode == "One Notebook":
            if notebooks:
                nb_ids = [nb["id"] for nb in notebooks]
                nb_map = {nb["id"]: f"{nb['name']} ({nb['paper_count']} papers)" for nb in notebooks}
                idx = nb_ids.index(pre_nb_id) if pre_nb_id in nb_ids else 0
                sel_nb = st.selectbox(
                    "Select notebook",
                    options=nb_ids,
                    index=idx,
                    format_func=lambda nid: nb_map[nid],
                    key="rag_nb_sel",
                )
                scoped_ids = get_notebook_paper_ids(sel_nb)
            else:
                st.caption("Create a notebook first in **My Notebooks**.")
                scoped_ids = []
        elif scope_mode == "Selected Papers":
            sel_papers = st.multiselect(
                "Choose source papers",
                options=[p.id for p in papers],
                default=[p.id for p in papers[: min(3, len(papers))]],
                format_func=lambda pid: f"{paper_map[pid].title[:65]} ({paper_map[pid].publication_year or 'n.d.'})",
                key="rag_papers_multi",
            )
            scoped_ids = sel_papers
        else:
            st.caption(f"Querying across all **{len(papers)}** workspace source(s).")

    with sc3:
        top_k = st.selectbox("Sources", [4, 6, 8, 10], index=1, key="rag_topk_sel")

    if "rag_history" not in st.session_state:
        st.session_state["rag_history"] = []

    question = st.text_area(
        "Research question",
        placeholder="e.g., Compare the datasets, evaluation metrics, and reported limitations across these studies...",
        height=120,
        key="rag_question_input",
    )

    bc1, bc2, _ = st.columns([1.45, 1.0, 2.75], vertical_alignment="center")
    with bc1:
        ask_btn = st.button(
            "Ask Research Assistant",
            icon=":material/psychology:",
            type="primary",
            width="stretch",
            key="rag_ask_btn",
        )
    with bc2:
        if st.button("Clear History", width="stretch", key="rag_clear_btn"):
            st.session_state["rag_history"] = []
            st.rerun()

    if ask_btn:
        if not question.strip():
            st.warning("Please enter a research question first.")
        elif scope_mode in ("One Notebook", "Selected Papers") and not scoped_ids:
            st.warning("Your selected scope contains no papers.")
        else:
            with st.spinner("Retrieving evidence passages and synthesizing cited answer..."):
                res = RAGService().ask(
                    question=question.strip(),
                    paper_ids=scoped_ids,
                    top_k=top_k,
                )
            st.session_state["rag_history"].insert(0, res)
            st.rerun()

    history = st.session_state.get("rag_history", [])
    if not history:
        st.caption("Grounded answers and verified source citations will appear here.")
        return

    for turn_idx, turn in enumerate(history):
        st.markdown(
            f'<div class="rp-reading-pane" style="max-width:none; padding:16px 22px; margin:16px 0 8px 0;">'
            f'<div class="rp-reading-kicker">Query · {html.escape(turn.get("method", ""))} · Mode {html.escape(turn.get("search_mode", "hybrid").upper())}</div>'
            f'<div style="font-family:var(--rp-font-display); font-size:19px; font-weight:700; color:var(--rp-text); margin-bottom:4px;">'
            f'{html.escape(turn.get("question", ""))}</div></div>',
            unsafe_allow_html=True,
        )
        st.markdown(turn.get("answer", ""))

        for w in turn.get("warnings", []):
            st.caption(f"Note: {w}")

        citations = turn.get("citations", [])
        if citations:
            with st.expander(f"Verified Sources & Page Citations ({len(citations)})", expanded=(turn_idx == 0), icon=":material/format_quote:"):
                for cit in citations:
                    ext_link_html = (
                        f' · <a href="{html.escape(cit["external_url"])}" target="_blank" style="color:#315BDB;font-weight:600;">Open Original Paper ↗</a>'
                        if cit.get("external_url")
                        else ""
                    )
                    st.markdown(
                        f'<div class="rp-feed-item" style="padding:10px 4px;">'
                        f'<div class="rp-row-title">[Source {cit["source_number"]}] {html.escape(cit["paper_title"])}</div>'
                        f'<div class="rp-row-meta">'
                        f'{html.escape(cit.get("authors_text") or "Author(s) not listed")} · '
                        f'{cit.get("publication_year") or "n.d."} · Page {cit["page_number"]} · '
                        f'Section {html.escape(cit["section_name"])} · Score {cit["score"]:.3f}{ext_link_html}</div>'
                        f'<div class="rp-excerpt">{html.escape(cit["excerpt"])}</div>'
                        f"</div>",
                        unsafe_allow_html=True,
                    )
                    if st.button(
                        f"Open '{cit['paper_title'][:42]}' →",
                        type="tertiary",
                        key=f"rag_open_{turn_idx}_{cit['source_number']}_{cit['paper_id']}",
                    ):
                        navigate_to("Paper Analysis", paper_id=cit["paper_id"])
