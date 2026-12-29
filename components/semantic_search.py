"""Semantic & Hybrid Search component (BM25 + ChromaDB Vector + RRF + Cross-Encoder)."""

from __future__ import annotations

import html

import streamlit as st

from components.ui_helpers import navigate_to, render_empty_state, render_page_header
from config.settings import get_settings
from database.repositories import list_papers
from services.search_service import HybridSearchService
from services.vector_service import VectorService
from utils.helpers import truncate_text

EXAMPLE_QUERIES = [
    "Which papers use deep learning for medical image classification?",
    "What datasets are commonly used in fraud detection?",
    "Which studies discuss limitations of transformer models?",
    "What methodologies are used in stock market prediction?",
]


def render_semantic_search() -> None:
    render_page_header(
        "Semantic & Hybrid Search",
        "Search across uploaded papers using BM25 keyword retrieval, Sentence Transformer vector embeddings, RRF fusion, and Cross-Encoder reranking.",
        eyebrow="AI INTELLIGENCE",
    )

    papers = list_papers()
    if not papers:
        render_empty_state(
            "🔎",
            "No Documents Indexed Yet",
            "Upload academic PDFs in the Research Library to enable BM25 keyword and semantic vector search.",
        )
        return

    sync = VectorService().check_sync_status()
    if not sync["in_sync"] or sync["vector_count"] == 0:
        st.warning(
            f"Vector index status: **{sync['vector_count']}** vector(s) in ChromaDB vs **{sync['db_chunks']}** chunk(s) in SQLite. "
            "BM25 keyword search works immediately; click **Sync Vector Index** in Research Library or Settings for full hybrid vector search."
        )

    prefill = st.session_state.pop("prefill_search_query", "")
    default_q = prefill or st.session_state.get("hybrid_last_query", "")

    sc1, sc2, sc3, sc4 = st.columns([3.2, 1.15, 0.85, 1.0])
    with sc1:
        query = st.text_input(
            "Natural language query",
            value=default_q,
            placeholder="Ask a natural language question across your research corpus...",
            label_visibility="collapsed",
            key="search_query_input",
        )
    with sc2:
        mode = st.selectbox(
            "Retrieval Mode",
            ["hybrid", "bm25", "vector"],
            format_func=lambda m: {"hybrid": "Hybrid (BM25+Vec)", "bm25": "BM25 Keyword", "vector": "Semantic Vector"}[m],
            label_visibility="collapsed",
            key="search_mode_sel",
        )
    with sc3:
        top_k = st.selectbox(
            "Top K",
            [5, 8, 12, 20],
            index=1,
            format_func=lambda n: f"Top {n}",
            label_visibility="collapsed",
            key="search_topk_sel",
        )
    with sc4:
        do_search = st.button("Search", type="primary", width="stretch", key="search_run_btn")

    use_reranker = st.checkbox(
        "Enable Cross-Encoder reranking",
        value=get_settings().enable_reranker,
        key="search_reranker_chk",
    )

    # Quick example query pills
    with st.expander("Example natural language queries", expanded=False):
        ecols = st.columns(2)
        for i, ex in enumerate(EXAMPLE_QUERIES):
            with ecols[i % 2]:
                if st.button(ex, key=f"search_ex_{i}", width="stretch"):
                    st.session_state["prefill_search_query"] = ex
                    st.session_state["trigger_auto_search"] = True
                    st.rerun()

    auto_trigger = st.session_state.pop("trigger_auto_search", False)
    if (do_search or auto_trigger or prefill) and query.strip():
        st.session_state["hybrid_last_query"] = query.strip()
        with st.spinner("Running retrieval pipeline (preprocessing → BM25 → ChromaDB → fusion → rerank)..."):
            st.session_state["hybrid_search_output"] = HybridSearchService().search(
                query=query.strip(),
                top_k=top_k,
                mode=mode,
                use_reranker=use_reranker,
            )

    output = st.session_state.get("hybrid_search_output")
    if not output:
        return

    for w in output.get("warnings", []):
        st.info(w)

    results = output.get("results", [])
    st.markdown(
        f"""
        <div style="font-size:12.5px; color:#55637A; margin:6px 0 12px 0;">
            <b>Mode used:</b> <span class="rp-badge rp-badge-info">{html.escape(output['mode_used'].upper())}</span>
            <b>BM25 hits:</b> {output['bm25_hits']} &nbsp;|&nbsp;
            <b>Vector hits:</b> {output['vector_hits']} &nbsp;|&nbsp;
            <b>Cross-Encoder reranked:</b> {'Yes' if output['reranked'] else 'No'} &nbsp;|&nbsp;
            <b>Showing:</b> {len(results)} result(s)
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not results:
        render_empty_state(
            "📭",
            "No Matching Passages Found",
            "Try broader terms, switch retrieval mode, or upload additional papers relevant to this query.",
        )
        return

    for rank, hit in enumerate(results, start=1):
        score_pct = min(100, int(round(float(hit.get("final_score", 0.0)) * 100)))
        src_badges = "".join(
            f'<span class="rp-badge {"rp-badge-accent" if s == "Vector" else "rp-badge-info"}">{html.escape(s)}</span>'
            for s in hit.get("sources", [])
        )
        rerank_badge = (
            f'<span class="rp-badge rp-badge-success">Rerank: {hit["rerank_score"]:.3f}</span>'
            if hit.get("rerank_score") is not None
            else ""
        )
        excerpt = truncate_text(hit.get("content", ""), max_chars=420)
        st.markdown(
            f"""
            <div class="rp-result-card">
                <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:10px;">
                    <div class="rp-card-title">#{rank} &nbsp;{html.escape(hit.get('paper_title', 'Untitled'))}</div>
                    <span class="rp-badge rp-badge-info" style="flex-shrink:0;">Relevance: {score_pct}%</span>
                </div>
                <div class="rp-card-meta">
                    Page {hit.get('page_number', 1)} &nbsp;•&nbsp;
                    Section: {html.escape(hit.get('section_name', 'Body'))} &nbsp;•&nbsp;
                    Source: {html.escape(hit.get('file_name', ''))}
                </div>
                <div class="rp-excerpt">{html.escape(excerpt)}</div>
                <div>{src_badges}{rerank_badge}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        bc1, bc2, _ = st.columns([1.2, 1.2, 3.0])
        with bc1:
            if st.button("Open Paper Analysis", key=f"sr_open_an_{rank}_{hit['vector_id']}", width="stretch"):
                navigate_to("Paper Analysis", paper_id=hit["paper_id"])
        with bc2:
            if st.button("Summarize Paper", key=f"sr_open_sum_{rank}_{hit['vector_id']}", width="stretch"):
                navigate_to("AI Summarizer", paper_id=hit["paper_id"])
