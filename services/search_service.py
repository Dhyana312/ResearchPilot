"""Hybrid search engine combining BM25, ChromaDB vector search, RRF fusion, and Cross-Encoder reranking."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Sequence

from rank_bm25 import BM25Okapi

from database.repositories import get_chunks_for_papers
from services.embedding_service import EmbeddingService
from services.nlp_service import tokenize_for_search
from services.vector_service import VectorService

logger = logging.getLogger("researchpilot.search")


class HybridSearchService:
    """Executes Query -> Preprocessing -> BM25 + Vector -> RRF Fusion -> Cross-Encoder Reranking."""

    def __init__(
        self,
        vector_service: Optional[VectorService] = None,
        embedding_service: Optional[EmbeddingService] = None,
    ) -> None:
        self.embedding_service = embedding_service or EmbeddingService()
        self.vector_service = vector_service or VectorService(embedding_service=self.embedding_service)

    def bm25_search(
        self,
        query: str,
        top_k: int = 12,
        paper_ids: Optional[Sequence[int]] = None,
        chunks: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Dict[str, Any]]:
        """Run BM25 lexical retrieval across stored PaperChunk records."""
        corpus_chunks = chunks if chunks is not None else get_chunks_for_papers(paper_ids=paper_ids)
        if not corpus_chunks:
            return []

        query_tokens = tokenize_for_search(query)
        if not query_tokens:
            return []

        tokenized_docs = [tokenize_for_search(c["content"]) for c in corpus_chunks]
        # Avoid empty-corpus crash if all docs tokenized to empty
        if not any(tokenized_docs):
            return []

        bm25 = BM25Okapi(tokenized_docs)
        raw_scores = bm25.get_scores(query_tokens)
        max_score = float(max(raw_scores)) if len(raw_scores) else 0.0

        ranked_idx = sorted(range(len(raw_scores)), key=lambda i: raw_scores[i], reverse=True)
        hits: List[Dict[str, Any]] = []
        for idx in ranked_idx[:top_k]:
            score = float(raw_scores[idx])
            if score <= 0.0:
                continue
            item = dict(corpus_chunks[idx])
            item["bm25_score"] = score
            item["bm25_norm"] = (score / max_score) if max_score > 0 else 0.0
            hits.append(item)
        return hits

    def vector_search(
        self,
        query: str,
        top_k: int = 12,
        paper_ids: Optional[Sequence[int]] = None,
    ) -> List[Dict[str, Any]]:
        """Run semantic cosine similarity retrieval via ChromaDB."""
        return self.vector_service.query_vectors(query=query, top_k=top_k, paper_ids=paper_ids)

    def search(
        self,
        query: str,
        top_k: int = 8,
        mode: str = "hybrid",  # hybrid | bm25 | vector
        use_reranker: bool = True,
        paper_ids: Optional[Sequence[int]] = None,
        candidate_k: int = 20,
    ) -> Dict[str, Any]:
        """Run full hybrid retrieval pipeline with transparent stage metadata."""
        clean_query = (query or "").strip()
        if not clean_query:
            return {
                "query": "",
                "mode_used": mode,
                "reranked": False,
                "bm25_hits": 0,
                "vector_hits": 0,
                "results": [],
                "warnings": [],
            }

        warnings: List[str] = []
        chunks = get_chunks_for_papers(paper_ids=paper_ids)
        if not chunks:
            return {
                "query": clean_query,
                "mode_used": mode,
                "reranked": False,
                "bm25_hits": 0,
                "vector_hits": 0,
                "results": [],
                "warnings": ["No indexed text chunks are available in the selected scope yet."],
            }

        chunk_lookup: Dict[str, Dict[str, Any]] = {c["vector_id"]: c for c in chunks}

        bm25_results: List[Dict[str, Any]] = []
        vector_results: List[Dict[str, Any]] = []

        if mode in ("hybrid", "bm25"):
            bm25_results = self.bm25_search(
                clean_query, top_k=candidate_k, paper_ids=paper_ids, chunks=chunks
            )

        if mode in ("hybrid", "vector"):
            vector_results = self.vector_search(
                clean_query, top_k=candidate_k, paper_ids=paper_ids
            )
            if not vector_results and self.vector_service.get_vector_count() == 0:
                warnings.append(
                    "Vector index is currently empty. Falling back to BM25 keyword search until papers are indexed."
                )
            elif not vector_results and self.embedding_service.last_error:
                warnings.append(
                    f"Semantic vector search unavailable ({self.embedding_service.last_error}). Using BM25 keyword search."
                )

        # Reciprocal Rank Fusion (k=60)
        rrf_k = 60.0
        merged: Dict[str, Dict[str, Any]] = {}

        for rank, hit in enumerate(bm25_results, start=1):
            vid = hit["vector_id"]
            entry = merged.setdefault(
                vid,
                {
                    **chunk_lookup.get(vid, hit),
                    "bm25_score": 0.0,
                    "bm25_norm": 0.0,
                    "vector_score": 0.0,
                    "rrf_score": 0.0,
                    "rerank_score": None,
                    "sources": [],
                },
            )
            entry["bm25_score"] = hit.get("bm25_score", 0.0)
            entry["bm25_norm"] = hit.get("bm25_norm", 0.0)
            entry["rrf_score"] += 1.0 / (rrf_k + rank)
            if "BM25" not in entry["sources"]:
                entry["sources"].append("BM25")

        for rank, hit in enumerate(vector_results, start=1):
            vid = hit["vector_id"]
            base = chunk_lookup.get(vid, hit)
            entry = merged.setdefault(
                vid,
                {
                    **base,
                    "bm25_score": 0.0,
                    "bm25_norm": 0.0,
                    "vector_score": 0.0,
                    "rrf_score": 0.0,
                    "rerank_score": None,
                    "sources": [],
                },
            )
            entry["vector_score"] = hit.get("vector_score", 0.0)
            entry["rrf_score"] += 1.0 / (rrf_k + rank)
            if "Vector" not in entry["sources"]:
                entry["sources"].append("Vector")

        candidates = sorted(merged.values(), key=lambda x: x["rrf_score"], reverse=True)[:candidate_k]

        # Normalize fused score into 0..1
        max_rrf = max((c["rrf_score"] for c in candidates), default=0.0)
        for c in candidates:
            c["hybrid_score"] = (c["rrf_score"] / max_rrf) if max_rrf > 0 else 0.0

        # Cross-Encoder reranking
        reranked = False
        if use_reranker and candidates:
            passages = [c["content"] for c in candidates]
            rerank_scores = self.embedding_service.rerank(clean_query, passages)
            if rerank_scores and len(rerank_scores) == len(candidates):
                for c, rscore in zip(candidates, rerank_scores):
                    c["rerank_score"] = rscore
                    # Combine cross-encoder probability with hybrid signal for stability
                    c["final_score"] = 0.72 * rscore + 0.28 * c["hybrid_score"]
                candidates.sort(key=lambda x: x["final_score"], reverse=True)
                reranked = True
            else:
                for c in candidates:
                    c["final_score"] = c["hybrid_score"]
                if mode == "hybrid" and self.embedding_service.enable_reranker:
                    warnings.append("Cross-Encoder reranker unavailable; showing fused hybrid ranking.")
        else:
            for c in candidates:
                c["final_score"] = c["hybrid_score"]

        # Effective mode label
        effective_mode = mode
        if mode == "hybrid":
            if bm25_results and vector_results:
                effective_mode = "hybrid"
            elif vector_results:
                effective_mode = "vector"
            elif bm25_results:
                effective_mode = "bm25"

        return {
            "query": clean_query,
            "mode_used": effective_mode,
            "reranked": reranked,
            "bm25_hits": len(bm25_results),
            "vector_hits": len(vector_results),
            "results": candidates[:top_k],
            "warnings": warnings,
        }
