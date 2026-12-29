"""Redesigned ResearchPilot Home Page inspired by NotebookLM and modern academic SaaS."""

from __future__ import annotations

import html

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from components.ui_helpers import (
    apply_plotly_theme,
    navigate_to,
    render_empty_state,
    status_badge,
)
from database.repositories import (
    get_dashboard_stats,
    get_publication_trends,
    list_notebooks,
    list_papers,
    list_recent_activities,
)

RESEARCH_SUGGESTIONS = [
    "Generative AI in Healthcare",
    "Explainable Machine Learning",
    "Large Language Models",
    "Cybersecurity using Deep Learning",
    "Computer Vision",
    "Natural Language Processing",
]

QUICK_TOOLS = [
    ("🌐 Discover Research", "Search OpenAlex, Crossref, arXiv, Semantic Scholar & PubMed.", "Discover Research"),
    ("📓 My Notebooks", "Organize sources and chat in a 3-column research studio.", "My Notebooks"),
    ("🤖 Research Assistant", "Ask cited questions grounded in your uploaded sources.", "Research Assistant"),
    ("🔬 Paper Analysis", "Extract 15 structured academic fields automatically.", "Paper Analysis"),
    ("⚖️ Paper Comparison", "Compare methods, datasets, metrics & limitations.", "Paper Comparison"),
    ("📖 Literature Review", "Draft verified reviews with APA/IEEE citations.", "Literature Review"),
]


def _run_home_search(query: str, scope: str) -> None:
    q = (query or "").strip()
    if not q:
        st.warning("Please enter a research topic, question, or paper title.")
        return
    if scope == "My uploaded papers":
        navigate_to("Semantic Search", search_query=q, trigger_search=True)
    else:
        st.session_state["discover_scope_note"] = scope
        navigate_to("Discover Research", search_query=q, trigger_search=True)


