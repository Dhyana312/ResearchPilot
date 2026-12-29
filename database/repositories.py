"""Repository layer providing clean CRUD and analytics queries over SQLAlchemy."""

from __future__ import annotations

from collections import Counter
from typing import Any, Dict, List, Optional, Sequence

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, joinedload

from database.connection import get_db
from database.models import (
    Author,
    KnowledgeEntity,
    KnowledgeRelationship,
    LiteratureReview,
    Notebook,
    NotebookPaper,
    Paper,
    PaperAnalysis,
    PaperChunk,
    PaperComparison,
    ResearchActivity,
)
from utils.helpers import dedupe_preserve_order, normalize_entity_key, safe_json_dumps


def get_active_user_id(explicit_user_id: Optional[int] = None) -> Optional[int]:
    """Return explicit user_id if passed, else the authenticated Streamlit session user_id."""
    if explicit_user_id is not None:
        return int(explicit_user_id)
    try:
        import streamlit as st

        uid = st.session_state.get("auth_user_id")
        return int(uid) if uid is not None else None
    except Exception:
        return None


def log_activity(
    session: Session,
    activity_type: str,
    title: str,
    description: str = "",
    paper_id: Optional[int] = None,
    notebook_id: Optional[int] = None,
    metadata: Optional[Dict[str, Any]] = None,
    user_id: Optional[int] = None,
) -> ResearchActivity:
    """Persist a user-scoped research activity record."""
    act = ResearchActivity(
        user_id=get_active_user_id(user_id),
        activity_type=activity_type,
        title=title[:300],
        description=description,
        paper_id=paper_id,
        notebook_id=notebook_id,
        metadata_json=safe_json_dumps(metadata or {}),
    )
    session.add(act)
    return act


def get_or_create_author(session: Session, name: str) -> Optional[Author]:
    """Get or create a normalized Author record."""
    clean = " ".join((name or "").split()).strip()
    if not clean or len(clean) < 2:
        return None
    norm = clean.lower()
    existing = session.scalar(select(Author).where(Author.normalized_name == norm))
    if existing:
        return existing
    author = Author(name=clean[:250], normalized_name=norm[:250])
    session.add(author)
    session.flush()
    return author


def sync_paper_authors(session: Session, paper: Paper, author_names: Sequence[str]) -> None:
    """Synchronize normalized Author rows linked to a Paper."""
    clean_names = dedupe_preserve_order(author_names)
    authors: List[Author] = []
    for name in clean_names:
        author = get_or_create_author(session, name)
        if author is not None:
            authors.append(author)
    paper.authors = authors
    paper.authors_text = ", ".join(a.name for a in authors)


def get_paper_by_hash(file_hash: str) -> Optional[Paper]:
    with get_db() as session:
        return session.scalar(select(Paper).where(Paper.file_hash == file_hash))


def get_paper_by_id(paper_id: int, include_chunks: bool = False) -> Optional[Paper]:
    with get_db() as session:
        opts = [joinedload(Paper.authors), joinedload(Paper.analysis)]
        if include_chunks:
            opts.append(joinedload(Paper.chunks))
        stmt = select(Paper).options(*opts).where(Paper.id == paper_id)
        paper = session.scalar(stmt)
        if paper:
            session.expunge_all()
        return paper


def list_papers(
    status_filter: Optional[str] = None,
    domain_filter: Optional[str] = None,
    search_query: Optional[str] = None,
    user_id: Optional[int] = None,
) -> List[Paper]:
    uid = get_active_user_id(user_id)
    with get_db() as session:
        stmt = (
            select(Paper)
            .options(joinedload(Paper.authors), joinedload(Paper.analysis))
            .order_by(desc(Paper.uploaded_at))
        )
        if uid is not None:
            stmt = stmt.where(Paper.user_id == uid)
        if status_filter and status_filter != "All":
            stmt = stmt.where(Paper.processing_status == status_filter)
        if domain_filter and domain_filter != "All":
            stmt = stmt.where(Paper.domain == domain_filter)
        papers = list(session.scalars(stmt).unique().all())
        if search_query and search_query.strip():
            q = search_query.strip().lower()
            papers = [
                p
                for p in papers
                if q in (p.title or "").lower()
                or q in (p.authors_text or "").lower()
                or q in (p.domain or "").lower()
                or q in (p.doi or "").lower()
                or q in (p.file_name or "").lower()
            ]
        session.expunge_all()
        return papers


