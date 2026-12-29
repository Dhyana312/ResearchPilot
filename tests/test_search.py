"""Embedding, ChromaDB indexing, BM25, vector retrieval, hybrid ranking, and reranking tests."""

from __future__ import annotations

import hashlib
from typing import List, Optional, Sequence

import numpy as np

from services.pdf_service import upload_and_process_pdf
from services.search_service import HybridSearchService
from services.vector_service import VectorService


class DeterministicMockEmbedder:
    """Fast deterministic embedding + reranker for isolated unit tests (zero network downloads)."""

    enable_reranker = True
    last_error: Optional[str] = None

    def _hash_vec(self, text: str, dim: int = 16) -> List[float]:
        vec = np.zeros(dim, dtype=np.float32)
        for tok in text.lower().split():
            h = int(hashlib.md5(tok.encode("utf-8")).hexdigest()[:8], 16)
            vec[h % dim] += 1.0
        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec /= norm
        return vec.tolist()

    def embed_texts(self, texts: Sequence[str], batch_size: int = 32) -> List[List[float]]:
        return [self._hash_vec(t) for t in texts]

    def embed_query(self, query: str) -> List[float]:
        return self._hash_vec(query)

    def rerank(self, query: str, passages: Sequence[str]) -> List[float]:
        q_terms = set(query.lower().split())
        scores: List[float] = []
        for p in passages:
            p_terms = set(p.lower().split())
            overlap = len(q_terms & p_terms) / max(len(q_terms), 1)
            scores.append(float(min(1.0, overlap)))
        return scores


def test_embedding_chromadb_bm25_vector_hybrid_and_rerank(
    isolated_env, medical_pdf_bytes, fraud_pdf_bytes
):
    r1 = upload_and_process_pdf("medical.pdf", medical_pdf_bytes)
    r2 = upload_and_process_pdf("fraud.pdf", fraud_pdf_bytes)
    assert r1.success and r2.success

    mock_emb = DeterministicMockEmbedder()
    vec_svc = VectorService(
        persist_dir=str(isolated_env["vector_dir"]),
        embedding_service=mock_emb,  # type: ignore[arg-type]
        collection_name="test_chunks",
    )

    idx1 = vec_svc.index_paper_chunks(r1.paper_id)
    idx2 = vec_svc.index_paper_chunks(r2.paper_id)
    assert idx1["success"] and idx1["indexed"] >= 1
    assert idx2["success"] and idx2["indexed"] >= 1

    sync = vec_svc.check_sync_status()
    assert sync["in_sync"] is True

    search_svc = HybridSearchService(
        vector_service=vec_svc,
        embedding_service=mock_emb,  # type: ignore[arg-type]
    )

    # BM25 retrieval
    bm25_hits = search_svc.bm25_search("ChestX-ray14 Vision Transformer", top_k=5)
    assert len(bm25_hits) >= 1
    assert bm25_hits[0]["paper_id"] == r1.paper_id

    # Vector retrieval
    vec_hits = search_svc.vector_search("XGBoost credit card fraud", top_k=5)
    assert len(vec_hits) >= 1

    # Full hybrid pipeline + Cross-Encoder reranking
    hyb = search_svc.search(
        "medical image classification ChestX-ray14",
        top_k=5,
        mode="hybrid",
        use_reranker=True,
    )
    assert hyb["mode_used"] == "hybrid"
    assert hyb["reranked"] is True
    assert len(hyb["results"]) >= 1
    assert hyb["results"][0]["paper_id"] == r1.paper_id
    assert hyb["results"][0]["page_number"] >= 1
    assert hyb["results"][0]["rerank_score"] is not None
