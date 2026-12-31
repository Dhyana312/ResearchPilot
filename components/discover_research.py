"""Global Multi-Source Research Discovery UI — Live source selection, auto-refresh & editorial feed."""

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
    render_stat_strip,
)
from config.settings import get_settings
from database.repositories import list_notebooks, save_discovered_paper
from services.analysis_service import AnalysisService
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


def _import_or_save_paper(
    item: dict,
    notebook_id: int | None = None,
    auto_analyze: bool = False,
) -> tuple[bool, int | None, str]:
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
        "Search millions of peer-reviewed papers in parallel across OpenAlex, Crossref, Semantic Scholar, arXiv, and PubMed — merged and deduplicated by DOI.",
        eyebrow="GLOBAL DISCOVERY ENGINE",
    )

    prefill = st.session_state.pop("prefill_search_query", "")
    auto_trigger = st.session_state.pop("trigger_auto_search", False)
    if prefill:
        st.session_state["disc_query_text"] = prefill
        st.session_state["disc_query_input"] = prefill
    elif "disc_query_input" not in st.session_state:
        st.session_state["disc_query_input"] = st.session_state.get("disc_query_text", "")

    # Borderless Command Search Bar
    with st.container(key="disc_search_area"):
        sc1, sc2 = st.columns([4.6, 1.15], vertical_alignment="center")
        with sc1:
            query = st.text_input(
                "Academic search query",
                placeholder="Search topics, paper titles, authors, DOIs, or scientific questions...",
                label_visibility="collapsed",
                key="disc_query_input",
            )
        with sc2:
            search_btn = st.button(
                "Search APIs",
                icon=":material/search:",
                type="primary",
                width="stretch",
                key="disc_run_search_btn",
            )

        ac1, ac2, ac3 = st.columns([3.0, 0.9, 1.1], vertical_alignment="bottom")
        with ac1:
            chosen_sources = st.pills(
                "Connected databases",
                options=ALL_DISCOVERY_SOURCES,
                default=ALL_DISCOVERY_SOURCES,
                selection_mode="multi",
                key="disc_sources_pills",
            )
        with ac2:
            per_source = st.selectbox(
                "Per source",
                [8, 12, 18],
                index=1,
                key="disc_per_source_sel",
            )
        with ac3:
            auto_refresh = st.toggle(
                "Auto-refresh",
                value=True,
                help="Automatically refresh results when connected databases or per-source limits change.",
                key="disc_auto_refresh",
            )

    selected_sources = list(chosen_sources) if chosen_sources is not None else []
    clean_query = query.strip()

    if not selected_sources:
        st.warning("Select at least one connected database above to discover papers.")
        return

    current_sig = (clean_query.lower(), tuple(sorted(selected_sources)), int(per_source))
    last_sig = st.session_state.get("disc_last_search_sig")
    had_previous_search = bool(st.session_state.get("disc_raw_payload"))
    selection_changed = had_previous_search and bool(clean_query) and current_sig != last_sig

    should_run = bool(clean_query) and (
        search_btn or auto_trigger or (auto_refresh and selection_changed)
    )

    if should_run:
        st.session_state["disc_query_text"] = clean_query
        st.session_state["disc_page"] = 1
        st.session_state["disc_last_search_sig"] = current_sig
        src_label = ", ".join(selected_sources)
        with st.spinner(f"Searching {src_label} in parallel..."):
            st.session_state["disc_raw_payload"] = search_all_sources(
                query=clean_query,
                sources=selected_sources,
                per_source_limit=per_source,
            )

    payload = st.session_state.get("disc_raw_payload")
    if not payload:
        render_empty_state(
            "API",
            "Query Five Connected Academic Databases",
            "Enter any research topic, question, author, or DOI above. Results are fetched live, deduplicated across indexes, and ready for instant ingestion.",
        )
        st.markdown('<div class="rp-mini-label">Popular Research Queries</div>', unsafe_allow_html=True)
        with st.container(horizontal=True, gap="medium", key="home_suggestions_row"):
            samples = [
                "Retrieval Augmented Generation",
                "Explainable AI Healthcare",
                "Transformer Vision Classification",
                "Graph Neural Networks Fraud",
                "Federated Learning Privacy",
                "LLM Hallucination Mitigation",
            ]
            for i, sp in enumerate(samples):
                if st.button(sp, icon=":material/north_east:", key=f"disc_sample_{i}"):
                    st.session_state["prefill_search_query"] = sp
                    st.session_state["trigger_auto_search"] = True
                    st.rerun()
        return

    raw_results = payload.get("results") or []
    src_counts = payload.get("source_counts") or {}
    errors = payload.get("errors") or {}

    if not auto_refresh and selection_changed:
        st.info(
            f"Selection updated (**{', '.join(selected_sources)}** · {per_source}/source). "
            "Enable **Auto-refresh** or click **Search APIs** to fetch the updated sources."
        )

    # Show explicitly what is selected and the result count returned per selected source
    active_badges = []
    for sname in selected_sources:
        cls = SOURCE_BADGE_CLASS.get(sname, "rp-badge-neutral")
        if sname in src_counts:
            cnt = src_counts[sname]
            note = " (unavailable)" if sname in errors and cnt == 0 else ""
            active_badges.append(f'<span class="rp-badge {cls}">{html.escape(sname)}: {cnt}{note}</span>')
        else:
            active_badges.append(f'<span class="rp-badge {cls}">{html.escape(sname)}: pending</span>')

    st.markdown(
        f'<div style="padding:10px 2px 6px 2px;">'
        f'<div class="rp-mini-label" style="margin:0 0 6px 0;">Selected Databases &amp; Live Counts ({len(selected_sources)} selected)</div>'
        f'<div>{"".join(active_badges)}</div>'
        f"</div>",
        unsafe_allow_html=True,
    )

    render_stat_strip(
        [
            ("Unique Papers", len(raw_results), truncate_text(payload["query"], 34)),
            ("Merged Duplicates", payload.get("duplicates_removed", 0), "Cross-API DOI dedup"),
            ("Selected Sources", len(selected_sources), f"{len([c for c in src_counts.values() if c > 0])} with results"),
            ("Top Source", max(src_counts, key=src_counts.get) if src_counts else "—", f"{max(src_counts.values()) if src_counts else 0} records"),
        ]
    )

    if errors:
        with st.expander("Some sources returned temporary warnings", expanded=False):
            for sname, msg in errors.items():
                st.caption(f"• **{sname}**: {msg}")

    # Filter & Sort Toolbar — Spacious 4-column top row + flex strip below (no truncated labels!)
    all_domains = ["All"] + sorted({r.get("domain") or "General Research" for r in raw_results})
    fc1, fc2, fc3, fc4 = st.columns([1.4, 1.3, 1.3, 1.1], vertical_alignment="bottom")
    with fc1:
        year_range = st.slider("Year range", 1995, 2026, (2015, 2026), key="disc_year_slider")
    with fc2:
        sel_domain = st.selectbox("Research domain", all_domains, key="disc_domain_sel")
    with fc3:
        venue_q = st.text_input("Venue / journal", placeholder="e.g., Nature, IEEE...", key="disc_venue_input")
    with fc4:
        sort_by = st.selectbox("Sort by", ["Relevance", "Citations", "Newest"], key="disc_sort_sel")

    with st.container(horizontal=True, gap="large", vertical_alignment="center"):
        oa_only = st.checkbox("Open Access only", value=False, key="disc_oa_chk")
        show_charts = st.toggle("Show Discovery Analytics", value=False, key="disc_show_charts_toggle")
        if payload.get("google_scholar_url"):
            st.link_button(
                "Search on Google Scholar",
                payload["google_scholar_url"],
                icon=":material/open_in_new:",
            )

    filtered = filter_and_sort_results(
        raw_results,
        year_from=year_range[0],
        year_to=year_range[1],
        domain=sel_domain,
        venue_filter=venue_q,
        open_access_only=oa_only,
        sort_by=sort_by,
    )

    # When Auto-refresh is off but user unchecked a source pill, still narrow visible cached hits cleanly
    if not auto_refresh and selected_sources:
        selected_set = set(selected_sources)
        filtered = [item for item in filtered if selected_set.intersection(item.get("sources") or [])]

    if show_charts and filtered:
        ch1, ch2 = st.columns(2, gap="large")
        with ch1:
            yr_counts = Counter(r["year"] for r in filtered if r.get("year"))
            if yr_counts:
                yrs = sorted(yr_counts)
                fig_y = px.bar(x=yrs, y=[yr_counts[y] for y in yrs], title="Results by Publication Year", color_discrete_sequence=["#315BDB"])
                fig_y = apply_plotly_theme(fig_y, height=280)
                st.plotly_chart(fig_y, width="stretch", key="disc_year_chart", alt="Publication year breakdown of discovered papers")
        with ch2:
            src_c = Counter(s for r in filtered for s in (r.get("sources") or []))
            if src_c:
                fig_s = px.bar(x=list(src_c.keys()), y=list(src_c.values()), title="Results by Source Database", color_discrete_sequence=["#8270E8"])
                fig_s = apply_plotly_theme(fig_s, height=280)
                st.plotly_chart(fig_s, width="stretch", key="disc_src_chart", alt="Source repository coverage of discovered papers")

    if not filtered:
        st.info("No papers match your active filters. Try widening the year range, unchecking Open Access only, or selecting additional repositories.")
        return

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
        with st.container(horizontal=True, gap="medium", vertical_alignment="center"):
            st.info(f"**{len(compare_basket)}** paper(s) queued for side-by-side comparison.")
            if st.button(
                "Open Comparison",
                icon=":material/compare_arrows:",
                type="primary",
                key="disc_open_compare_btn",
                disabled=len(compare_basket) < 2,
            ):
                st.session_state["cmp_prefill_ids"] = list(compare_basket)
                st.session_state["disc_compare_basket"] = []
                navigate_to("Paper Comparison")

    filter_parts = [f"Years {year_range[0]}–{year_range[1]}"]
    if sel_domain != "All":
        filter_parts.append(f"Domain: {sel_domain}")
    if venue_q.strip():
        filter_parts.append(f"Venue: {venue_q.strip()}")
    if oa_only:
        filter_parts.append("Open Access only")
    filter_parts.append(f"Sorted by {sort_by}")

    st.caption(
        f"Showing **{start + 1}–{min(start + page_size, len(filtered))}** of **{len(filtered)}** filtered paper(s) "
        f"(Page **{current_page}/{total_pages}** · {' · '.join(filter_parts)})"
    )

    # Clean Editorial Paper Feed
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
        rel_badge = f'<span class="rp-badge rp-badge-neutral">Match {rel_pct}%</span>'

        authors_disp = html.escape(item.get("authors_text") or "Authors not listed")
        year_disp = str(item.get("year") or "n.d.")
        venue_disp = html.escape(item.get("venue") or "Venue unavailable")
        doi_disp = f" · DOI <code>{html.escape(item['doi'])}</code>" if item.get("doi") else ""
        dom_disp = html.escape(item.get("domain") or "General Research")
        abs_disp = html.escape(truncate_text(item.get("abstract") or "Abstract not provided by the source API.", 440))

        st.markdown(
            f'<div class="rp-feed-item">'
            f'<div style="margin-bottom:6px;">{src_badges}{oa_badge}{cit_badge}{rel_badge}</div>'
            f'<div class="rp-feed-title">{html.escape(item["title"])}</div>'
            f'<div class="rp-feed-meta"><b>{authors_disp}</b> · {year_disp} · {venue_disp} · {dom_disp}{doi_disp}</div>'
            f'<div class="rp-feed-body">{abs_disp}</div>'
            f"</div>",
            unsafe_allow_html=True,
        )

        # Clean single-row action strip (no repetitive per-paper Cite dropdowns)
        act_left, act_nb = st.columns([4.0, 1.15], vertical_alignment="center")
        with act_left:
            with st.container(horizontal=True, gap="small", vertical_alignment="center"):
                if st.button("Save", type="tertiary", icon=":material/bookmark_add:", key=f"disc_save_{idx}"):
                    ok, pid, msg = _import_or_save_paper(item)
                    st.success(msg) if ok else st.error(msg)
                if st.button("Analyse", type="tertiary", icon=":material/biotech:", key=f"disc_an_{idx}"):
                    with st.spinner("Saving & analysing paper..."):
                        ok, pid, msg = _import_or_save_paper(item, auto_analyze=True)
                    if ok and pid:
                        navigate_to("Paper Analysis", paper_id=pid)
                    else:
                        st.error(msg)
                if st.button("Summarise", type="tertiary", icon=":material/summarize:", key=f"disc_sum_{idx}"):
                    with st.spinner("Saving paper for summary..."):
                        ok, pid, msg = _import_or_save_paper(item)
                    if ok and pid:
                        navigate_to("AI Summarizer", paper_id=pid)
                    else:
                        st.error(msg)
                if st.button("Compare", type="tertiary", icon=":material/compare_arrows:", key=f"disc_cmp_{idx}"):
                    ok, pid, msg = _import_or_save_paper(item)
                    if ok and pid:
                        basket = list(st.session_state.get("disc_compare_basket", []))
                        if pid not in basket:
                            basket.append(pid)
                            st.session_state["disc_compare_basket"] = basket
                        st.toast(f"Queued for comparison ({len(basket)} selected).")
                if item.get("pdf_url"):
                    if st.button("Download PDF", type="tertiary", icon=":material/download:", key=f"disc_dl_{idx}"):
                        with st.spinner("Downloading legally available open-access PDF..."):
                            raw_pdf = download_pdf_from_url(item["pdf_url"])
                            if not raw_pdf:
                                st.error("Remote publisher blocked automated download. Use Open.")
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
                if item.get("url"):
                    st.link_button("Open ↗", item["url"])
        with act_nb:
            if notebooks:
                pick_nb = st.selectbox(
                    "Add to notebook",
                    options=list(nb_map.keys()),
                    format_func=lambda nid: f"+ {nb_map[nid][:22]}",
                    index=None,
                    placeholder="Add to notebook...",
                    label_visibility="collapsed",
                    key=f"disc_nb_pick_{idx}",
                )
                if pick_nb is not None:
                    ok, pid, msg = _import_or_save_paper(item, notebook_id=pick_nb)
                    st.toast(msg) if ok else st.error(msg)
            else:
                if st.button("Create Notebook", type="tertiary", icon=":material/book_2:", key=f"disc_no_nb_{idx}"):
                    navigate_to("My Notebooks")

    pc1, pc2, pc3 = st.columns([1, 2, 1], vertical_alignment="center")
    with pc1:
        if st.button("Previous Page", icon=":material/arrow_back:", disabled=current_page <= 1, key="disc_prev_pg", width="stretch"):
            st.session_state["disc_page"] = current_page - 1
            st.rerun()
    with pc2:
        st.markdown(
            f'<div style="text-align:center; font-size:15px; font-weight:600; color:#697386;">Page {current_page} of {total_pages}</div>',
            unsafe_allow_html=True,
        )
    with pc3:
        if st.button("Next Page", icon=":material/arrow_forward:", disabled=current_page >= total_pages, key="disc_next_pg", width="stretch"):
            st.session_state["disc_page"] = current_page + 1
            st.rerun()
