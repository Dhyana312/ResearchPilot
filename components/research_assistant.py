"""RAG-powered Research Assistant component with scoped retrieval and verified citations."""

from __future__ import annotations

import html
from typing import List, Optional

import streamlit as st

from components.ui_helpers import navigate_to, render_empty_state, render_llm_notice, render_page_header
from database.repositories import get_notebook_paper_ids, list_notebooks, list_papers
from services.rag_service import RAGService


def render_research_assistant() -> None:
    render_page_header(
        "RAG Research Assistant",
        "Ask evidence-based questions grounded strictly in your uploaded papers, complete with inline citations and exact page numbers.",
        eyebrow="AI INTELLIGENCE",
    )
    render_llm_notice()

    papers = list_papers()
    if not papers:
        render_empty_state(
            "🤖",
            "Upload Papers to Start Asking Questions",
            "The Research Assistant retrieves passages strictly from your uploaded PDFs so every answer is backed by real evidence and page citations.",
        )
        return

    notebooks = list_notebooks()
    paper_map = {p.id: p for p in papers}

    # Scope selector
    pre_nb_id = st.session_state.pop("rag_selected_notebook_id", None)
    default_scope_idx = 1 if pre_nb_id and notebooks else 0

    sc1, sc2, sc3 = st.columns([1.4, 2.6, 1.0])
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
            st.markdown(
                f"<div style='padding-top:29px; font-size:13px; color:#55637A;'>Searching across all <b>{len(papers)}</b> uploaded paper(s).</div>",
                unsafe_allow_html=True,
            )

    with sc3:
        top_k = st.selectbox("Sources", [4, 6, 8, 10], index=1, key="rag_topk_sel")

    # Initialize chat history
    if "rag_history" not in st.session_state:
        st.session_state["rag_history"] = []

    question = st.text_area(
        "Ask a research question",
        placeholder="e.g., Compare the datasets and limitations reported in these papers. Which model achieved the highest accuracy?",
        height=90,
        key="rag_question_input",
    )

    bc1, bc2, _ = st.columns([1.4, 1.0, 2.8])
    with bc1:
        ask_btn = st.button("🔎 Ask Research Assistant", type="primary", width="stretch", key="rag_ask_btn")
    with bc2:
        if st.button("Clear History", width="stretch", key="rag_clear_btn"):
            st.session_state["rag_history"] = []
            st.rerun()

    if ask_btn:
        if not question.strip():
            st.warning("Please enter a question first.")
        elif scope_mode in ("One Notebook", "Selected Papers") and not scoped_ids:
            st.warning("Your selected scope contains no papers. Choose at least one paper or notebook with papers.")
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
        st.caption("Your Q&A history and verified source citations will appear here.")
        return

    for turn_idx, turn in enumerate(history):
        with st.container(border=True):
            st.markdown(
                f"""
                <div style="border-left:4px solid #3457A4; padding-left:12px; margin-bottom:8px;">
                    <div style="font-size:11px; font-weight:700; text-transform:uppercase; letter-spacing:0.06em; color:#3457A4;">
                        Question • {html.escape(turn.get('method', ''))} • Mode: {html.escape(turn.get('search_mode', 'hybrid').upper())}
                    </div>
                    <div style="font-size:15px; font-weight:700; color:#17243A; margin:4px 0 4px 0;">
                        {html.escape(turn.get('question', ''))}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.markdown(turn.get("answer", ""))

        for w in turn.get("warnings", []):
            st.caption(f"ℹ️ {w}")

        citations = turn.get("citations", [])
        if citations:
            with st.expander(f"📎 Verified Sources & Page Citations ({len(citations)})", expanded=(turn_idx == 0)):
                for cit in citations:
                    ext_link_html = (
                        f' &nbsp;•&nbsp; <a href="{html.escape(cit["external_url"])}" target="_blank" style="color:#2E52A8;font-weight:600;">Open Original Paper ↗</a>'
                        if cit.get("external_url")
                        else ""
                    )
                    st.markdown(
                        f"""
                        <div class="rp-result-card" style="padding:14px 18px; margin-bottom:9px;">
                            <div class="rp-card-title" style="font-size:16.5px;">
                                [Source {cit['source_number']}] {html.escape(cit['paper_title'])}
                            </div>
                            <div class="rp-card-meta">
                                {html.escape(cit.get('authors_text') or 'Author(s) not listed')} &nbsp;•&nbsp;
                                {cit.get('publication_year') or 'n.d.'} &nbsp;•&nbsp;
                                Page {cit['page_number']} &nbsp;•&nbsp;
                                Section: {html.escape(cit['section_name'])} &nbsp;•&nbsp;
                                Score: {cit['score']:.3f}{ext_link_html}
                            </div>
                            <div class="rp-excerpt">{html.escape(cit['excerpt'])}</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                    if st.button(
                        f"Open '{cit['paper_title'][:42]}'",
                        key=f"rag_open_{turn_idx}_{cit['source_number']}_{cit['paper_id']}",
                    ):
                        navigate_to("Paper Analysis", paper_id=cit["paper_id"])
