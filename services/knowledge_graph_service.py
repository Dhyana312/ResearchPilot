"""Knowledge graph builder and interactive PyVis renderer backed by SQLite and NetworkX."""

from __future__ import annotations

import logging
from collections import defaultdict
from typing import Any, Dict, List, Optional, Sequence, Set

import networkx as nx
from sqlalchemy import delete, select
from sqlalchemy.orm import joinedload

from database.connection import get_db
from database.models import KnowledgeEntity, KnowledgeRelationship, Paper
from database.repositories import (
    log_activity,
    upsert_knowledge_entity,
    upsert_knowledge_relationship,
)
from utils.helpers import NOT_STATED, truncate_text

logger = logging.getLogger("researchpilot.kg")

ENTITY_COLORS: Dict[str, str] = {
    "paper": "#3457A4",       # Royal Blue
    "author": "#6B7FDB",      # Muted Indigo
    "algorithm": "#0EA5A8",   # Teal / Cyan accent
    "dataset": "#D97706",     # Amber
    "domain": "#7C3AED",      # Soft Violet
    "topic": "#2563EB",       # Sky Blue
    "methodology": "#059669", # Emerald
}

ENTITY_SHAPES: Dict[str, str] = {
    "paper": "box",
    "author": "dot",
    "algorithm": "diamond",
    "dataset": "triangle",
    "domain": "hexagon",
    "topic": "ellipse",
    "methodology": "dot",
}