def delete_paper_record(paper_id: int) -> Optional[str]:
    """Delete a paper from the DB and return its file_path for cleanup."""
    with get_db() as session:
        paper = session.get(Paper, paper_id)
        if not paper:
            return None
        file_path = paper.file_path
        title = paper.title
        # Clean knowledge graph entities tied strictly to this paper
        entities = list(
            session.scalars(
                select(KnowledgeEntity).where(KnowledgeEntity.paper_id == paper_id)
            ).all()
        )
        for ent in entities:
            session.delete(ent)
        session.delete(paper)
        log_activity(session, "paper_deleted", f"Removed paper: {title[:120]}")
        return file_path


def get_chunks_for_papers(
    paper_ids: Optional[Sequence[int]] = None,
    user_id: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """Return lightweight chunk dictionaries with paper metadata strictly scoped to the active user."""
    uid = get_active_user_id(user_id)
    with get_db() as session:
        stmt = (
            select(
                PaperChunk,
                Paper.title,
                Paper.authors_text,
                Paper.publication_year,
                Paper.file_name,
                Paper.external_url,
                Paper.doi,
                Paper.source_type,
            )
            .join(Paper, PaperChunk.paper_id == Paper.id)
            .order_by(PaperChunk.paper_id, PaperChunk.chunk_index)
        )
        if uid is not None:
            stmt = stmt.where(Paper.user_id == uid)
        if paper_ids is not None:
            id_list = [int(x) for x in paper_ids]
            if not id_list:
                return []
            stmt = stmt.where(PaperChunk.paper_id.in_(id_list))
        rows = session.execute(stmt).all()
        return [
            {
                "id": chunk.id,
                "vector_id": chunk.vector_id,
                "paper_id": chunk.paper_id,
                "paper_title": title,
                "authors_text": authors_text,
                "publication_year": pub_year,
                "file_name": file_name,
                "external_url": ext_url or "",
                "doi": doi or "",
                "source_type": src_type or "uploaded_pdf",
                "chunk_index": chunk.chunk_index,
                "page_number": chunk.page_number,
                "section_name": chunk.section_name,
                "content": chunk.content,
            }
            for chunk, title, authors_text, pub_year, file_name, ext_url, doi, src_type in rows
        ]


# Notebook CRUD
def create_notebook(
    name: str,
    description: str = "",
    color: str = "#3457A4",
    user_id: Optional[int] = None,
) -> Notebook:
    uid = get_active_user_id(user_id)
    with get_db() as session:
        nb = Notebook(user_id=uid, name=name.strip()[:200], description=description.strip(), color=color)
        session.add(nb)
        session.flush()
        log_activity(
            session,
            "notebook_created",
            f"Created notebook: {nb.name}",
            description=description,
            notebook_id=nb.id,
            user_id=uid,
        )
        session.refresh(nb)
        session.expunge(nb)
        return nb


def list_notebooks(user_id: Optional[int] = None) -> List[Dict[str, Any]]:
    uid = get_active_user_id(user_id)
    with get_db() as session:
        stmt = select(Notebook).order_by(desc(Notebook.updated_at))
        if uid is not None:
            stmt = stmt.where(Notebook.user_id == uid)
        notebooks = list(session.scalars(stmt).all())
        result: List[Dict[str, Any]] = []
        for nb in notebooks:
            links = list(
                session.scalars(
                    select(NotebookPaper).where(NotebookPaper.notebook_id == nb.id)
                ).all()
            )
            paper_ids = [lnk.paper_id for lnk in links]
            result.append(
                {
                    "id": nb.id,
                    "name": nb.name,
                    "description": nb.description,
                    "color": nb.color,
                    "paper_count": len(paper_ids),
                    "paper_ids": paper_ids,
                    "created_at": nb.created_at,
                    "updated_at": nb.updated_at,
                }
            )
        return result


def add_paper_to_notebook(notebook_id: int, paper_id: int) -> bool:
    with get_db() as session:
        existing = session.scalar(
            select(NotebookPaper).where(
                NotebookPaper.notebook_id == notebook_id,
                NotebookPaper.paper_id == paper_id,
            )
        )
        if existing:
            return False
        nb = session.get(Notebook, notebook_id)
        paper = session.get(Paper, paper_id)
        if not nb or not paper:
            return False
        session.add(NotebookPaper(notebook_id=notebook_id, paper_id=paper_id))
        nb.updated_at = paper.updated_at
        log_activity(
            session,
            "notebook_updated",
            f"Added '{paper.title[:80]}' to {nb.name}",
            paper_id=paper_id,
            notebook_id=notebook_id,
        )
        return True


def remove_paper_from_notebook(notebook_id: int, paper_id: int) -> bool:
    with get_db() as session:
        link = session.scalar(
            select(NotebookPaper).where(
                NotebookPaper.notebook_id == notebook_id,
                NotebookPaper.paper_id == paper_id,
            )
        )
        if not link:
            return False
        session.delete(link)
        return True


def update_notebook(notebook_id: int, name: str, description: str = "", color: str = "#2E52A8") -> bool:
    """Update notebook title, description, and accent color."""
    with get_db() as session:
        nb = session.get(Notebook, notebook_id)
        if not nb:
            return False
        if name.strip():
            nb.name = name.strip()[:200]
        nb.description = description.strip()
        nb.color = color
        log_activity(session, "notebook_updated", f"Updated notebook: {nb.name}", notebook_id=nb.id)
        return True


def save_discovered_paper(item: Dict[str, Any], notebook_id: Optional[int] = None) -> Dict[str, Any]:
    """Save a globally discovered paper into SQLite (deduplicated by DOI/hash) and optionally link to a notebook."""
    import hashlib
    import re

    title = " ".join((item.get("title") or "").split()).strip()
    if not title:
        return {"success": False, "error": "Missing paper title."}

    doi = (item.get("doi") or "").strip()
    norm_key = doi.lower() if doi else re.sub(r"[^a-z0-9]", "", title.lower())
    file_hash = hashlib.sha256(f"discovered::{norm_key}".encode("utf-8")).hexdigest()

    authors_list = item.get("authors") or []
    if isinstance(authors_list, str):
        authors_list = [a.strip() for a in authors_list.split(",") if a.strip()]
    abstract = (item.get("abstract") or item.get("summary") or "").strip()
    venue = (item.get("venue") or "").strip()
    domain = (item.get("domain") or "General Research").strip()
    year_raw = item.get("year")
    try:
        pub_year = int(year_raw) if year_raw is not None and str(year_raw).isdigit() else None
    except (TypeError, ValueError):
        pub_year = None
    sources = item.get("sources") or ([item.get("source")] if item.get("source") else ["Academic API"])
    sources_str = ", ".join(str(s) for s in sources if s)
    ext_url = (item.get("url") or "").strip()
    pdf_url = (item.get("pdf_url") or "").strip()
    citations = item.get("citations")
    is_oa = bool(item.get("is_open_access"))
    pub_type = (item.get("publication_type") or "Research Paper").strip()

    with get_db() as session:
        existing = session.scalar(select(Paper).where(Paper.file_hash == file_hash))
        if not existing and doi:
            existing = session.scalar(select(Paper).where(func.lower(Paper.doi) == doi.lower()))

        already_existed = existing is not None
        if existing is not None:
            paper = existing
            if not paper.abstract and abstract:
                paper.abstract = abstract
            if not paper.external_url and ext_url:
                paper.external_url = ext_url
            if not paper.pdf_url and pdf_url:
                paper.pdf_url = pdf_url
            if citations is not None and (paper.citation_count is None or int(citations) > paper.citation_count):
                paper.citation_count = int(citations)
        else:
            full_text = f"Title: {title}\nAuthors: {', '.join(authors_list)}\nVenue: {venue}\nYear: {pub_year or 'n.d.'}\nDOI: {doi or 'N/A'}\n\nAbstract\n{abstract or 'Abstract not provided by source database.'}"
            paper = Paper(
                user_id=get_active_user_id(),
                title=title[:490],
                authors_text=", ".join(authors_list),
                publication_year=pub_year,
                doi=doi[:250] if doi else None,
                abstract=abstract,
                journal_or_venue=venue[:290],
                domain=domain[:190],
                file_name=f"[Source] {title[:80]}",
                file_path=ext_url[:990],
                file_hash=file_hash,
                file_size_bytes=len(full_text.encode("utf-8")),
                page_count=1,
                word_count=len(full_text.split()),
                raw_text=full_text,
                cleaned_text=full_text,
                processing_status="completed",
                processing_log=f"Imported metadata & abstract from {sources_str}.",
                chunk_count=1,
                source_type="discovered_api",
                source_databases=sources_str[:240],
                external_url=ext_url[:990],
                pdf_url=pdf_url[:990],
                citation_count=int(citations) if citations is not None else None,
                is_open_access=is_oa,
                publication_type=pub_type[:95],
            )
            session.add(paper)
            session.flush()
            if authors_list:
                sync_paper_authors(session, paper, authors_list)
            # Create searchable abstract chunk so BM25/RAG/Analysis work seamlessly
            session.add(
                PaperChunk(
                    paper_id=paper.id,
                    chunk_index=0,
                    page_number=1,
                    section_name="Abstract & Metadata",
                    content=full_text[:3000],
                    token_estimate=max(1, len(full_text.split())),
                    vector_id=f"paper_{paper.id}_chunk_0",
                )
            )
            log_activity(
                session,
                "paper_saved",
                f"Saved discovered paper: {paper.title[:100]}",
                description=f"Source: {sources_str}",
                paper_id=paper.id,
            )

        linked_nb = False
        if notebook_id is not None:
            existing_link = session.scalar(
                select(NotebookPaper).where(
                    NotebookPaper.notebook_id == notebook_id,
                    NotebookPaper.paper_id == paper.id,
                )
            )
            if not existing_link:
                session.add(NotebookPaper(notebook_id=notebook_id, paper_id=paper.id))
                linked_nb = True

        paper_id = paper.id
        paper_title = paper.title

    return {
        "success": True,
        "paper_id": paper_id,
        "title": paper_title,
        "already_existed": already_existed,
        "linked_notebook": linked_nb,
    }


def get_publication_trends(user_id: Optional[int] = None) -> List[tuple[int, int]]:
    """Return sorted (year, count) pairs for publication trend visualizations."""
    uid = get_active_user_id(user_id)
    with get_db() as session:
        stmt = (
            select(Paper.publication_year, func.count(Paper.id))
            .where(Paper.publication_year.is_not(None))
            .group_by(Paper.publication_year)
            .order_by(Paper.publication_year)
        )
        if uid is not None:
            stmt = stmt.where(Paper.user_id == uid)
        rows = session.execute(stmt).all()
        return [(int(y), int(c)) for y, c in rows if y and 1900 <= int(y) <= 2035]


def delete_notebook(notebook_id: int) -> bool:
    with get_db() as session:
        nb = session.get(Notebook, notebook_id)
        if not nb:
            return False
        name = nb.name
        session.delete(nb)
        log_activity(session, "notebook_deleted", f"Deleted notebook: {name}")
        return True


def get_notebook_paper_ids(notebook_id: int) -> List[int]:
    with get_db() as session:
        rows = session.scalars(
            select(NotebookPaper.paper_id).where(NotebookPaper.notebook_id == notebook_id)
        ).all()
        return list(rows)


# Comparisons & Literature Reviews
def list_comparisons(user_id: Optional[int] = None) -> List[PaperComparison]:
    uid = get_active_user_id(user_id)
    with get_db() as session:
        stmt = select(PaperComparison).order_by(desc(PaperComparison.created_at))
        if uid is not None:
            stmt = stmt.where(PaperComparison.user_id == uid)
        items = list(session.scalars(stmt).all())
        session.expunge_all()
        return items


def delete_comparison(comparison_id: int) -> bool:
    with get_db() as session:
        obj = session.get(PaperComparison, comparison_id)
        if not obj:
            return False
        session.delete(obj)
        return True


def list_literature_reviews(user_id: Optional[int] = None) -> List[LiteratureReview]:
    uid = get_active_user_id(user_id)
    with get_db() as session:
        stmt = select(LiteratureReview).order_by(desc(LiteratureReview.created_at))
        if uid is not None:
            stmt = stmt.where(LiteratureReview.user_id == uid)
        items = list(session.scalars(stmt).all())
        session.expunge_all()
        return items


def delete_literature_review(review_id: int) -> bool:
    with get_db() as session:
        obj = session.get(LiteratureReview, review_id)
        if not obj:
            return False
        session.delete(obj)
        return True


def list_recent_activities(limit: int = 12, user_id: Optional[int] = None) -> List[ResearchActivity]:
    uid = get_active_user_id(user_id)
    with get_db() as session:
        stmt = select(ResearchActivity).order_by(desc(ResearchActivity.created_at)).limit(limit)
        if uid is not None:
            stmt = stmt.where(ResearchActivity.user_id == uid)
        items = list(session.scalars(stmt).all())
        session.expunge_all()
        return items


def get_dashboard_stats(user_id: Optional[int] = None) -> Dict[str, Any]:
    """Compute real live statistics directly from SQLite scoped to the active user."""
    uid = get_active_user_id(user_id)
    with get_db() as session:
        p_stmt = select(func.count(Paper.id))
        pa_stmt = select(func.count(Paper.id)).where(Paper.is_analyzed.is_(True))
        pi_stmt = select(func.count(Paper.id)).where(Paper.is_indexed.is_(True))
        nb_stmt = select(func.count(Notebook.id))
        cm_stmt = select(func.count(PaperComparison.id))
        lr_stmt = select(func.count(LiteratureReview.id))
        p_list_stmt = select(Paper)
        an_list_stmt = select(PaperAnalysis).join(Paper, PaperAnalysis.paper_id == Paper.id)
        ch_stmt = select(func.count(PaperChunk.id)).join(Paper, PaperChunk.paper_id == Paper.id)
        if uid is not None:
            p_stmt = p_stmt.where(Paper.user_id == uid)
            pa_stmt = pa_stmt.where(Paper.user_id == uid)
            pi_stmt = pi_stmt.where(Paper.user_id == uid)
            nb_stmt = nb_stmt.where(Notebook.user_id == uid)
            cm_stmt = cm_stmt.where(PaperComparison.user_id == uid)
            lr_stmt = lr_stmt.where(LiteratureReview.user_id == uid)
            p_list_stmt = p_list_stmt.where(Paper.user_id == uid)
            an_list_stmt = an_list_stmt.where(Paper.user_id == uid)
            ch_stmt = ch_stmt.where(Paper.user_id == uid)

        total_papers = session.scalar(p_stmt) or 0
        analyzed_papers = session.scalar(pa_stmt) or 0
        indexed_papers = session.scalar(pi_stmt) or 0
        total_notebooks = session.scalar(nb_stmt) or 0
        total_comparisons = session.scalar(cm_stmt) or 0
        total_reviews = session.scalar(lr_stmt) or 0
        total_chunks = session.scalar(ch_stmt) or 0
        total_entities = session.scalar(select(func.count(KnowledgeEntity.id))) or 0
        total_relationships = session.scalar(select(func.count(KnowledgeRelationship.id))) or 0

        papers = list(session.scalars(p_list_stmt).all())
        analyses = list(session.scalars(an_list_stmt).all())

        domain_counter: Counter[str] = Counter()
        for p in papers:
            domain = (p.domain or "General Research").strip()
            domain_counter[domain] += 1

        algo_counter: Counter[str] = Counter()
        dataset_counter: Counter[str] = Counter()
        for a in analyses:
            for alg in a.algorithms_used:
                if alg and alg.lower() not in {"not explicitly stated in the paper.", "none", "n/a"}:
                    algo_counter[alg.strip()] += 1
            for ds in a.datasets_used:
                if ds and ds.lower() not in {"not explicitly stated in the paper.", "none", "n/a"}:
                    dataset_counter[ds.strip()] += 1

        return {
            "total_papers": total_papers,
            "analyzed_papers": analyzed_papers,
            "indexed_papers": indexed_papers,
            "total_notebooks": total_notebooks,
            "total_comparisons": total_comparisons,
            "total_reviews": total_reviews,
            "total_chunks": total_chunks,
            "total_entities": total_entities,
            "total_relationships": total_relationships,
            "domain_distribution": domain_counter.most_common(10),
            "top_algorithms": algo_counter.most_common(10),
            "top_datasets": dataset_counter.most_common(10),
        }


def upsert_knowledge_entity(
    session: Session,
    name: str,
    entity_type: str,
    description: str = "",
    paper_id: Optional[int] = None,
) -> Optional[KnowledgeEntity]:
    """Insert or retrieve a deduplicated KnowledgeEntity node."""
    clean_name = " ".join((name or "").split()).strip()
    if not clean_name:
        return None
    norm_key = normalize_entity_key(entity_type, clean_name)
    existing = session.scalar(
        select(KnowledgeEntity).where(KnowledgeEntity.normalized_key == norm_key)
    )
    if existing:
        if description and not existing.description:
            existing.description = description
        return existing
    entity = KnowledgeEntity(
        name=clean_name[:340],
        entity_type=entity_type.strip().lower(),
        normalized_key=norm_key[:440],
        description=description,
        paper_id=paper_id,
    )
    session.add(entity)
    session.flush()
    return entity


def upsert_knowledge_relationship(
    session: Session,
    source_id: int,
    target_id: int,
    relation_type: str,
    weight: float = 1.0,
    evidence: str = "",
) -> Optional[KnowledgeRelationship]:
    """Insert or update a directed KnowledgeRelationship edge."""
    if source_id == target_id:
        return None
    existing = session.scalar(
        select(KnowledgeRelationship).where(
            KnowledgeRelationship.source_entity_id == source_id,
            KnowledgeRelationship.target_entity_id == target_id,
            KnowledgeRelationship.relation_type == relation_type,
        )
    )
    if existing:
        existing.weight = max(existing.weight, weight)
        if evidence and not existing.evidence:
            existing.evidence = evidence
        return existing
    rel = KnowledgeRelationship(
        source_entity_id=source_id,
        target_entity_id=target_id,
        relation_type=relation_type,
        weight=weight,
        evidence=evidence,
    )
    session.add(rel)
    session.flush()
    return rel
