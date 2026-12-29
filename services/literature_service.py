"""Structured literature review generator grounded strictly in selected uploaded papers."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Sequence

from sqlalchemy import select
from sqlalchemy.orm import joinedload

from database.connection import get_db
from database.models import LiteratureReview, Paper
from database.repositories import log_activity
from services.analysis_service import AnalysisService
from services.llm_service import LLMService
from utils.helpers import NOT_STATED, format_authors_citation, safe_json_dumps

logger = logging.getLogger("researchpilot.literature")


def _build_verified_reference(paper_info: Dict[str, Any], index: int) -> Dict[str, Any]:
    """Build a strictly factual reference record from actual stored paper metadata."""
    authors = paper_info.get("authors") or "Unknown Author(s)"
    year = paper_info.get("year") or "n.d."
    title = paper_info.get("title") or "Untitled Paper"
    venue = paper_info.get("venue") or ""
    doi = paper_info.get("doi") or ""

    parts = [f"[{index}] {authors} ({year}). \"{title}.\""]
    if venue:
        parts.append(venue + ".")
    if doi:
        parts.append(f"DOI: {doi}")
    else:
        parts.append(f"Source file: {paper_info.get('file_name', 'Uploaded PDF')}")

    return {
        "index": index,
        "paper_id": paper_info["id"],
        "inline_cite": f"[{index}] {format_authors_citation(authors)} ({year})",
        "formatted": " ".join(parts),
        "title": title,
        "authors": authors,
        "year": str(year),
        "doi": doi,
    }


class LiteratureReviewService:
    """Generates complete academic literature reviews strictly citing real selected papers."""

    def __init__(
        self,
        analysis_service: Optional[AnalysisService] = None,
        llm_service: Optional[LLMService] = None,
    ) -> None:
        self.llm_service = llm_service or LLMService()
        self.analysis_service = analysis_service or AnalysisService(llm_service=self.llm_service)

    def _build_extractive_sections(
        self,
        topic: str,
        papers: List[Dict[str, Any]],
        references: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        cite_map = {r["paper_id"]: f"[{r['index']}]" for r in references}
        domains = sorted({p["domain"] for p in papers if p["domain"]})
        all_algos = sorted({a for p in papers for a in p["algorithms_used"]})
        all_ds = sorted({d for p in papers for d in p["datasets_used"]})

        intro = (
            f"This literature review synthesizes **{len(papers)} selected academic studies**"
            + (f" focusing on **{topic}**" if topic else "")
            + f", spanning primary domain(s): {', '.join(domains) if domains else 'General Research'}. "
            "Every claim, methodological detail, and bibliographic reference below is strictly grounded in the "
            "uploaded papers available inside ResearchPilot."
        )

        background_lines = []
        for p in papers:
            c = cite_map[p["id"]]
            obj = p["research_objectives"] if p["research_objectives"] != NOT_STATED else p["problem_statement"]
            background_lines.append(f"- **{p['title']} {c}**: {obj}")

        method_lines = []
        for p in papers:
            c = cite_map[p["id"]]
            algs = ", ".join(p["algorithms_used"]) if p["algorithms_used"] else NOT_STATED
            ds = ", ".join(p["datasets_used"]) if p["datasets_used"] else NOT_STATED
            method_lines.append(
                f"- **{p['title']} {c}**: {p['research_methodology']} "
                f"(Algorithms: {algs}; Datasets: {ds})"
            )

        comp_lines = [
            f"Across the reviewed corpus, **{len(all_algos)}** distinct algorithm(s)/model(s) "
            f"({', '.join(all_algos[:12]) if all_algos else 'none explicitly detected'}) and **{len(all_ds)}** "
            f"dataset(s) ({', '.join(all_ds[:10]) if all_ds else 'none explicitly detected'}) are reported."
        ]
        for p in papers:
            c = cite_map[p["id"]]
            comp_lines.append(
                f"- {c} **{p['title']}** ({p['year']}): Metrics/Results — {p['results_and_metrics']}"
            )

        findings_lines = [f"- **{p['title']} {cite_map[p['id']]}**: {p['main_findings']}" for p in papers]
        lim_lines = [f"- **{p['title']} {cite_map[p['id']]}**: {p['limitations']}" for p in papers]
        gap_lines = []
        for p in papers:
            c = cite_map[p["id"]]
            if p["future_directions"] != NOT_STATED:
                gap_lines.append(f"- Open direction highlighted by {c}: {p['future_directions']}")
        if not gap_lines:
            gap_lines.append(
                "- Standardized cross-paper benchmarking and explicit reporting of limitations remain needed across the selected corpus."
            )

        conclusion = (
            f"Overall, the reviewed {len(papers)} studies contribute complementary perspectives "
            f"across {', '.join(domains) if domains else 'their target tasks'}. "
            "Future work should directly address the reported limitations and evaluate proposed methods on shared benchmark datasets."
        )

        ref_text = "\n".join(r["formatted"] for r in references)

        return [
            {"heading": "1. Introduction", "content": intro},
            {"heading": "2. Research Background", "content": "\n".join(background_lines)},
            {"heading": "3. Existing Methodologies", "content": "\n".join(method_lines)},
            {"heading": "4. Comparison of Previous Studies", "content": "\n".join(comp_lines)},
            {"heading": "5. Common Findings", "content": "\n".join(findings_lines)},
            {"heading": "6. Research Limitations", "content": "\n".join(lim_lines)},
            {"heading": "7. Identified Research Gaps", "content": "\n".join(gap_lines)},
            {"heading": "8. Conclusion", "content": conclusion},
            {"heading": "9. References", "content": ref_text},
        ]

    def generate_review(
        self,
        paper_ids: Sequence[int],
        title: Optional[str] = None,
        topic: str = "",
        use_llm: bool = True,
    ) -> Dict[str, Any]:
        """Generate and persist a structured literature review strictly from selected papers."""
        unique_ids = list(dict.fromkeys(int(pid) for pid in paper_ids))
        if len(unique_ids) < 1:
            return {"success": False, "error": "Select at least one paper to generate a literature review."}

        # Ensure analyses exist
        for pid in unique_ids:
            with get_db() as session:
                p = session.scalar(select(Paper).options(joinedload(Paper.analysis)).where(Paper.id == pid))
                if not p:
                    return {"success": False, "error": f"Paper #{pid} not found."}
                has_an = p.analysis is not None
            if not has_an:
                self.analysis_service.analyze_paper(pid, use_llm=use_llm)

        paper_infos: List[Dict[str, Any]] = []
        with get_db() as session:
            for pid in unique_ids:
                p = session.scalar(select(Paper).options(joinedload(Paper.analysis)).where(Paper.id == pid))
                if not p:
                    continue
                an = p.analysis
                paper_infos.append(
                    {
                        "id": p.id,
                        "title": p.title,
                        "authors": p.authors_text or "Unknown Author(s)",
                        "year": str(p.publication_year) if p.publication_year else "n.d.",
                        "doi": p.doi or "",
                        "venue": p.journal_or_venue or "",
                        "file_name": p.file_name,
                        "domain": p.domain or "General Research",
                        "research_objectives": an.research_objectives if an else NOT_STATED,
                        "problem_statement": an.problem_statement if an else NOT_STATED,
                        "research_methodology": an.research_methodology if an else NOT_STATED,
                        "algorithms_used": an.algorithms_used if an else [],
                        "datasets_used": an.datasets_used if an else [],
                        "main_findings": an.main_findings if an else NOT_STATED,
                        "results_and_metrics": an.results_and_metrics if an else NOT_STATED,
                        "research_contributions": an.research_contributions if an else NOT_STATED,
                        "limitations": an.limitations if an else NOT_STATED,
                        "future_directions": an.future_directions if an else NOT_STATED,
                    }
                )

        references = [_build_verified_reference(p, idx) for idx, p in enumerate(paper_infos, start=1)]
        extractive_sections = self._build_extractive_sections(topic, paper_infos, references)
        generation_method = "extractive_synthesis"
        final_markdown = ""

        if use_llm and self.llm_service.is_available:
            corpus_digest = "\n\n".join(
                f"[{idx}] Title: {p['title']}\n"
                f"Authors: {p['authors']} | Year: {p['year']} | DOI: {p['doi'] or 'N/A'}\n"
                f"Domain: {p['domain']}\n"
                f"Objectives: {p['research_objectives']}\n"
                f"Problem Statement: {p['problem_statement']}\n"
                f"Methodology: {p['research_methodology']}\n"
                f"Algorithms: {', '.join(p['algorithms_used']) or NOT_STATED}\n"
                f"Datasets: {', '.join(p['datasets_used']) or NOT_STATED}\n"
                f"Main Findings: {p['main_findings']}\n"
                f"Results & Metrics: {p['results_and_metrics']}\n"
                f"Contributions: {p['research_contributions']}\n"
                f"Limitations: {p['limitations']}\n"
                f"Future Work: {p['future_directions']}"
                for idx, p in enumerate(paper_infos, start=1)
            )
            prompt = f"""Write a formal, publication-quality academic literature review using ONLY the papers provided below.
