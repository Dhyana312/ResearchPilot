"""ResearchPilot Home Workspace — Spacious large-screen academic research environment."""

from __future__ import annotations

import html
from datetime import datetime

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from components.ui_helpers import (
    apply_plotly_theme,
    navigate_to,
    render_stat_strip,
    status_badge,
)
from database.repositories import (
    get_dashboard_stats,
    get_publication_trends,
    list_comparisons,
    list_literature_reviews,
    list_notebooks,
    list_papers,
    list_recent_activities,
)
from utils.helpers import truncate_text

RESEARCH_SUGGESTIONS = [
    "Generative AI in Healthcare",
    "Explainable Machine Learning",
    "Large Language Models",
    "Cybersecurity using Deep Learning",
    "Computer Vision",
    "Natural Language Processing",
]

QUICK_TOOLS = [
    ("Discover Research", "01", "Search OpenAlex, Crossref, arXiv, Semantic Scholar, and PubMed in parallel with DOI deduplication.", "Discover Research"),
    ("My Notebooks", "02", "Organize primary sources, run grounded RAG Q&A, and inspect verified page-level citations.", "My Notebooks"),
    ("Research Assistant", "03", "Ask cross-document research questions backed strictly by indexed paper evidence.", "Research Assistant"),
    ("Paper Analysis", "04", "Extract 15 structured research fields across objectives, datasets, methods, and limitations.", "Paper Analysis"),
    ("Paper Comparison", "05", "Benchmark methodologies, datasets, evaluation metrics, and study trade-offs side-by-side.", "Paper Comparison"),
    ("Literature Review", "06", "Draft structured academic reviews grounded in your verified workspace library.", "Literature Review"),
]


def _run_home_search(query: str, scope: str) -> None:
    q = (query or "").strip()
    if not q:
        st.warning("Enter a research topic, question, or paper title to search.")
        return
    if scope in ("My uploaded papers", "Uploaded PDFs"):
        navigate_to("Semantic Search", search_query=q, trigger_search=True)
    else:
        st.session_state["discover_scope_note"] = scope
        navigate_to("Discover Research", search_query=q, trigger_search=True)


def _activity_color(activity_type: str) -> str:
    t = (activity_type or "").lower()
    if "upload" in t or "ingest" in t or "save" in t:
        return "#315BDB"
    if "analy" in t or "summar" in t:
        return "#8270E8"
    if "compar" in t or "review" in t or "notebook" in t:
        return "#0E7490"
    return "#697386"


