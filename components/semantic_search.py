"""Semantic & Hybrid Search Inspector (BM25 + ChromaDB Vector + RRF + Cross-Encoder)."""

from __future__ import annotations

import html

import streamlit as st

from components.ui_helpers import (
    navigate_to,
    render_empty_state,
    render_page_header,
    render_stat_strip,
)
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
        "Query your local corpus with BM25 lexical matching, Sentence Transformer vectors, Reciprocal Rank Fusion, and Cross-Encoder reranking.",
        eyebrow="HYBRID NEURAL RETRIEVAL",
    )

    papers = list_papers()
    if not papers:
        render_empty_state(
            "HYB",
            "No Documents Indexed Yet",
            "Upload academic PDFs in My Sources to unlock BM25 keyword and semantic vector retrieval.",
        )
        return

    sync = VectorService().check_sync_status()
    if not sync["in_sync"] or sync["vector_count"] == 0:
        st.warning(
            f"Vector index status: **{sync['vector_count']}** vector(s) vs **{sync['db_chunks']}** chunk(s). "
            "BM25 keyword retrieval runs immediately; sync the index in **My Sources** or **Settings** for full hybrid vector search."
        )

    prefill = st.session_state.pop("prefill_search_query", "")
    if prefill:
        st.session_state["search_query_input"] = prefill
    elif "search_query_input" not in st.session_state:
        st.session_state["search_query_input"] = st.session_state.get("hybrid_last_query", "")

    # Shared Borderless Command Search Bar
    with st.container(key="sem_search_area"):
        sc1, sc2, sc3, sc4 = st.columns([3.3, 1.25, 0.9, 1.05], vertical_alignment="center")
        with sc1:
            query = st.text_input(
                "Natural language query",
                placeholder="Ask a natural language question across your indexed papers...",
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
            do_search = st.button("Search", icon=":material/search:", type="primary", width="stretch", key="search_run_btn")

    use_reranker = st.checkbox(
        "Enable Cross-Encoder reranking",
        value=get_settings().enable_reranker,
        key="search_reranker_chk",
    )

    with st.expander("Example natural language queries", expanded=False):
        with st.container(horizontal=True, gap="small", key="home_suggestions_row"):
            for i, ex in enumerate(EXAMPLE_QUERIES):
                if st.button(ex, icon=":material/north_east:", key=f"search_ex_{i}"):
                    st.session_state["prefill_search_query"] = ex
                    st.session_state["trigger_auto_search"] = True
                    st.rerun()

    auto_trigger = st.session_state.pop("trigger_auto_search", False)
    if (do_search or auto_trigger or prefill) and query.strip():
        st.session_state["hybrid_last_query"] = query.strip()
        with st.spinner("Running retrieval pipeline (preprocessing -> BM25 -> ChromaDB -> RRF -> rerank)..."):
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
    render_stat_strip(
        [
            ("Mode Used", output["mode_used"].upper(), "Retrieval strategy"),
            ("BM25 Hits", output["bm25_hits"], "Lexical matches"),
            ("Vector Hits", output["vector_hits"], "Semantic matches"),
            ("Cross-Encoder", "Active" if output["reranked"] else "Off", f"{len(results)} returned"),
        ]
    )

    if not results:
        render_empty_state(
            "0",
            "No Matching Passages Found",
            "Try broader terms, switch retrieval mode, or upload additional PDFs relevant to this topic.",
        )
        return

    # Open Passage Feed (Zero card boxes)
    for rank, hit in enumerate(results, start=1):
        score_pct = min(100, int(round(float(hit.get("final_score", 0.0)) * 100)))
        src_badges = "".join(
            f'<span class="rp-badge {"rp-badge-accent" if s == "Vector" else "rp-badge-info"}">{html.escape(s)}</span>'
            for s in hit.get("sources", [])
        )
        rerank_badge = (
            f'<span class="rp-badge rp-badge-success">Rerank {hit["rerank_score"]:.3f}</span>'
            if hit.get("rerank_score") is not None
            else ""
        )
        excerpt = truncate_text(hit.get("content", ""), max_chars=420)

        st.markdown(
            f'<div class="rp-feed-item">'
            f'<div style="display:flex; justify-content:space-between; align-items:flex-start; gap:10px;">'
            f'<div class="rp-feed-title">#{rank} · {html.escape(hit.get("paper_title", "Untitled"))}</div>'
            f'<span class="rp-badge rp-badge-info" style="flex-shrink:0;">Relevance {score_pct}%</span>'
            f"</div>"
            f'<div class="rp-feed-meta">Page {hit.get("page_number", 1)} · Section {html.escape(hit.get("section_name", "Body"))} · {html.escape(hit.get("file_name", ""))}</div>'
            f'<div class="rp-excerpt">{html.escape(excerpt)}</div>'
            f"<div>{src_badges}{rerank_badge}</div>"
            f"</div>",
            unsafe_allow_html=True,
        )

        bc1, bc2, _ = st.columns([1.2, 1.2, 3.0])
        with bc1:
            if st.button("Open Analysis →", type="tertiary", icon=":material/biotech:", key=f"sr_open_an_{rank}_{hit['vector_id']}"):
                navigate_to("Paper Analysis", paper_id=hit["paper_id"])
        with bc2:
            if st.button("Summarise →", type="tertiary", icon=":material/summarize:", key=f"sr_open_sum_{rank}_{hit['vector_id']}"):
                navigate_to("AI Summarizer", paper_id=hit["paper_id"])
