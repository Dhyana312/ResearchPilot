"""ChromaDB persistent vector store synchronized with SQLAlchemy PaperChunk rows."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Sequence

from sqlalchemy import select

from config.settings import get_settings
from database.connection import get_db
from database.models import Paper, PaperChunk
from services.embedding_service import EmbeddingService

logger = logging.getLogger("researchpilot.vector")

COLLECTION_NAME = "researchpilot_chunks"


class VectorService:
    """Manages ChromaDB persistence, indexing, deletion, and vector similarity search."""

    def __init__(
        self,
        persist_dir: Optional[str] = None,
        embedding_service: Optional[EmbeddingService] = None,
        collection_name: str = COLLECTION_NAME,
    ) -> None:
        settings = get_settings()
        self.persist_dir = str(persist_dir or settings.vector_store_path)
        self.collection_name = collection_name
        self.embedding_service = embedding_service or EmbeddingService()
        self._client = None
        self._collection = None
        self.last_error: Optional[str] = None

    def _get_collection(self):
        if self._collection is not None:
            return self._collection
        try:
            import chromadb
            from chromadb.config import Settings as ChromaSettings

            self._client = chromadb.PersistentClient(
                path=self.persist_dir,
                settings=ChromaSettings(anonymized_telemetry=False),
            )
            self._collection = self._client.get_or_create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": "cosine"},
            )
            self.last_error = None
            return self._collection
        except Exception as exc:
            self.last_error = f"ChromaDB initialization error: {exc}"
            logger.exception("Failed to initialize ChromaDB at %s", self.persist_dir)
            return None

    def get_vector_count(self) -> int:
        col = self._get_collection()
        if col is None:
            return 0
        try:
            return int(col.count())
        except Exception:
            return 0

    def delete_paper_vectors(self, paper_id: int) -> bool:
        """Delete all indexed chunks belonging to a paper from ChromaDB."""
        col = self._get_collection()
        if col is None:
            return False
        try:
            col.delete(where={"paper_id": int(paper_id)})
            return True
        except Exception as exc:
            logger.warning("Failed deleting vectors for paper %s: %s", paper_id, exc)
            return False

    def index_paper_chunks(
        self,
        paper_id: int,
        precomputed_embeddings: Optional[List[List[float]]] = None,
    ) -> Dict[str, Any]:
        """Generate embeddings and upsert all chunks of a paper into ChromaDB."""
        col = self._get_collection()
        if col is None:
            return {"success": False, "indexed": 0, "error": self.last_error or "Vector DB unavailable."}

        with get_db() as session:
            paper = session.get(Paper, paper_id)
            if not paper:
                return {"success": False, "indexed": 0, "error": f"Paper {paper_id} not found."}
            chunks = list(
                session.scalars(
                    select(PaperChunk)
                    .where(PaperChunk.paper_id == paper_id)
                    .order_by(PaperChunk.chunk_index)
                ).all()
            )
            if not chunks:
                paper.is_indexed = False
                return {"success": False, "indexed": 0, "error": "No text chunks found to index."}

            texts = [c.content for c in chunks]
            ids = [c.vector_id for c in chunks]
            metadatas = [
                {
                    "paper_id": int(paper.id),
                    "paper_title": str(paper.title)[:250],
                    "chunk_index": int(c.chunk_index),
                    "page_number": int(c.page_number),
                    "section_name": str(c.section_name)[:120],
                    "file_name": str(paper.file_name)[:180],
                }
                for c in chunks
            ]

        embeddings = (
            precomputed_embeddings
            if precomputed_embeddings is not None
            else self.embedding_service.embed_texts(texts)
        )
        if embeddings is None or len(embeddings) != len(texts):
            err = self.embedding_service.last_error or "Embedding generation returned empty vectors."
            return {"success": False, "indexed": 0, "error": err}

        # Remove old entries for this paper first to prevent stale duplicates
        self.delete_paper_vectors(paper_id)

        try:
            # Upsert in safe batches
            batch = 100
            for start in range(0, len(ids), batch):
                col.upsert(
                    ids=ids[start : start + batch],
                    embeddings=embeddings[start : start + batch],
                    documents=texts[start : start + batch],
                    metadatas=metadatas[start : start + batch],
                )
        except Exception as exc:
            self.last_error = f"ChromaDB upsert failed: {exc}"
            logger.exception("ChromaDB upsert failed for paper %s", paper_id)
            return {"success": False, "indexed": 0, "error": self.last_error}

        with get_db() as session:
            paper = session.get(Paper, paper_id)
            if paper:
                paper.is_indexed = True

        return {"success": True, "indexed": len(ids), "error": None}

    def query_vectors(
        self,
        query: str,
        top_k: int = 10,
        paper_ids: Optional[Sequence[int]] = None,
        query_embedding: Optional[List[float]] = None,
    ) -> List[Dict[str, Any]]:
        """Run semantic cosine similarity search against ChromaDB."""
        col = self._get_collection()
        if col is None:
            return []
        total = self.get_vector_count()
        if total == 0:
            return []

        vec = query_embedding if query_embedding is not None else self.embedding_service.embed_query(query)
        if vec is None:
            return []

        where_filter = None
        if paper_ids is not None:
            id_list = [int(pid) for pid in paper_ids]
            if not id_list:
                return []
            where_filter = {"paper_id": id_list[0]} if len(id_list) == 1 else {"paper_id": {"$in": id_list}}

        try:
            res = col.query(
                query_embeddings=[vec],
                n_results=min(max(1, top_k), total),
                where=where_filter,
                include=["documents", "metadatas", "distances"],
            )
        except Exception as exc:
            self.last_error = f"Vector query failed: {exc}"
            logger.warning("Vector query failed: %s", exc)
            return []

        hits: List[Dict[str, Any]] = []
        ids = res.get("ids", [[]])[0]
        docs = res.get("documents", [[]])[0]
        metas = res.get("metadatas", [[]])[0]
        dists = res.get("distances", [[]])[0]

        for vid, doc, meta, dist in zip(ids, docs, metas, dists):
            sim = max(0.0, min(1.0, 1.0 - float(dist)))
            hits.append(
                {
                    "vector_id": vid,
                    "paper_id": int(meta.get("paper_id", 0)),
                    "paper_title": str(meta.get("paper_title", "")),
                    "chunk_index": int(meta.get("chunk_index", 0)),
                    "page_number": int(meta.get("page_number", 1)),
                    "section_name": str(meta.get("section_name", "Body")),
                    "file_name": str(meta.get("file_name", "")),
                    "content": doc or "",
                    "vector_score": sim,
                }
            )
        return hits

    def check_sync_status(self) -> Dict[str, Any]:
        """Compare SQLite PaperChunk counts against ChromaDB vector count."""
        with get_db() as session:
            db_chunks = len(list(session.scalars(select(PaperChunk.id)).all()))
            db_indexed_papers = len(
                list(session.scalars(select(Paper.id).where(Paper.is_indexed.is_(True))).all())
            )
            db_ready_papers = len(
                list(session.scalars(select(Paper.id).where(Paper.processing_status == "completed")).all())
            )
        vector_count = self.get_vector_count()
        return {
            "db_chunks": db_chunks,
            "vector_count": vector_count,
            "db_indexed_papers": db_indexed_papers,
            "db_ready_papers": db_ready_papers,
            "in_sync": db_chunks == vector_count,
        }

    def reindex_all_papers(self) -> Dict[str, Any]:
        """Synchronize all completed papers from SQLite into ChromaDB."""
        with get_db() as session:
            paper_ids = list(
                session.scalars(
                    select(Paper.id).where(Paper.processing_status == "completed")
                ).all()
            )
        succeeded = 0
        failed: List[str] = []
        total_chunks = 0
        for pid in paper_ids:
            out = self.index_paper_chunks(pid)
            if out["success"]:
                succeeded += 1
                total_chunks += int(out["indexed"])
            else:
                failed.append(f"Paper #{pid}: {out.get('error')}")
        return {
            "total_papers": len(paper_ids),
            "succeeded": succeeded,
            "failed": failed,
            "total_chunks": total_chunks,
        }