def render_home() -> None:
    stats = get_dashboard_stats()
    papers = list_papers()
    notebooks = list_notebooks()
    activities = list_recent_activities(limit=8)
    trends = get_publication_trends()
    comparisons = list_comparisons()
    reviews = list_literature_reviews()

    auth_user = st.session_state.get("auth_user") or {}
    first_name = (auth_user.get("full_name") or "").split()[0] if auth_user.get("full_name") else ""
    date_label = datetime.now().strftime("%A, %d %b %Y")
    greeting_tag = (
        f"Welcome back, {html.escape(first_name)} · {date_label}"
        if first_name
        else f"Academic Research Workspace · {date_label}"
    )

    # 1. LARGE PERSONALISED WELCOME HEADER + COMFORTABLE WORKSPACE ACTIONS
    hdr_left, hdr_actions = st.columns([2.7, 1.35], vertical_alignment="center")
    with hdr_left:
        st.markdown(
            f'<div class="rp-hero-open">'
            f'<div class="rp-hero-kicker">{greeting_tag}</div>'
            f"<h1>Search, analyze, and synthesize literature.</h1>"
            f"<p>Discover peer-reviewed papers, organize primary sources in notebooks, and verify claims with page-level citations.</p>"
            f"</div>",
            unsafe_allow_html=True,
        )
    with hdr_actions:
        with st.container(horizontal=True, horizontal_alignment="right", gap="small"):
            if st.button("Upload Paper", icon=":material/upload_file:", key="home_hdr_upload"):
                navigate_to("My Sources")
            if st.button("New Notebook", icon=":material/add:", key="home_hdr_nb"):
                navigate_to("My Notebooks")

    # 2. WIDE RESEARCH COMMAND SEARCH
    with st.container(key="home_search_area"):
        sc_in, sc_btn = st.columns([5.2, 1.05], vertical_alignment="center")
        with sc_in:
            hero_query = st.text_input(
                "Search research",
                placeholder="Search scientific topics, research questions, authors, methodologies, or DOIs...",
                label_visibility="collapsed",
                key="home_hero_search_input",
            )
        with sc_btn:
            search_clicked = st.button(
                "Search",
                icon=":material/search:",
                type="primary",
                width="stretch",
                key="home_hero_search_btn",
            )

        scope = (
            st.segmented_control(
                "Search scope",
                options=[
                    "All connected sources",
                    "Academic papers",
                    "Uploaded PDFs",
                ],
                default="All connected sources",
                label_visibility="collapsed",
                key="home_search_scope",
            )
            or "All connected sources"
        )

        if search_clicked:
            _run_home_search(hero_query, scope)

    # 3. SPACIOUS RESEARCH TOPIC SUGGESTIONS
    st.markdown('<div class="rp-mini-label">Suggested Research Topics</div>', unsafe_allow_html=True)
    with st.container(horizontal=True, gap="medium", key="home_suggestions_row"):
        for idx, topic in enumerate(RESEARCH_SUGGESTIONS):
            if st.button(topic, icon=":material/north_east:", key=f"home_sug_{idx}"):
                _run_home_search(topic, "All connected sources")

    st.space("small")

    # 4. SPACIOUS 4-COLUMN WORKSPACE ANALYTICS BAR (No 5/6 cramped boxes)
    render_stat_strip(
        [
            ("Saved Sources", stats["total_papers"], f"{stats['indexed_papers']} vector indexed"),
            ("Analysed Papers", stats["analyzed_papers"], "15-field schema"),
            ("Research Notebooks", stats["total_notebooks"], "Studio workspaces"),
            ("Syntheses & Reviews", stats["total_comparisons"] + stats["total_reviews"], f"{stats['total_comparisons']} matrices · {stats['total_reviews']} reviews"),
        ]
    )

    tab_workspace, tab_syntheses, tab_analytics = st.tabs(
        [
            "Workspace Overview",
            f"Analyses & Syntheses ({stats['analyzed_papers'] + stats['total_comparisons'] + stats['total_reviews']})",
            "Full-Width Analytics",
        ]
    )

    # ==================================================================
    # TAB 1: LARGE DOCUMENT LISTINGS, ACTIVITY & RECENT NOTEBOOKS
    # ==================================================================
    with tab_workspace:
        col_docs, col_side = st.columns([1.65, 1.05], gap="large")

        with col_docs:
            st.markdown('<div class="rp-section-label">Recent Papers &amp; Saved Sources</div>', unsafe_allow_html=True)
            if papers:
                ordered = sorted(papers, key=lambda p: (p.is_analyzed, p.uploaded_at), reverse=True)
                lead = ordered[0]
                yr = str(lead.publication_year) if lead.publication_year else "n.d."
                cit_txt = f" · {lead.citation_count:,} citations" if lead.citation_count is not None else ""
                badges = status_badge(lead.processing_status)
                if lead.is_analyzed:
                    badges += status_badge("analyzed")
                if lead.is_open_access:
                    badges += status_badge("open_access")

                why_block = ""
                if lead.analysis and lead.analysis.main_findings and lead.analysis.main_findings != "Not stated":
                    why_block = (
                        f'<div class="rp-spotlight-why"><b>Key finding:</b> '
                        f'{html.escape(truncate_text(lead.analysis.main_findings, 280))}</div>'
                    )
                elif lead.abstract:
                    why_block = (
                        f'<div class="rp-spotlight-why"><b>Abstract:</b> '
                        f'{html.escape(truncate_text(lead.abstract, 260))}</div>'
                    )

                st.markdown(
                    f'<div class="rp-spotlight">'
                    f'<div style="margin-bottom:8px;">{badges}</div>'
                    f'<div class="rp-spotlight-title">{html.escape(lead.title)}</div>'
                    f'<div class="rp-spotlight-meta">{html.escape(lead.authors_text[:120] or "Authors not listed")} · {yr}{cit_txt} · {html.escape(lead.domain)}</div>'
                    f"{why_block}"
                    f"</div>",
                    unsafe_allow_html=True,
                )

                with st.container(horizontal=True, gap="medium"):
                    if st.button("Open Paper Analysis →", type="tertiary", icon=":material/biotech:", key=f"home_an_{lead.id}"):
                        navigate_to("Paper Analysis", paper_id=lead.id)
                    if st.button("Open Summarizer →", type="tertiary", icon=":material/summarize:", key=f"home_sum_{lead.id}"):
                        navigate_to("AI Summarizer", paper_id=lead.id)
                    if st.button("View in Knowledge Graph →", type="tertiary", icon=":material/hub:", key=f"home_kg_{lead.id}"):
                        navigate_to("Knowledge Graph")

                for p in ordered[1:4]:
                    p_yr = str(p.publication_year) if p.publication_year else "n.d."
                    p_badges = status_badge("analyzed" if p.is_analyzed else p.processing_status)
                    st.markdown(
                        f'<div class="rp-feed-item">'
                        f'<div style="margin-bottom:5px;">{p_badges}</div>'
                        f'<div class="rp-feed-title">{html.escape(p.title[:115])}</div>'
                        f'<div class="rp-feed-meta">{html.escape(p.authors_text[:95] or "Authors not listed")} · {p_yr} · {html.escape(p.domain)}</div>'
                        f"</div>",
                        unsafe_allow_html=True,
                    )
                    with st.container(horizontal=True, gap="medium"):
                        if st.button("Analyse Paper →", type="tertiary", key=f"home_an_row_{p.id}"):
                            navigate_to("Paper Analysis", paper_id=p.id)
                        if st.button("Summarise →", type="tertiary", key=f"home_sum_row_{p.id}"):
                            navigate_to("AI Summarizer", paper_id=p.id)
            else:
                st.markdown(
                    '<div class="rp-open-empty">'
                    '<div class="rp-row-title">No saved or uploaded papers yet</div>'
                    '<div class="rp-row-meta">Search OpenAlex, Crossref, arXiv, Semantic Scholar, and PubMed — or upload local PDF manuscripts for vector indexing and structured analysis.</div>'
                    "</div>",
                    unsafe_allow_html=True,
                )
                with st.container(horizontal=True, gap="medium"):
                    if st.button("Discover Academic Papers →", type="tertiary", key="home_empty_disc"):
                        navigate_to("Discover Research")
                    if st.button("Upload Local PDF →", type="tertiary", key="home_empty_up"):
                        navigate_to("My Sources")

        with col_side:
            st.markdown('<div class="rp-section-label">Recently Accessed Notebooks</div>', unsafe_allow_html=True)
            if notebooks:
                for nb in notebooks[:3]:
                    st.markdown(
                        f'<div class="rp-open-row" style="border-left: 3px solid {html.escape(nb["color"])}; padding-left: 14px;">'
                        f'<div class="rp-row-title">{html.escape(nb["name"])}</div>'
                        f'<div class="rp-row-meta">{nb["paper_count"]} source(s) · {html.escape((nb["description"] or "Research notebook")[:80])}</div>'
                        f"</div>",
                        unsafe_allow_html=True,
                    )
                    if st.button("Open Notebook Studio →", type="tertiary", key=f"home_nb_open_{nb['id']}"):
                        navigate_to("My Notebooks", notebook_id=nb["id"])
            else:
                st.markdown(
                    '<div class="rp-open-empty">'
                    '<div class="rp-row-meta">Organize related papers into a spacious research notebook for citation-grounded Q&amp;A and synthesis.</div>'
                    "</div>",
                    unsafe_allow_html=True,
                )
                if st.button("Create Your First Notebook →", type="tertiary", key="home_empty_nb"):
                    navigate_to("My Notebooks")

            st.markdown('<div class="rp-section-label">Recent Research Activity</div>', unsafe_allow_html=True)
            if activities:
                rows_html = []
                for act in activities[:5]:
                    ts = act.created_at.strftime("%b %d · %H:%M") if act.created_at else ""
                    dot = _activity_color(act.activity_type)
                    rows_html.append(
                        f'<div class="rp-activity-item">'
                        f'<div class="rp-activity-dot" style="background:{dot};"></div>'
                        f'<div style="min-width:0; flex:1;">'
                        f'<div class="rp-activity-title">{html.escape(act.title[:82])}</div>'
                        f'<div class="rp-activity-meta">{html.escape(ts)} · {html.escape((act.description or act.activity_type)[:90])}</div>'
                        f"</div></div>"
                    )
                st.markdown(f'<div class="rp-activity-feed">{"".join(rows_html)}</div>', unsafe_allow_html=True)
            else:
                st.markdown(
                    '<div class="rp-activity-feed">'
                    '<div class="rp-activity-item">'
                    '<div class="rp-activity-dot" style="background:#315BDB;"></div>'
                    "<div>"
                    '<div class="rp-activity-title">Workspace ready for your research</div>'
                    '<div class="rp-activity-meta">Uploaded PDFs, saved discoveries, 15-field analyses, and notebook sessions appear chronologically here.</div>'
                    "</div></div></div>",
                    unsafe_allow_html=True,
                )

        # Full-Width Workspace Analytics right on Home when populated
        if papers and trends:
            st.markdown('<div class="rp-section-label">Workspace Analytics</div>', unsafe_allow_html=True)
            an_c1, an_c2 = st.columns(2, gap="large")
            with an_c1:
                fig_t = px.area(
                    x=[t[0] for t in trends],
                    y=[t[1] for t in trends],
                    title="Publication Timeline Across Saved Corpus",
                    markers=True,
                    color_discrete_sequence=["#315BDB"],
                )
                fig_t.update_traces(fill="tozeroy", fillcolor="rgba(49, 91, 219, 0.10)")
                fig_t = apply_plotly_theme(fig_t, height=300)
                fig_t.update_layout(xaxis_title="Year", yaxis_title="Papers", yaxis=dict(dtick=1))
                st.plotly_chart(
                    fig_t,
                    width="stretch",
                    key="home_pub_trend_inline",
                    alt="Publication count trend by year across saved research papers",
                )
            with an_c2:
                dom_data = stats["domain_distribution"]
                if dom_data:
                    fig_dom = go.Figure(
                        data=[
                            go.Pie(
                                labels=[d[0] for d in dom_data],
                                values=[d[1] for d in dom_data],
                                hole=0.52,
                                marker=dict(colors=["#315BDB", "#8270E8", "#55C6E8", "#047857", "#B45309", "#697386"]),
                                textinfo="percent",
                            )
                        ]
                    )
                    fig_dom = apply_plotly_theme(fig_dom, height=300)
                    fig_dom.update_layout(title="Research Domain Coverage", legend=dict(font=dict(size=13), orientation="h", y=-0.18))
                    st.plotly_chart(
                        fig_dom,
                        width="stretch",
                        key="home_domain_inline",
                        alt="Distribution of saved papers across academic research domains",
                    )

        # Spacious 2-Column Research Modules (Zero cramped 3/5/6-column squeezing)
        st.markdown('<div class="rp-section-label">Research Modules</div>', unsafe_allow_html=True)
        for row_idx, row_start in enumerate((0, 2, 4)):
            if row_idx > 0:
                st.space("small")
            t_cols = st.columns(2, gap="large")
            for offset in range(2):
                idx = row_start + offset
                t_title, t_num, t_desc, target_page = QUICK_TOOLS[idx]
                with t_cols[offset]:
                    st.markdown(
                        f'<div class="rp-tool-item">'
                        f'<div class="rp-tool-head">'
                        f'<span class="rp-tool-index">{t_num}</span>'
                        f'<span class="rp-tool-title">{html.escape(t_title)}</span>'
                        f"</div>"
                        f'<div class="rp-tool-desc">{html.escape(t_desc)}</div>'
                        f"</div>",
                        unsafe_allow_html=True,
                    )
                    if st.button(f"Open {target_page} →", type="tertiary", key=f"home_tool_btn_{idx}"):
                        navigate_to(target_page)

    # ==================================================================
    # TAB 2: Previous Analyses, Comparisons & Literature Reviews
    # ==================================================================
    with tab_syntheses:
        analyzed_papers = [p for p in papers if p.is_analyzed]
        c_ana, c_cmp, c_rev = st.columns(3, gap="large")

        with c_ana:
            st.markdown('<div class="rp-section-label">Previous Analyses</div>', unsafe_allow_html=True)
            if analyzed_papers:
                for p in analyzed_papers[:5]:
                    st.markdown(
                        f'<div class="rp-open-row">'
                        f'<div class="rp-row-title">{html.escape(p.title[:82])}</div>'
                        f'<div class="rp-row-meta">{p.publication_year or "n.d."} · {html.escape(p.domain)}</div>'
                        f"</div>",
                        unsafe_allow_html=True,
                    )
                    if st.button("View Analysis →", type="tertiary", key=f"tab_work_an_{p.id}"):
                        navigate_to("Paper Analysis", paper_id=p.id)
            else:
                st.caption("No 15-field paper analyses saved yet.")

        with c_cmp:
            st.markdown('<div class="rp-section-label">Saved Comparisons</div>', unsafe_allow_html=True)
            if comparisons:
                for cmp in comparisons[:5]:
                    st.markdown(
                        f'<div class="rp-open-row">'
                        f'<div class="rp-row-title">{html.escape(cmp.title[:82])}</div>'
                        f'<div class="rp-row-meta">{len(cmp.paper_ids)} papers · {cmp.created_at.strftime("%b %d")}</div>'
                        f"</div>",
                        unsafe_allow_html=True,
                    )
                    if st.button("Open Matrix →", type="tertiary", key=f"tab_work_cmp_{cmp.id}"):
                        st.session_state["active_comparison_id"] = cmp.id
                        navigate_to("Paper Comparison")
            else:
                st.caption("No multi-paper comparison matrices yet.")

        with c_rev:
            st.markdown('<div class="rp-section-label">Literature Reviews</div>', unsafe_allow_html=True)
            if reviews:
                for rev in reviews[:5]:
                    st.markdown(
                        f'<div class="rp-open-row">'
                        f'<div class="rp-row-title">{html.escape(rev.title[:82])}</div>'
                        f'<div class="rp-row-meta">{len(rev.paper_ids)} sources · {rev.created_at.strftime("%b %d")}</div>'
                        f"</div>",
                        unsafe_allow_html=True,
                    )
                    if st.button("Read Review →", type="tertiary", key=f"tab_work_rev_{rev.id}"):
                        st.session_state["active_review_id"] = rev.id
                        navigate_to("Literature Review")
            else:
                st.caption("No literature reviews generated yet.")

    # ==================================================================
    # TAB 3: Full-Width Corpus Analytics
    # ==================================================================
    with tab_analytics:
        if not papers:
            st.caption("Corpus analytics populate once you save papers from Discover Research or upload PDFs in My Sources.")
        else:
            v1, v2 = st.columns(2, gap="large")
            v3, v4 = st.columns(2, gap="large")

            with v1:
                if trends:
                    fig_t = px.area(
                        x=[t[0] for t in trends],
                        y=[t[1] for t in trends],
                        title="Publication Trend by Year",
                        markers=True,
                        color_discrete_sequence=["#315BDB"],
                    )
                    fig_t.update_traces(fill="tozeroy", fillcolor="rgba(49, 91, 219, 0.10)")
                    fig_t = apply_plotly_theme(fig_t, height=320)
                    fig_t.update_layout(xaxis_title="Year", yaxis_title="Papers", yaxis=dict(dtick=1))
                    st.plotly_chart(
                        fig_t,
                        width="stretch",
                        key="home_pub_trend_chart",
                        alt="Publication count trend by year across saved research papers",
                    )
                else:
                    st.caption("Publication trends appear once papers include publication years.")

            with v2:
                dom_data = stats["domain_distribution"]
                if dom_data:
                    fig_dom = go.Figure(
                        data=[
                            go.Pie(
                                labels=[d[0] for d in dom_data],
                                values=[d[1] for d in dom_data],
                                hole=0.52,
                                marker=dict(colors=["#315BDB", "#8270E8", "#55C6E8", "#047857", "#B45309", "#697386"]),
                                textinfo="percent",
                            )
                        ]
                    )
                    fig_dom = apply_plotly_theme(fig_dom, height=320)
                    fig_dom.update_layout(title="Research Topic Distribution", legend=dict(font=dict(size=13), orientation="h", y=-0.18))
                    st.plotly_chart(
                        fig_dom,
                        width="stretch",
                        key="home_domain_chart",
                        alt="Distribution of saved papers across academic research domains",
                    )

            with v3:
                alg_data = stats["top_algorithms"][:8]
                if alg_data:
                    fig_a = px.bar(
                        x=[a[1] for a in reversed(alg_data)],
                        y=[a[0] for a in reversed(alg_data)],
                        orientation="h",
                        title="Frequently Used Algorithms",
                        color_discrete_sequence=["#315BDB"],
                    )
                    fig_a = apply_plotly_theme(fig_a, height=320)
                    fig_a.update_layout(xaxis_title="Papers", yaxis_title="", xaxis=dict(dtick=1))
                    st.plotly_chart(
                        fig_a,
                        width="stretch",
                        key="home_algo_chart",
                        alt="Top extracted algorithms ranked by frequency across analyzed papers",
                    )
                else:
                    st.caption("Run Paper Analysis to visualize extracted algorithms.")

            with v4:
                ds_data = stats["top_datasets"][:8]
                if ds_data:
                    fig_d = px.bar(
                        x=[d[1] for d in reversed(ds_data)],
                        y=[d[0] for d in reversed(ds_data)],
                        orientation="h",
                        title="Dataset Distribution",
                        color_discrete_sequence=["#8270E8"],
                    )
                    fig_d = apply_plotly_theme(fig_d, height=320)
                    fig_d.update_layout(xaxis_title="Papers", yaxis_title="", xaxis=dict(dtick=1))
                    st.plotly_chart(
                        fig_d,
                        width="stretch",
                        key="home_ds_chart",
                        alt="Top extracted datasets ranked by frequency across analyzed papers",
                    )
                else:
                    st.caption("Run Paper Analysis to visualize extracted datasets.")
