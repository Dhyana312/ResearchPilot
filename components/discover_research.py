"""Global Multi-Source Research Discovery UI (OpenAlex, Crossref, Semantic Scholar, arXiv, PubMed)."""

from __future__ import annotations

import html
import math
from collections import Counter

import plotly.express as px
import streamlit as st

from components.ui_helpers import (
    apply_plotly_theme,
    navigate_to,
    render_empty_state,
    render_page_header,
)
from config.settings import get_settings
from database.repositories import list_notebooks, save_discovered_paper
from services.analysis_service import AnalysisService
from services.citation_service import format_apa_citation, format_bibtex_citation
from services.knowledge_graph_service import KnowledgeGraphService
from services.pdf_service import upload_and_process_pdf
from services.research_discovery import (
    ALL_DISCOVERY_SOURCES,
    download_pdf_from_url,
    filter_and_sort_results,
    search_all_sources,
)
from services.vector_service import VectorService
from utils.helpers import sanitize_filename, truncate_text

SOURCE_BADGE_CLASS = {
    "OpenAlex": "rp-badge-info",
    "Crossref": "rp-badge-neutral",
    "Semantic Scholar": "rp-badge-violet",
    "arXiv": "rp-badge-warn",
    "PubMed": "rp-badge-success",
    "CORE": "rp-badge-accent",
}


def _import_or_save_paper(item: dict, notebook_id: int | None = None, auto_analyze: bool = False) -> tuple[bool, int | None, str]:
    """Save a discovered paper into SQLite (and index/analyze if requested)."""
    res = save_discovered_paper(item, notebook_id=notebook_id)
    if not res["success"]:
        return False, None, res.get("error", "Could not save paper.")
    pid = res["paper_id"]
    if not res["already_existed"]:
        try:
            VectorService().index_paper_chunks(pid)
        except Exception:
            pass
    if auto_analyze:
        AnalysisService().analyze_paper(pid, use_llm=get_settings().is_llm_configured)
        KnowledgeGraphService().rebuild_graph()
    msg = (
        f"Paper already in My Sources ('{item['title'][:60]}')."
        if res["already_existed"]
        else f"Saved '{item['title'][:65]}' to My Sources."
    )
    if res.get("linked_notebook"):
        msg += " Added to selected notebook."
    return True, pid, msg