Topic Focus: {topic or 'Synthesis of Selected Research Papers'}

Required Markdown level-2 headings (##):
## 1. Introduction
## 2. Research Background
## 3. Existing Methodologies
## 4. Comparison of Previous Studies
## 5. Common Findings
## 6. Research Limitations
## 7. Identified Research Gaps
## 8. Conclusion

STRICT RULES:
- Cite papers using [1], [2], ... matching the exact indices below.
- Do NOT invent any papers, authors, DOIs, journals, or metrics.
- Do NOT write a References section; the system appends verified References automatically.

Papers:
{corpus_digest}
"""
            resp = self.llm_service.generate(
                prompt=prompt,
                system_prompt="You are a senior academic researcher writing a rigorous, strictly evidence-cited literature review.",
                temperature=0.25,
                max_tokens=3000,
            )
            if resp.success and resp.text:
                refs_block = "\n\n## 9. References\n" + "\n".join(r["formatted"] for r in references)
                final_markdown = resp.text.strip() + refs_block
                generation_method = f"llm ({resp.provider}:{resp.model})" + (" [failover]" if resp.failover_used else "")

        if not final_markdown:
            final_markdown = "\n\n".join(f"## {s['heading']}\n\n{s['content']}" for s in extractive_sections)

        review_title = (title or "").strip() or (
            f"Literature Review: {topic}" if topic else f"Literature Review ({len(paper_infos)} Studies)"
        )

        from database.repositories import get_active_user_id

        with get_db() as session:
            rev = LiteratureReview(
                user_id=get_active_user_id(),
                title=review_title[:340],
                topic=topic.strip()[:290],
                paper_ids_json=safe_json_dumps(unique_ids),
                content_markdown=final_markdown,
                sections_json=safe_json_dumps(extractive_sections),
                references_json=safe_json_dumps(references),
                generation_method=generation_method,
            )
            session.add(rev)
            session.flush()
            review_id = rev.id
            log_activity(
                session,
                "review_generated",
                f"Generated literature review: {review_title[:90]}",
                description=f"{len(unique_ids)} papers • {generation_method}",
            )

        return {
            "success": True,
            "review_id": review_id,
            "title": review_title,
            "topic": topic,
            "paper_ids": unique_ids,
            "content_markdown": final_markdown,
            "sections": extractive_sections,
            "references": references,
            "generation_method": generation_method,
        }
