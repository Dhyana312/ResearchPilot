"""Interactive Knowledge Graph explorer using NetworkX and PyVis."""

from __future__ import annotations

import streamlit as st

from components.ui_helpers import render_empty_state, render_page_header
from database.repositories import list_papers
from services.knowledge_graph_service import ENTITY_COLORS, KnowledgeGraphService


def render_knowledge_graph() -> None:
    render_page_header(
        "Research Knowledge Graph",
        "Explore interactive relationships connecting papers, authors, algorithms, datasets, domains, methodologies, and research topics.",
        eyebrow="RESEARCH SYNTHESIS",
    )

    papers = list_papers()
    if not papers:
        render_empty_state(
            "🕸️",
            "No Knowledge Graph Data Yet",
            "Upload and analyze papers in the Research Library to construct an interactive research knowledge graph.",
        )
        return

    kg = KnowledgeGraphService()
    summary = kg.get_graph_summary()
    if summary["total_nodes"] == 0:
        with st.spinner("Building initial knowledge graph from stored papers..."):
            kg.rebuild_graph()
            summary = kg.get_graph_summary()

    # Controls
    c1, c2, c3, c4 = st.columns([1.8, 1.8, 1.6, 1.0])
    available_types = sorted(summary["by_type"].keys()) or list(ENTITY_COLORS.keys())
    available_rels = sorted(summary["by_relation"].keys())

    with c1:
        selected_types = st.multiselect(
            "Entity types",
            options=available_types,
            default=available_types,
            format_func=lambda t: t.title(),
            key="kg_entity_filter",
        )
    with c2:
        selected_rels = st.multiselect(
            "Relationship types",
            options=available_rels,
            default=available_rels,
            format_func=lambda r: r.replace("_", " ").title(),
            key="kg_rel_filter",
        )
    with c3:
        search_term = st.text_input(
            "Focus node",
            placeholder="Search author, algorithm, dataset...",
            key="kg_search_term",
        )
    with c4:
        st.markdown("<div style='height:26px'></div>", unsafe_allow_html=True)
        if st.button("🔄 Rebuild", type="primary", width="stretch", key="kg_rebuild_btn"):
            with st.spinner("Rebuilding graph from database..."):
                res = kg.rebuild_graph()
            st.success(f"Rebuilt graph: {res['nodes']} nodes, {res['edges']} relationships.")
            st.rerun()

    # Legend strip
    legend_html = "".join(
        f'<span style="display:inline-flex;align-items:center;gap:5px;margin-right:12px;font-size:12px;color:#3A4A63;">'
        f'<span style="width:10px;height:10px;border-radius:50%;background:{color};display:inline-block;"></span>'
        f'{etype.title()} ({summary["by_type"].get(etype, 0)})</span>'
        for etype, color in ENTITY_COLORS.items()
        if summary["by_type"].get(etype, 0) > 0
    )
    st.markdown(
        f'<div class="rp-card" style="padding:10px 14px; margin-bottom:10px;">{legend_html}</div>',
        unsafe_allow_html=True,
    )

    graph = kg.load_networkx_graph(
        entity_types=selected_types or None,
        relation_types=selected_rels or None,
        search_term=search_term,
    )

    if graph.number_of_nodes() == 0:
        render_empty_state(
            "🔍",
            "No Matching Nodes",
            "Adjust your entity filters or focus search term to display nodes in the graph.",
        )
        return

    st.caption(
        f"Displaying **{graph.number_of_nodes()}** node(s) and **{graph.number_of_edges()}** relationship(s). "
        "Drag nodes to rearrange, hover for details, and scroll to zoom."
    )

    try:
        html_str = kg.render_pyvis_html(graph, height="600px")
        with st.container(border=True):
            st.iframe(
                html_str,
                height=620,
                alt="Interactive research knowledge graph linking papers, authors, algorithms, datasets, and domains",
            )
    except Exception as exc:
        st.error(f"Could not render PyVis graph: {exc}")

    # Top connected entities table
    degrees = sorted(graph.degree(), key=lambda x: x[1], reverse=True)[:10]
    if degrees:
        with st.expander("Most Connected Research Entities", expanded=False):
            for nid, deg in degrees:
                data = graph.nodes[nid]
                st.markdown(
                    f"- **{data.get('label')}** "
                    f"<span class='rp-badge rp-badge-neutral'>{data.get('entity_type', '').title()}</span> "
                    f"— {deg} connection(s)",
                    unsafe_allow_html=True,
                )