def render_discover_research() -> None:
    render_page_header(
        "Discover Research",
        "Search millions of real academic papers in parallel across OpenAlex, Crossref, Semantic Scholar, arXiv, and PubMed — merged, deduplicated, and ready for analysis.",
        eyebrow="GLOBAL DISCOVERY ENGINE",
    )

    prefill = st.session_state.pop("prefill_search_query", "")
    auto_trigger = st.session_state.pop("trigger_auto_search", False)
    if prefill:
        st.session_state["disc_query_text"] = prefill

    # Prominent Search Panel
    with st.container(border=True):
        sc1, sc2 = st.columns([4.2, 1.1])
        with sc1:
            query = st.text_input(
                "Academic search query",
                value=st.session_state.get("disc_query_text", ""),
                placeholder="Search topics, paper titles, authors, DOIs, or scientific questions...",
                label_visibility="collapsed",
                key="disc_query_input",
            )
        with sc2:
            search_btn = st.button("🔎  Search All APIs", type="primary", width="stretch", key="disc_run_search_btn")

        ac1, ac2 = st.columns([3.4, 1.2])
        with ac1:
            chosen_sources = st.pills(
                "Connected databases",
                options=ALL_DISCOVERY_SOURCES,
                default=ALL_DISCOVERY_SOURCES,
                selection_mode="multi",
                key="disc_sources_pills",
            ) or list(ALL_DISCOVERY_SOURCES)
        with ac2:
            per_source = st.selectbox(
                "Results per source",
                [8, 12, 18],
                index=1,
                key="disc_per_source_sel",
            )

    if (search_btn or auto_trigger) and query.strip():
        st.session_state["disc_query_text"] = query.strip()
        st.session_state["disc_page"] = 1
        with st.spinner("Searching OpenAlex, Crossref, Semantic Scholar, arXiv, and PubMed in parallel..."):
            st.session_state["disc_raw_payload"] = search_all_sources(
                query=query.strip(),
                sources=list(chosen_sources),
                per_source_limit=per_source,
            )

    payload = st.session_state.get("disc_raw_payload")
    if not payload:
        render_empty_state(
            "🌐",
            "Global Academic Search Across 5 Live Databases",
            "Enter any research topic, scientific question, author name, or DOI above. Results are fetched live from official APIs, deduplicated by DOI & title similarity, and never fabricated.",
        )
        # Quick topic pills
        st.markdown('<div class="rp-mini-label">Popular Searches</div>', unsafe_allow_html=True)
        qcols = st.columns(3)
        samples = [
            "Retrieval Augmented Generation",
            "Explainable AI Healthcare",
            "Transformer Vision Classification",
            "Graph Neural Networks Fraud",
            "Federated Learning Privacy",
            "LLM Hallucination Mitigation",
        ]
        for i, sp in enumerate(samples):
            with qcols[i % 3]:
                if st.button(f"🔍  {sp}", key=f"disc_sample_{i}", width="stretch"):
                    st.session_state["prefill_search_query"] = sp
                    st.session_state["trigger_auto_search"] = True
                    st.rerun()
        return

    raw_results = payload.get("results") or []
    src_counts = payload.get("source_counts") or {}
    errors = payload.get("errors") or {}

    # Source summary strip + Google Scholar external link
    stat_bits = " &nbsp;|&nbsp; ".join(
        f"<b>{html.escape(s)}:</b> {cnt}" for s, cnt in src_counts.items()
    )
    st.markdown(
        f"""
        <div class="rp-card" style="padding:14px 20px; margin-bottom:12px;">
            <div style="font-size:15px; color:#132038;">
                Found <b>{len(raw_results)}</b> unique paper(s) for <i>“{html.escape(payload['query'])}”</i>
                (<b>{payload.get('duplicates_removed', 0)}</b> duplicate(s) merged across APIs)
            </div>
            <div style="font-size:13.5px; color:#556680; margin-top:4px;">{stat_bits}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if errors:
        with st.expander("Some sources returned temporary warnings", expanded=False):
            for sname, msg in errors.items():
                st.caption(f"• **{sname}**: {msg}")

    # Filter & Sort Controls
    all_domains = ["All"] + sorted({r.get("domain") or "General Research" for r in raw_results})
    fc1, fc2, fc3, fc4, fc5 = st.columns([1.2, 1.3, 1.2, 1.0, 1.1])
    with fc1:
        year_range = st.slider("Year range", 1995, 2026, (2015, 2026), key="disc_year_slider")
    with fc2:
        sel_domain = st.selectbox("Research domain", all_domains, key="disc_domain_sel")
    with fc3:
        venue_q = st.text_input("Venue / journal", placeholder="e.g., Nature, IEEE...", key="disc_venue_input")
    with fc4:
        oa_only = st.checkbox("Open Access only", value=False, key="disc_oa_chk")
    with fc5:
        sort_by = st.selectbox("Sort by", ["Relevance", "Citations", "Newest"], key="disc_sort_sel")

    filtered = filter_and_sort_results(
        raw_results,
        year_from=year_range[0],
        year_to=year_range[1],
        domain=sel_domain,
        venue_filter=venue_q,
        open_access_only=oa_only,
        sort_by=sort_by,
    )

    gs_col1, gs_col2, _ = st.columns([1.6, 1.6, 2.5])
    with gs_col1:
        if payload.get("google_scholar_url"):
            st.link_button("↗ Search on Google Scholar", payload["google_scholar_url"], width="stretch")
    with gs_col2:
        show_charts = st.toggle("Show Discovery Analytics", value=False, key="disc_show_charts_toggle")

    if show_charts and filtered:
        ch1, ch2 = st.columns(2)
        with ch1:
            yr_counts = Counter(r["year"] for r in filtered if r.get("year"))
            if yr_counts:
                yrs = sorted(yr_counts)
                fig_y = px.bar(x=yrs, y=[yr_counts[y] for y in yrs], title="Results by Publication Year", color_discrete_sequence=["#2E52A8"])
                fig_y = apply_plotly_theme(fig_y, height=260)
                st.plotly_chart(fig_y, width="stretch", key="disc_year_chart")
        with ch2:
            src_c = Counter(s for r in filtered for s in (r.get("sources") or []))
            if src_c:
                fig_s = px.bar(x=list(src_c.keys()), y=list(src_c.values()), title="Results by Source Database", color_discrete_sequence=["#6355D8"])
                fig_s = apply_plotly_theme(fig_s, height=260)
                st.plotly_chart(fig_s, width="stretch", key="disc_src_chart")

    if not filtered:
        st.info("No papers match your active filters. Try widening the year range or clearing the venue filter.")
        return

    # Pagination
    page_size = 8
    total_pages = max(1, math.ceil(len(filtered) / page_size))
    current_page = min(max(1, st.session_state.get("disc_page", 1)), total_pages)
    st.session_state["disc_page"] = current_page
    start = (current_page - 1) * page_size
    page_items = filtered[start : start + page_size]

    notebooks = list_notebooks()
    nb_map = {nb["id"]: nb["name"] for nb in notebooks}
    compare_basket: list[int] = st.session_state.get("disc_compare_basket", [])

    if compare_basket:
        cc1, cc2 = st.columns([3.5, 1.5])
        with cc1:
            st.info(f"**{len(compare_basket)}** paper(s) queued for comparison.")
        with cc2:
            if st.button("⚖️ Open Comparison", type="primary", key="disc_open_compare_btn", width="stretch", disabled=len(compare_basket) < 2):
                st.session_state["cmp_prefill_ids"] = list(compare_basket)
                st.session_state["disc_compare_basket"] = []
                navigate_to("Paper Comparison")

    st.caption(f"Showing **{start + 1}–{min(start + page_size, len(filtered))}** of **{len(filtered)}** filtered paper(s) — Page **{current_page}/{total_pages}**")

    for offset, item in enumerate(page_items):
        idx = start + offset
        src_badges = "".join(
            f'<span class="rp-badge {SOURCE_BADGE_CLASS.get(s, "rp-badge-neutral")}">{html.escape(s)}</span>'
            for s in (item.get("sources") or [])
        )
        oa_badge = '<span class="rp-badge rp-badge-success">Open Access</span>' if item.get("is_open_access") else ""
        cit_badge = (
            f'<span class="rp-badge rp-badge-accent">Citations: {int(item["citations"]):,}</span>'
            if item.get("citations") is not None
            else ""
        )
        rel_pct = int(round(float(item.get("relevance_score") or 0.5) * 100))
        rel_badge = f'<span class="rp-badge rp-badge-neutral">Match: {rel_pct}%</span>'

        authors_disp = html.escape(item.get("authors_text") or "Authors not listed")
        year_disp = str(item.get("year") or "n.d.")
        venue_disp = html.escape(item.get("venue") or "Venue unavailable")
        doi_disp = f" • DOI: <code>{html.escape(item['doi'])}</code>" if item.get("doi") else ""
        dom_disp = html.escape(item.get("domain") or "General Research")
        abs_disp = html.escape(truncate_text(item.get("abstract") or "Abstract not provided by the source API.", 460))

        st.markdown(
            f"""
            <div class="rp-result-card">
                <div style="margin-bottom:8px;">{src_badges}{oa_badge}{cit_badge}{rel_badge}</div>
                <div class="rp-card-title" style="font-size:20px;">{html.escape(item['title'])}</div>
                <div class="rp-card-meta">
                    <b>{authors_disp}</b> &nbsp;•&nbsp; {year_disp} &nbsp;•&nbsp; {venue_disp} &nbsp;•&nbsp; {dom_disp}{doi_disp}
                </div>
                <div class="rp-card-body">{abs_disp}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Action Row
        b1, b2, b3, b4, b5, b6 = st.columns([1.15, 1.05, 1.0, 1.0, 1.1, 1.0])
        with b1:
            if st.button("➕ My Sources", key=f"disc_save_{idx}", width="stretch"):
                ok, pid, msg = _import_or_save_paper(item)
                if ok:
                    st.success(msg)
                else:
                    st.error(msg)
        with b2:
            if notebooks:
                pick_nb = st.selectbox(
                    "Notebook",
                    options=list(nb_map.keys()),
                    format_func=lambda nid: nb_map[nid][:18],
                    index=None,
                    placeholder="Notebook...",
                    label_visibility="collapsed",
                    key=f"disc_nb_pick_{idx}",
                )
                if pick_nb is not None:
                    ok, pid, msg = _import_or_save_paper(item, notebook_id=pick_nb)
                    st.toast(msg) if ok else st.error(msg)
            else:
                if st.button("📓 Notebook", key=f"disc_no_nb_{idx}", width="stretch"):
                    navigate_to("My Notebooks")
        with b3:
            if st.button("🔬 Analyse", key=f"disc_an_{idx}", width="stretch"):
                with st.spinner("Saving & analysing paper..."):
                    ok, pid, msg = _import_or_save_paper(item, auto_analyze=True)
                if ok and pid:
                    navigate_to("Paper Analysis", paper_id=pid)
                else:
                    st.error(msg)
        with b4:
            if st.button("📝 Summarise", key=f"disc_sum_{idx}", width="stretch"):
                with st.spinner("Saving paper for summary..."):
                    ok, pid, msg = _import_or_save_paper(item)
                if ok and pid:
                    navigate_to("AI Summarizer", paper_id=pid)
                else:
                    st.error(msg)
        with b5:
            if st.button("⚖️ Compare", key=f"disc_cmp_{idx}", width="stretch"):
                ok, pid, msg = _import_or_save_paper(item)
                if ok and pid:
                    basket = list(st.session_state.get("disc_compare_basket", []))
                    if pid not in basket:
                        basket.append(pid)
                        st.session_state["disc_compare_basket"] = basket
                    st.toast(f"Queued for comparison ({len(basket)} selected).")
        with b6:
            if item.get("url"):
                st.link_button("↗ Open", item["url"], width="stretch")

        # Optional legal open-access PDF download + citation copy box
        sub1, sub2 = st.columns([1.4, 3.6])
        with sub1:
            if item.get("pdf_url"):
                if st.button("⬇ Download Full-Text PDF", key=f"disc_dl_{idx}", width="stretch"):
                    with st.spinner("Downloading legally available open-access PDF..."):
                        raw_pdf = download_pdf_from_url(item["pdf_url"])
                        if not raw_pdf:
                            st.error("Remote publisher blocked automated download. Use the Open button above.")
                        else:
                            fname = sanitize_filename(item["title"][:60]) + ".pdf"
                            up_res = upload_and_process_pdf(fname, raw_pdf)
                            if up_res.success and up_res.paper_id:
                                VectorService().index_paper_chunks(up_res.paper_id)
                                AnalysisService().analyze_paper(up_res.paper_id, use_llm=get_settings().is_llm_configured)
                                KnowledgeGraphService().rebuild_graph()
                                st.success(up_res.message)
                            elif up_res.is_duplicate:
                                st.warning(up_res.message)
                            else:
                                st.error(up_res.message)
        with sub2:
            with st.expander("Cite (APA / BibTeX)", expanded=False):
                st.markdown(f"**APA:** {format_apa_citation(item)}")
                st.code(format_bibtex_citation(item), language="bibtex")

    # Pagination controls
    pc1, pc2, pc3 = st.columns([1, 2, 1])
    with pc1:
        if st.button("← Previous Page", disabled=current_page <= 1, key="disc_prev_pg", width="stretch"):
            st.session_state["disc_page"] = current_page - 1
            st.rerun()
    with pc2:
        st.markdown(
            f"<div style='text-align:center; padding-top:10px; font-size:15px; font-weight:600; color:#4D5E78;'>Page {current_page} of {total_pages}</div>",
            unsafe_allow_html=True,
        )
    with pc3:
        if st.button("Next Page →", disabled=current_page >= total_pages, key="disc_next_pg", width="stretch"):
            st.session_state["disc_page"] = current_page + 1
            st.rerun()
