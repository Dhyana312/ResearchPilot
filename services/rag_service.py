"""Evidence-based RAG Research Assistant with grounded citations and page references."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Sequence

from database.connection import get_db
from database.repositories import log_activity
from services.llm_service import LLMService
from services.search_service import HybridSearchService
from utils.helpers import truncate_text

logger = logging.getLogger("researchpilot.rag")


class RAGService:
    """Retrieves relevant chunks across uploaded papers and produces cited answers."""

    def __init__(
        self,
        search_service: Optional[HybridSearchService] = None,
        llm_service: Optional[LLMService] = None,
    ) -> None:
        self.search_service = search_service or HybridSearchService()
        self.llm_service = llm_service or LLMService()

    def _build_citations(self, chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        citations: List[Dict[str, Any]] = []
        for idx, ch in enumerate(chunks, start=1):
            citations.append(
                {
                    "source_number": idx,
                    "paper_id": ch["paper_id"],
                    "paper_title": ch.get("paper_title", f"Paper #{ch['paper_id']}"),
                    "authors_text": ch.get("authors_text", ""),
                    "publication_year": ch.get("publication_year"),
                    "file_name": ch.get("file_name", ""),
                    "external_url": ch.get("external_url", ""),
                    "doi": ch.get("doi", ""),
                    "source_type": ch.get("source_type", "uploaded_pdf"),
                    "page_number": ch.get("page_number", 1),
                    "section_name": ch.get("section_name", "Body"),
                    "score": round(float(ch.get("final_score", 0.0)), 4),
                    "sources": ch.get("sources", []),
                    "excerpt": truncate_text(ch.get("content", ""), max_chars=360),
                    "full_content": ch.get("content", ""),
                }
            )
        return citations

    def _format_context(self, citations: List[Dict[str, Any]]) -> str:
        blocks: List[str] = []
        for cit in citations:
            header = (
                f"[Source {cit['source_number']}] Paper: {cit['paper_title']} "
                f"| Page: {cit['page_number']} | Section: {cit['section_name']}"
            )
            blocks.append(f"{header}\n{cit['full_content']}")
        return "\n\n---\n\n".join(blocks)

    def _extractive_fallback_answer(
        self,
        question: str,
        citations: List[Dict[str, Any]],
        llm_error: Optional[str] = None,
    ) -> str:
        header = (
            "### Evidence Retrieved from Uploaded Papers\n"
            "> **Note:** Cloud LLM generation is currently unavailable"
            + (f" ({llm_error}). " if llm_error else ". ")
            + "Below are the most relevant evidence passages retrieved directly from your documents.\n\n"
        )
        bullets = []
        for cit in citations[:5]:
            bullets.append(
                f"- **[Source {cit['source_number']}] {cit['paper_title']} (p. {cit['page_number']}, {cit['section_name']})**: "
                f"{cit['excerpt']}"
            )
        return header + "\n".join(bullets)

    def ask(
        self,
        question: str,
        paper_ids: Optional[Sequence[int]] = None,
        top_k: int = 6,
        use_reranker: bool = True,
    ) -> Dict[str, Any]:
        """Answer a research question strictly grounded in retrieved document chunks."""
        clean_q = (question or "").strip()
        if not clean_q:
            return {
                "success": False,
                "answer": "Please enter a research question.",
                "citations": [],
                "method": "none",
                "warnings": [],
            }

        search_out = self.search_service.search(
            query=clean_q,
            top_k=top_k,
            mode="hybrid",
            use_reranker=use_reranker,
            paper_ids=paper_ids,
        )
        hits = search_out.get("results", [])
        warnings = list(search_out.get("warnings", []))

        if not hits:
            return {
                "success": True,
                "answer": (
                    "I could not find sufficient evidence in the selected uploaded papers to answer this question. "
                    "Try uploading relevant papers, broadening your paper selection, or rephrasing your query."
                ),
                "citations": [],
                "method": "no_evidence",
                "warnings": warnings,
                "search_mode": search_out.get("mode_used", "hybrid"),
                "reranked": search_out.get("reranked", False),
            }

        citations = self._build_citations(hits)
        context_str = self._format_context(citations)

        method = "extractive_evidence"
        answer = ""
        provider_used = "none"
        model_used = ""
        failover_used = False
        latency_ms = 0

        if self.llm_service.is_available:
            system_prompt = (
                "You are ResearchPilot, an academic RAG research assistant. "
                "Answer the user's question using ONLY the provided numbered source passages. "
                "Cite every factual claim inline using [Source X] matching the exact source numbers provided. "
                "Never invent citations, papers, authors, page numbers, or findings. "
                "If the sources do not contain enough evidence to fully answer the question, explicitly state what is missing."
            )
            prompt = f"""Question: {clean_q}

Retrieved Source Passages:
{context_str}

Write a clear, structured, evidence-based academic answer with inline [Source N] citations and exact page references where helpful.
"""
            resp = self.llm_service.generate(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=0.15,
                max_tokens=1500,
            )
            if resp.success and resp.text:
                answer = resp.text
                provider_used = resp.provider
                model_used = resp.model
                failover_used = resp.failover_used
                latency_ms = resp.latency_ms
                method = f"rag_llm ({resp.provider})" + (" [failover]" if resp.failover_used else "")
                if resp.failover_used and resp.fallback_from:
                    warnings.append(
                        f"Automatic failover used: switched from {resp.fallback_from.title()} to {resp.provider.title()} ({resp.model})."
                    )
            else:
                warnings.append(resp.error or "LLM generation failed; showing retrieved evidence passages.")
                answer = self._extractive_fallback_answer(clean_q, citations, llm_error=resp.error)
        else:
            warnings.append(
                "No LLM API key is configured. Add GEMINI_API_KEY or GROQ_API_KEY in Settings to synthesize natural-language answers."
            )
            answer = self._extractive_fallback_answer(clean_q, citations)

        with get_db() as session:
            log_activity(
                session,
                "rag_question",
                f"Asked: {clean_q[:100]}",
                description=f"{len(citations)} source passages retrieved • {method}",
            )

        return {
            "success": True,
            "question": clean_q,
            "answer": answer,
            "citations": citations,
            "method": method,
            "provider_used": provider_used,
            "model_used": model_used,
            "failover_used": failover_used,
            "latency_ms": latency_ms,
            "search_mode": search_out.get("mode_used", "hybrid"),
            "reranked": search_out.get("reranked", False),
            "warnings": warnings,
        }