class KnowledgeGraphService:
    """Builds, persists, queries, and visualizes the academic knowledge graph."""

    def rebuild_graph(self) -> Dict[str, Any]:
        """Rebuild all KnowledgeEntity and KnowledgeRelationship rows strictly from stored papers."""
        with get_db() as session:
            # Clear existing graph so deleted/updated papers stay cleanly synchronized
            session.execute(delete(KnowledgeRelationship))
            session.execute(delete(KnowledgeEntity))

            papers = list(
                session.scalars(
                    select(Paper).options(joinedload(Paper.authors), joinedload(Paper.analysis))
                )
                .unique()
                .all()
            )

            algo_to_papers: Dict[str, List[KnowledgeEntity]] = defaultdict(list)
            ds_to_papers: Dict[str, List[KnowledgeEntity]] = defaultdict(list)
            domain_to_papers: Dict[str, List[KnowledgeEntity]] = defaultdict(list)

            for p in papers:
                paper_ent = upsert_knowledge_entity(
                    session,
                    name=truncate_text(p.title, 70),
                    entity_type="paper",
                    description=f"Paper #{p.id}: {p.title} ({p.publication_year or 'n.d.'})",
                    paper_id=p.id,
                )
                if not paper_ent:
                    continue

                # Authors
                for author_name in p.authors_list[:8]:
                    auth_ent = upsert_knowledge_entity(
                        session, name=author_name, entity_type="author", description="Author"
                    )
                    if auth_ent:
                        upsert_knowledge_relationship(
                            session, auth_ent.id, paper_ent.id, "wrote", evidence=p.title
                        )

                # Domain
                domain = (p.domain or "").strip()
                if p.analysis and p.analysis.research_domain and p.analysis.research_domain != NOT_STATED:
                    domain = p.analysis.research_domain.strip()
                if domain and domain != NOT_STATED:
                    dom_ent = upsert_knowledge_entity(
                        session, name=domain, entity_type="domain", description="Research domain"
                    )
                    if dom_ent:
                        upsert_knowledge_relationship(
                            session, paper_ent.id, dom_ent.id, "belongs_to_domain"
                        )
                        domain_to_papers[dom_ent.name].append(paper_ent)

                # Topics / Keywords
                for kw in p.keywords[:6]:
                    topic_ent = upsert_knowledge_entity(
                        session, name=kw, entity_type="topic", description="Extracted research topic"
                    )
                    if topic_ent:
                        upsert_knowledge_relationship(
                            session, paper_ent.id, topic_ent.id, "discusses_topic"
                        )

                # Algorithms, datasets, methodology from analysis
                if p.analysis:
                    for alg in p.analysis.algorithms_used[:10]:
                        alg_ent = upsert_knowledge_entity(
                            session, name=alg, entity_type="algorithm", description="Algorithm / Model"
                        )
                        if alg_ent:
                            upsert_knowledge_relationship(
                                session, paper_ent.id, alg_ent.id, "uses_algorithm"
                            )
                            algo_to_papers[alg_ent.name].append(paper_ent)

                    for ds in p.analysis.datasets_used[:10]:
                        ds_ent = upsert_knowledge_entity(
                            session, name=ds, entity_type="dataset", description="Benchmark / Dataset"
                        )
                        if ds_ent:
                            upsert_knowledge_relationship(
                                session, paper_ent.id, ds_ent.id, "uses_dataset"
                            )
                            ds_to_papers[ds_ent.name].append(paper_ent)

                    meth = (p.analysis.research_methodology or "").strip()
                    if meth and meth != NOT_STATED:
                        meth_label = truncate_text(meth, 45)
                        meth_ent = upsert_knowledge_entity(
                            session,
                            name=meth_label,
                            entity_type="methodology",
                            description=truncate_text(meth, 220),
                        )
                        if meth_ent:
                            upsert_knowledge_relationship(
                                session, paper_ent.id, meth_ent.id, "uses_methodology"
                            )

            # Paper-to-paper inferred relationships based on actual shared entities
            for alg_name, plist in algo_to_papers.items():
                for i in range(len(plist)):
                    for j in range(i + 1, len(plist)):
                        upsert_knowledge_relationship(
                            session,
                            plist[i].id,
                            plist[j].id,
                            "shares_algorithm",
                            weight=1.2,
                            evidence=f"Both use {alg_name}",
                        )

            for ds_name, plist in ds_to_papers.items():
                for i in range(len(plist)):
                    for j in range(i + 1, len(plist)):
                        upsert_knowledge_relationship(
                            session,
                            plist[i].id,
                            plist[j].id,
                            "shares_dataset",
                            weight=1.3,
                            evidence=f"Both evaluate on {ds_name}",
                        )

            for dom_name, plist in domain_to_papers.items():
                for i in range(len(plist)):
                    for j in range(i + 1, len(plist)):
                        upsert_knowledge_relationship(
                            session,
                            plist[i].id,
                            plist[j].id,
                            "related_domain",
                            weight=0.8,
                            evidence=f"Shared domain: {dom_name}",
                        )

            node_count = len(list(session.scalars(select(KnowledgeEntity.id)).all()))
            edge_count = len(list(session.scalars(select(KnowledgeRelationship.id)).all()))
            log_activity(
                session,
                "knowledge_graph_rebuilt",
                "Updated knowledge graph",
                description=f"{node_count} nodes • {edge_count} relationships",
            )
            return {"nodes": node_count, "edges": edge_count, "papers_processed": len(papers)}

    def load_networkx_graph(
        self,
        entity_types: Optional[Sequence[str]] = None,
        relation_types: Optional[Sequence[str]] = None,
        search_term: str = "",
    ) -> nx.DiGraph:
        """Load filtered persisted knowledge graph into a NetworkX DiGraph."""
        G = nx.DiGraph()
        allowed_entities: Optional[Set[str]] = (
            {e.lower() for e in entity_types} if entity_types else None
        )
        allowed_rels: Optional[Set[str]] = (
            {r.lower() for r in relation_types} if relation_types else None
        )
        term = (search_term or "").strip().lower()

        with get_db() as session:
            entities = list(session.scalars(select(KnowledgeEntity)).all())
            relationships = list(session.scalars(select(KnowledgeRelationship)).all())

            ent_map = {e.id: e for e in entities}
            for e in entities:
                if allowed_entities is not None and e.entity_type.lower() not in allowed_entities:
                    continue
                if term and term not in e.name.lower() and term not in (e.description or "").lower():
                    continue
                G.add_node(
                    e.id,
                    label=e.name,
                    entity_type=e.entity_type,
                    description=e.description or "",
                    paper_id=e.paper_id,
                )

            # If searching, also pull 1-hop neighbors for context
            if term and G.nodes:
                neighbor_ids = set(G.nodes)
                for rel in relationships:
                    if rel.source_entity_id in neighbor_ids or rel.target_entity_id in neighbor_ids:
                        for nid in (rel.source_entity_id, rel.target_entity_id):
                            ent = ent_map.get(nid)
                            if ent and (allowed_entities is None or ent.entity_type.lower() in allowed_entities):
                                G.add_node(
                                    ent.id,
                                    label=ent.name,
                                    entity_type=ent.entity_type,
                                    description=ent.description or "",
                                    paper_id=ent.paper_id,
                                )

            for rel in relationships:
                if allowed_rels is not None and rel.relation_type.lower() not in allowed_rels:
                    continue
                if rel.source_entity_id in G.nodes and rel.target_entity_id in G.nodes:
                    G.add_edge(
                        rel.source_entity_id,
                        rel.target_entity_id,
                        relation_type=rel.relation_type,
                        weight=rel.weight,
                        evidence=rel.evidence or "",
                    )

        return G

    def render_pyvis_html(self, graph: nx.DiGraph, height: str = "620px") -> str:
        """Render a NetworkX graph to an interactive light-themed PyVis HTML string."""
        from pyvis.network import Network

        net = Network(
            height=height,
            width="100%",
            bgcolor="#FFFFFF",
            font_color="#17243A",
            directed=True,
            notebook=False,
            cdn_resources="in_line",
        )
        net.barnes_hut(
            gravity=-4500,
            central_gravity=0.25,
            spring_length=150,
            spring_strength=0.04,
            damping=0.09,
        )

        degrees = dict(graph.degree())
        for node_id, data in graph.nodes(data=True):
            etype = str(data.get("entity_type", "topic"))
            label = str(data.get("label", node_id))
            desc = str(data.get("description", ""))
            deg = degrees.get(node_id, 1)
            color = ENTITY_COLORS.get(etype, "#6B7FDB")
            shape = ENTITY_SHAPES.get(etype, "dot")
            size = min(38, 16 + deg * 2.8)
            tooltip = f"{etype.upper()}: {label}" + (f"\n{desc}" if desc else "") + f"\nConnections: {deg}"

            net.add_node(
                int(node_id),
                label=label[:32] + ("..." if len(label) > 32 else ""),
                title=tooltip,
                color={
                    "background": color,
                    "border": "#FFFFFF",
                    "highlight": {"background": "#17243A", "border": "#78C9D8"},
                },
                shape=shape,
                size=size,
                font={
                    "size": 12 if etype == "paper" else 11,
                    "face": "Inter, system-ui, sans-serif",
                    "color": "#FFFFFF" if etype == "paper" else "#17243A",
                },
                borderWidth=2,
            )

        for src, dst, data in graph.edges(data=True):
            rel = str(data.get("relation_type", "related_to")).replace("_", " ")
            ev = str(data.get("evidence", ""))
            title = f"{rel}" + (f" ({ev})" if ev else "")
            net.add_edge(
                int(src),
                int(dst),
                title=title,
                label=rel if len(graph.edges) <= 45 else "",
                color={"color": "#CBD5E1", "highlight": "#3457A4", "hover": "#6B7FDB"},
                width=max(1.2, float(data.get("weight", 1.0)) * 1.3),
                arrows="to",
                font={"size": 9, "color": "#718096", "align": "middle"},
                smooth={"type": "continuous"},
            )

        net.set_options(
            """
            {
              "interaction": {
                "hover": true,
                "navigationButtons": true,
                "keyboard": true,
                "tooltipDelay": 120
              },
              "physics": {
                "stabilization": {"iterations": 120}
              }
            }
            """
        )
        return net.generate_html(notebook=False)

    def get_graph_summary(self) -> Dict[str, Any]:
        """Return node/edge counts grouped by entity and relation types."""
        with get_db() as session:
            entities = list(session.scalars(select(KnowledgeEntity)).all())
            relationships = list(session.scalars(select(KnowledgeRelationship)).all())
            by_type: Dict[str, int] = defaultdict(int)
            for e in entities:
                by_type[e.entity_type] += 1
            by_rel: Dict[str, int] = defaultdict(int)
            for r in relationships:
                by_rel[r.relation_type] += 1
            return {
                "total_nodes": len(entities),
                "total_edges": len(relationships),
                "by_type": dict(by_type),
                "by_relation": dict(by_rel),
            }