def render_home() -> None:
    stats = get_dashboard_stats()
    papers = list_papers()
    notebooks = list_notebooks()
    activities = list_recent_activities(limit=8)
    trends = get_publication_trends()

    # Hero Section
    st.markdown(
        """
        <div class="rp-hero">
            <div class="rp-hero-eyebrow">AI-Powered Academic Research Intelligence</div>
            <h1>Discover. Understand. Connect. Research.</h1>
            <p>Your intelligent workspace for academic research, scientific discovery and knowledge exploration.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Prominent Unified Research Search Bar (compact, aligned)
    with st.container(border=True, key="home_search_card"):
        sc1, sc2 = st.columns([4.2, 1.1], vertical_alignment="center")
        with sc1:
            hero_query = st.text_input(
                "Search research",
                placeholder="Search research topics, scientific questions, methodologies or academic papers...",
                label_visibility="collapsed",
                key="home_hero_search_input",
            )
        with sc2:
            search_clicked = st.button(
                "🔎  Search",
                type="primary",
                width="stretch",
                key="home_hero_search_btn",
            )

        scope = st.segmented_control(
            "Search scope",
            options=[
                "All connected research sources",
                "Academic papers",
                "My uploaded papers",
            ],
            default="All connected research sources",
            label_visibility="collapsed",
            key="home_search_scope",
        ) or "All connected research sources"

        if search_clicked:
            _run_home_search(hero_query, scope)

    # Compact Research Suggestions (tight 3-column grid)
    st.markdown('<div class="rp-mini-label">Research Suggestions</div>', unsafe_allow_html=True)
    with st.container(key="home_suggestions_grid"):
        row1 = st.columns(3, gap="small")
        for idx, topic in enumerate(RESEARCH_SUGGESTIONS[:3]):
            with row1[idx]:
                if st.button(f"✨  {topic}", key=f"home_sug_{idx}", width="stretch"):
                    _run_home_search(topic, "All connected research sources")
        row2 = st.columns(3, gap="small")
        for idx, topic in enumerate(RESEARCH_SUGGESTIONS[3:], start=3):
            with row2[idx - 3]:
                if st.button(f"✨  {topic}", key=f"home_sug_{idx}", width="stretch"):
                    _run_home_search(topic, "All connected research sources")

    # Compact Live Workspace Metrics
    st.markdown(
        f"""
        <div class="rp-kpi-grid">
            <div class="rp-kpi-card">
                <div class="rp-kpi-label">Saved Sources</div>
                <div class="rp-kpi-value">{stats['total_papers']}</div>
                <div class="rp-kpi-foot">{stats['indexed_papers']} vector-indexed</div>
            </div>
            <div class="rp-kpi-card">
                <div class="rp-kpi-label">Analysed Papers</div>
                <div class="rp-kpi-value">{stats['analyzed_papers']}</div>
                <div class="rp-kpi-foot">15-field schema</div>
            </div>
            <div class="rp-kpi-card">
                <div class="rp-kpi-label">Notebooks</div>
                <div class="rp-kpi-value">{stats['total_notebooks']}</div>
                <div class="rp-kpi-foot">3-column studio</div>
            </div>
            <div class="rp-kpi-card">
                <div class="rp-kpi-label">Comparisons</div>
                <div class="rp-kpi-value">{stats['total_comparisons']}</div>
                <div class="rp-kpi-foot">Cross-study matrices</div>
            </div>
            <div class="rp-kpi-card">
                <div class="rp-kpi-label">Literature Reviews</div>
                <div class="rp-kpi-value">{stats['total_reviews']}</div>
                <div class="rp-kpi-foot">Verified citations</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Quick Access Tools
    st.markdown('<div class="rp-section-label">Quick Access Workspace</div>', unsafe_allow_html=True)
    t_cols = st.columns(3)
    for i, (t_title, t_desc, target_page) in enumerate(QUICK_TOOLS):
        with t_cols[i % 3]:
            st.markdown(
                f"""
                <div class="rp-tool-card">
                    <div class="rp-tool-title">{html.escape(t_title)}</div>
                    <div class="rp-tool-desc">{html.escape(t_desc)}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button(f"Open {target_page}", key=f"home_tool_btn_{i}", width="stretch"):
                navigate_to(target_page)

    if not papers:
        render_empty_state(
            "📚",
            "Start Building Your Research Workspace",
            "Click any research suggestion above to search millions of real papers across OpenAlex, Crossref, Semantic Scholar, arXiv, and PubMed — or upload your own PDFs in My Sources.",
        )
        return

    # Recent Notebooks + Recently Analysed / Saved Research + Activity
    left, right = st.columns([1.45, 1.0])

    with left:
        st.markdown('<div class="rp-section-label">Recently Analysed & Saved Research</div>', unsafe_allow_html=True)
        ordered = sorted(papers, key=lambda p: (p.is_analyzed, p.uploaded_at), reverse=True)
        for p in ordered[:5]:
            badges = status_badge(p.processing_status)
            if p.source_type == "discovered_api":
                badges += status_badge("discovered")
            if p.is_open_access:
                badges += status_badge("open_access")
            if p.is_analyzed:
                badges += status_badge("analyzed")
            yr = str(p.publication_year) if p.publication_year else "n.d."
            cit_txt = f" • {p.citation_count:,} citations" if p.citation_count is not None else ""
            st.markdown(
                f"""
                <div class="rp-card" style="padding:18px 20px; margin-bottom:10px;">
                    <div class="rp-card-title">{html.escape(p.title[:115])}</div>
                    <div class="rp-card-meta">{html.escape(p.authors_text[:95] or 'Authors not listed')} • {yr}{cit_txt} • {html.escape(p.domain)}</div>
                    <div>{badges}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            a1, a2, a3 = st.columns([1, 1, 2.2])
            with a1:
                if st.button("Analyse", key=f"home_an_{p.id}", width="stretch"):
                    navigate_to("Paper Analysis", paper_id=p.id)
            with a2:
                if st.button("Summarise", key=f"home_sum_{p.id}", width="stretch"):
                    navigate_to("AI Summarizer", paper_id=p.id)

    with right:
        st.markdown('<div class="rp-section-label">Recent Notebooks</div>', unsafe_allow_html=True)
        if notebooks:
            for nb in notebooks[:3]:
                st.markdown(
                    f"""
                    <div class="rp-card" style="padding:15px 18px; margin-bottom:10px; border-left:4px solid {html.escape(nb['color'])};">
                        <div class="rp-card-title" style="font-size:18px;">{html.escape(nb['name'])}</div>
                        <div class="rp-card-meta" style="margin-bottom:0;">{nb['paper_count']} source(s) • {html.escape((nb['description'] or 'Research notebook')[:80])}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                if st.button(f"Open Notebook", key=f"home_nb_open_{nb['id']}", width="stretch"):
                    navigate_to("My Notebooks", notebook_id=nb["id"])
        else:
            st.caption("Create a notebook in **My Notebooks** to organize sources and ask grounded questions.")

        st.markdown('<div class="rp-section-label" style="margin-top:20px;">Research Activity</div>', unsafe_allow_html=True)
        if activities:
            rows = []
            for act in activities[:6]:
                ts = act.created_at.strftime("%b %d, %H:%M") if act.created_at else ""
                rows.append(
                    f"""
                    <div class="rp-activity-item">
                        <div class="rp-activity-dot"></div>
                        <div>
                            <div class="rp-activity-title">{html.escape(act.title[:80])}</div>
                            <div class="rp-activity-meta">{html.escape(ts)} • {html.escape((act.description or act.activity_type)[:90])}</div>
                        </div>
                    </div>
                    """
                )
            st.markdown(f'<div class="rp-card" style="padding:12px 16px;">{"".join(rows)}</div>', unsafe_allow_html=True)

    # Interactive Research Analytics Charts
    st.markdown('<div class="rp-section-label">Research Intelligence Analytics</div>', unsafe_allow_html=True)
    v1, v2 = st.columns(2)
    v3, v4 = st.columns(2)

    with v1:
        if trends:
            fig_t = px.area(
                x=[t[0] for t in trends],
                y=[t[1] for t in trends],
                title="Publication Trend by Year",
                markers=True,
                color_discrete_sequence=["#2E52A8"],
            )
            fig_t.update_traces(fill="tozeroy", fillcolor="rgba(46, 82, 168, 0.12)")
            fig_t = apply_plotly_theme(fig_t, height=290)
            fig_t.update_layout(xaxis_title="Year", yaxis_title="Papers", yaxis=dict(dtick=1))
            st.plotly_chart(fig_t, width="stretch", key="home_pub_trend_chart")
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
                        marker=dict(colors=["#2E52A8", "#6355D8", "#0E9DB3", "#4F86C6", "#8B7FE8", "#10B981", "#F59E0B"]),
                        textinfo="percent",
                    )
                ]
            )
            fig_dom = apply_plotly_theme(fig_dom, height=290)
            fig_dom.update_layout(title="Research Topic Distribution", legend=dict(font=dict(size=12), orientation="h", y=-0.18))
            st.plotly_chart(fig_dom, width="stretch", key="home_domain_chart")

    with v3:
        alg_data = stats["top_algorithms"][:8]
        if alg_data:
            fig_a = px.bar(
                x=[a[1] for a in reversed(alg_data)],
                y=[a[0] for a in reversed(alg_data)],
                orientation="h",
                title="Frequently Used Algorithms",
                color_discrete_sequence=["#2E52A8"],
            )
            fig_a = apply_plotly_theme(fig_a, height=290)
            fig_a.update_layout(xaxis_title="Papers", yaxis_title="", xaxis=dict(dtick=1))
            st.plotly_chart(fig_a, width="stretch", key="home_algo_chart")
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
                color_discrete_sequence=["#6355D8"],
            )
            fig_d = apply_plotly_theme(fig_d, height=290)
            fig_d.update_layout(xaxis_title="Papers", yaxis_title="", xaxis=dict(dtick=1))
            st.plotly_chart(fig_d, width="stretch", key="home_ds_chart")
        else:
            st.caption("Run Paper Analysis to visualize extracted datasets.")
