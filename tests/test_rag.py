"""RAG retrieval, citation grounding, and scoped notebook query tests."""

from __future__ import annotations

from services.pdf_service import upload_and_process_pdf
from services.rag_service import RAGService
from services.search_service import HybridSearchService
from services.vector_service import VectorService
from tests.test_search import DeterministicMockEmbedder


def test_rag_retrieval_citations_and_no_evidence(
    isolated_env, medical_pdf_bytes, fraud_pdf_bytes
):
    r1 = upload_and_process_pdf("medical.pdf", medical_pdf_bytes)
    r2 = upload_and_process_pdf("fraud.pdf", fraud_pdf_bytes)
    assert r1.success and r2.success

    mock_emb = DeterministicMockEmbedder()
    vec_svc = VectorService(
        persist_dir=str(isolated_env["vector_dir"]),
        embedding_service=mock_emb,  # type: ignore[arg-type]
        collection_name="test_rag_chunks",
    )
    vec_svc.index_paper_chunks(r1.paper_id)
    vec_svc.index_paper_chunks(r2.paper_id)

    search_svc = HybridSearchService(
        vector_service=vec_svc,
        embedding_service=mock_emb,  # type: ignore[arg-type]
    )
    rag = RAGService(search_service=search_svc)

    # Scoped strictly to fraud paper
    out = rag.ask(
        "What datasets and accuracy metrics are reported for fraud detection?",
        paper_ids=[r2.paper_id],
        top_k=4,
    )
    assert out["success"] is True
    assert len(out["citations"]) >= 1
    assert all(c["paper_id"] == r2.paper_id for c in out["citations"])
    assert out["citations"][0]["page_number"] >= 1
    assert "[Source 1]" in out["answer"]

    # Empty scope should explicitly report no evidence
    empty = rag.ask("Explain quantum teleportation", paper_ids=[])
    assert empty["success"] is True
    assert empty["citations"] == []
    assert "could not find sufficient evidence" in empty["answer"].lower()

    missing = rag.ask("Explain quantum teleportation", paper_ids=[999999])
    assert missing["citations"] == []
    assert "could not find sufficient evidence" in missing["answer"].lower()
