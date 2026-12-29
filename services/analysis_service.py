"""Structured research paper analysis and multi-format summarization service."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field
from sqlalchemy import select

from database.connection import get_db
from database.models import Paper, PaperAnalysis
from database.repositories import log_activity
from services.llm_service import LLMService
from services.nlp_service import build_extractive_analysis
from utils.helpers import (
    NOT_STATED,
    dedupe_preserve_order,
    extract_json_from_llm,
    safe_json_dumps,
)

logger = logging.getLogger("researchpilot.analysis")

SUMMARY_FORMATS = {
    "short": "Short Summary",
    "detailed": "Detailed Summary",
    "technical": "Technical Summary",
    "methodology": "Methodology Summary",
    "findings": "Findings & Contributions",
    "limitations": "Limitations Summary",
}


class PaperAnalysisSchema(BaseModel):
    """Strict Pydantic schema enforcing all 15 required research analysis fields."""

    research_title: str = Field(default=NOT_STATED)
    authors: str = Field(default=NOT_STATED)
    publication_year: str = Field(default=NOT_STATED)
    research_domain: str = Field(default=NOT_STATED)
    research_objectives: str = Field(default=NOT_STATED)
    problem_statement: str = Field(default=NOT_STATED)
    research_methodology: str = Field(default=NOT_STATED)
    algorithms_used: List[str] = Field(default_factory=list)
    datasets_used: List[str] = Field(default_factory=list)
    experimental_setup: str = Field(default=NOT_STATED)
    main_findings: str = Field(default=NOT_STATED)
    results_and_metrics: str = Field(default=NOT_STATED)
    research_contributions: str = Field(default=NOT_STATED)
    limitations: str = Field(default=NOT_STATED)
    future_directions: str = Field(default=NOT_STATED)
    keywords: List[str] = Field(default_factory=list)


def _clean_field(value: Any) -> str:
    if value is None:
        return NOT_STATED
    s = str(value).strip()
    if not s or s.lower() in {"none", "null", "n/a", "unknown", "not mentioned"}:
        return NOT_STATED
    return s


def _clean_list(value: Any) -> List[str]:
    if isinstance(value, list):
        items = [str(v).strip() for v in value if str(v).strip()]
        return dedupe_preserve_order(
            [x for x in items if x.lower() not in {"none", "null", "n/a", "unknown", NOT_STATED.lower()}]
        )
    if isinstance(value, str) and value.strip() and value.strip() != NOT_STATED:
        return dedupe_preserve_order([p.strip() for p in value.split(",") if p.strip()])
    return []


class AnalysisService:
    """Runs structured 15-field analysis and multi-format summarization with LLM + NLP fallback."""

    def __init__(self, llm_service: Optional[LLMService] = None) -> None:
        self.llm_service = llm_service or LLMService()

    def _run_llm_extraction(self, paper_title: str, authors: str, pub_year: Optional[int], text: str) -> Optional[PaperAnalysisSchema]:
        if not self.llm_service.is_available:
            return None

        excerpt = (text or "")[:18000]
        system_prompt = (
            "You are a precise academic research extraction engine. "
            "Extract ONLY information explicitly present in the provided paper text. "
            f'If any field is missing or unclear, write EXACTLY: "{NOT_STATED}". '
            "Never fabricate authors, metrics, datasets, algorithms, or findings. "
            "Respond strictly with valid JSON matching the requested schema."
        )
        user_prompt = f"""Analyze this research paper and return ONLY a JSON object with these exact keys:
{{
  "research_title": "string",
  "authors": "string",
  "publication_year": "string",
  "research_domain": "string",
  "research_objectives": "string",
  "problem_statement": "string",
  "research_methodology": "string",
  "algorithms_used": ["string"],
  "datasets_used": ["string"],
  "experimental_setup": "string",
  "main_findings": "string",
  "results_and_metrics": "string",
  "research_contributions": "string",
  "limitations": "string",
  "future_directions": "string",
  "keywords": ["string"]
}}

Known metadata:
Title: {paper_title}
Authors: {authors or NOT_STATED}
Year: {pub_year or NOT_STATED}

Paper text excerpt:
{excerpt}
"""
        resp = self.llm_service.generate(
            prompt=user_prompt,
            system_prompt=system_prompt,
            temperature=0.1,
            max_tokens=2200,
            json_mode=True,
        )
        if not resp.success:
            logger.warning("LLM extraction unavailable/failed: %s", resp.error)
            return None

        parsed = extract_json_from_llm(resp.text)
        if not isinstance(parsed, dict):
            logger.warning("LLM extraction returned invalid JSON; falling back to NLP.")
            return None

        normalized = {
            "research_title": _clean_field(parsed.get("research_title") or paper_title),
            "authors": _clean_field(parsed.get("authors") or authors),
            "publication_year": _clean_field(parsed.get("publication_year") or (str(pub_year) if pub_year else None)),
            "research_domain": _clean_field(parsed.get("research_domain")),
            "research_objectives": _clean_field(parsed.get("research_objectives")),
            "problem_statement": _clean_field(parsed.get("problem_statement")),
            "research_methodology": _clean_field(parsed.get("research_methodology")),
            "algorithms_used": _clean_list(parsed.get("algorithms_used")),
            "datasets_used": _clean_list(parsed.get("datasets_used")),
            "experimental_setup": _clean_field(parsed.get("experimental_setup")),
            "main_findings": _clean_field(parsed.get("main_findings")),
            "results_and_metrics": _clean_field(parsed.get("results_and_metrics")),
            "research_contributions": _clean_field(parsed.get("research_contributions")),
            "limitations": _clean_field(parsed.get("limitations")),
            "future_directions": _clean_field(parsed.get("future_directions")),
            "keywords": _clean_list(parsed.get("keywords")),
        }
        try:
            return PaperAnalysisSchema.model_validate(normalized)
        except Exception as exc:
            logger.warning("Pydantic validation failed for LLM output: %s", exc)
            return None

    def analyze_paper(self, paper_id: int, use_llm: bool = True) -> Dict[str, Any]:
        """Extract structured 15-field analysis and save to SQLite PaperAnalysis."""
        with get_db() as session:
            paper = session.get(Paper, paper_id)
            if not paper:
                return {"success": False, "error": f"Paper #{paper_id} not found."}
            if not paper.cleaned_text or len(paper.cleaned_text.strip()) < 40:
                return {
                    "success": False,
                    "error": "Paper has insufficient extracted text to analyze. Retry PDF extraction or run OCR.",
                }

            title = paper.title
            authors = paper.authors_text
            pub_year = paper.publication_year
            text = paper.cleaned_text
            abstract = paper.abstract

        # Always compute reliable grounded NLP baseline
        nlp_data = build_extractive_analysis(
            title=title,
            authors=authors,
            publication_year=pub_year,
            text=text,
            abstract=abstract,
        )

        extraction_method = "nlp_fallback"
        final_schema: Optional[PaperAnalysisSchema] = None

        if use_llm and self.llm_service.is_available:
            llm_schema = self._run_llm_extraction(title, authors, pub_year, text)
            if llm_schema is not None:
                # Merge NLP algorithms/datasets if LLM missed obvious ones while preserving LLM text
                merged_dict = llm_schema.model_dump()
                if not merged_dict["algorithms_used"] and nlp_data["algorithms_used"]:
                    merged_dict["algorithms_used"] = nlp_data["algorithms_used"]
                if not merged_dict["datasets_used"] and nlp_data["datasets_used"]:
                    merged_dict["datasets_used"] = nlp_data["datasets_used"]
                if not merged_dict["keywords"] and nlp_data["keywords"]:
                    merged_dict["keywords"] = nlp_data["keywords"]
                if merged_dict["research_domain"] == NOT_STATED and nlp_data["research_domain"]:
                    merged_dict["research_domain"] = nlp_data["research_domain"]
                final_schema = PaperAnalysisSchema.model_validate(merged_dict)
                extraction_method = "hybrid_llm"

        if final_schema is None:
            final_schema = PaperAnalysisSchema(
                research_title=nlp_data["research_title"],
                authors=nlp_data["authors"],
                publication_year=nlp_data["publication_year"],
                research_domain=nlp_data["research_domain"],
                research_objectives=nlp_data["research_objectives"],
                problem_statement=nlp_data["problem_statement"],
                research_methodology=nlp_data["research_methodology"],
                algorithms_used=nlp_data["algorithms_used"],
                datasets_used=nlp_data["datasets_used"],
                experimental_setup=nlp_data["experimental_setup"],
                main_findings=nlp_data["main_findings"],
                results_and_metrics=nlp_data["results_and_metrics"],
                research_contributions=nlp_data["research_contributions"],
                limitations=nlp_data["limitations"],
                future_directions=nlp_data["future_directions"],
                keywords=nlp_data["keywords"],
            )

        with get_db() as session:
            paper = session.get(Paper, paper_id)
            if not paper:
                return {"success": False, "error": "Paper removed during analysis."}

            existing = session.scalar(select(PaperAnalysis).where(PaperAnalysis.paper_id == paper_id))
            if existing is None:
                existing = PaperAnalysis(paper_id=paper_id)
                session.add(existing)

            existing.research_title = final_schema.research_title
            existing.authors = final_schema.authors
            existing.publication_year = final_schema.publication_year
            existing.research_domain = final_schema.research_domain
            existing.research_objectives = final_schema.research_objectives
            existing.problem_statement = final_schema.problem_statement
            existing.research_methodology = final_schema.research_methodology
            existing.algorithms_used_json = safe_json_dumps(final_schema.algorithms_used)
            existing.datasets_used_json = safe_json_dumps(final_schema.datasets_used)
            existing.experimental_setup = final_schema.experimental_setup
            existing.main_findings = final_schema.main_findings
            existing.results_and_metrics = final_schema.results_and_metrics
            existing.research_contributions = final_schema.research_contributions
            existing.limitations = final_schema.limitations
            existing.future_directions = final_schema.future_directions

            existing.summary_short = nlp_data["summary_short"]
            existing.summary_detailed = nlp_data["summary_detailed"]
            existing.summary_technical = nlp_data["summary_technical"]
            existing.summary_methodology = nlp_data["summary_methodology"]
            existing.summary_findings = nlp_data["summary_findings"]
            existing.summary_limitations = nlp_data["summary_limitations"]

            existing.extraction_method = extraction_method
            existing.raw_analysis_json = safe_json_dumps(final_schema.model_dump())

            # Keep paper metadata synchronized
            if final_schema.research_domain and final_schema.research_domain != NOT_STATED:
                paper.domain = final_schema.research_domain[:190]
            if final_schema.keywords:
                paper.keywords_json = safe_json_dumps(final_schema.keywords)
            paper.is_analyzed = True

            log_activity(
                session,
                "paper_analyzed",
                f"Analyzed paper: {paper.title[:100]}",
                description=f"Method: {extraction_method} • {len(final_schema.algorithms_used)} algorithms • {len(final_schema.datasets_used)} datasets",
                paper_id=paper_id,
            )

        return {
            "success": True,
            "extraction_method": extraction_method,
            "analysis": final_schema.model_dump(),
        }

    def generate_summary(
        self,
        paper_id: int,
        summary_format: str = "short",
        use_llm: bool = True,
    ) -> Dict[str, Any]:
        """Generate and cache a summary in one of the 6 supported academic formats."""
        fmt = summary_format.lower().strip()
        if fmt not in SUMMARY_FORMATS:
            return {"success": False, "error": f"Unsupported summary format: {summary_format}"}

        with get_db() as session:
            paper = session.get(Paper, paper_id)
            if not paper:
                return {"success": False, "error": f"Paper #{paper_id} not found."}
            if not paper.cleaned_text or len(paper.cleaned_text.strip()) < 40:
                return {"success": False, "error": "Paper has insufficient extracted text to summarize."}
            title = paper.title
            text = paper.cleaned_text
            abstract = paper.abstract
            authors = paper.authors_text
            pub_year = paper.publication_year

        instructions_map = {
            "short": "Write a crisp 1-paragraph executive academic summary (100-150 words).",
            "detailed": "Write a comprehensive multi-section structured summary covering background, problem, methodology, experiments, results, contributions, and limitations.",
            "technical": "Write a technical summary focused on architecture, algorithms, mathematical or algorithmic mechanisms, datasets, hyperparameters, and evaluation metrics.",
            "methodology": "Summarize strictly the research methodology, workflow, model design, data preprocessing, and experimental protocol.",
            "findings": "Summarize strictly the experimental findings, quantitative results, comparisons, and primary research contributions.",
            "limitations": "Summarize strictly the reported limitations, failure modes, assumptions, constraints, and future research directions.",
        }

        method_used = "extractive_nlp"
        summary_text = ""
        provider_used = "none"
        model_used = ""
        failover_used = False
        latency_ms = 0

        if use_llm and self.llm_service.is_available:
            prompt = f"""Paper Title: {title}
Authors: {authors or NOT_STATED}
Year: {pub_year or NOT_STATED}

Task: {instructions_map[fmt]}

Rules:
- Base every claim strictly on the provided text.
- If a requested detail is absent, explicitly write "{NOT_STATED}".
- Do not fabricate citations, numbers, or benchmarks.
- Use clean Markdown headings and bullet points where appropriate.

Paper Text:
{text[:18000]}
"""
            resp = self.llm_service.generate(
                prompt=prompt,
                system_prompt="You are an expert academic research summarizer producing accurate, evidence-grounded reports.",
                temperature=0.2,
                max_tokens=1600,
            )
            if resp.success and resp.text:
                summary_text = resp.text
                provider_used = resp.provider
                model_used = resp.model
                failover_used = resp.failover_used
                latency_ms = resp.latency_ms
                method_used = f"llm ({resp.provider}:{resp.model})" + (" [failover]" if resp.failover_used else "")

        if not summary_text:
            nlp_data = build_extractive_analysis(
                title=title,
                authors=authors,
                publication_year=pub_year,
                text=text,
                abstract=abstract,
            )
            summary_text = nlp_data.get(f"summary_{fmt}", nlp_data["summary_short"])
            method_used = "extractive_nlp"

        # Cache into PaperAnalysis row
        with get_db() as session:
            analysis = session.scalar(select(PaperAnalysis).where(PaperAnalysis.paper_id == paper_id))
            if analysis is None:
                analysis = PaperAnalysis(paper_id=paper_id)
                session.add(analysis)
            setattr(analysis, f"summary_{fmt}", summary_text)
            log_activity(
                session,
                "summary_generated",
                f"Generated {SUMMARY_FORMATS[fmt]}: {title[:80]}",
                description=f"Method: {method_used}",
                paper_id=paper_id,
            )

        return {
            "success": True,
            "format": fmt,
            "format_label": SUMMARY_FORMATS[fmt],
            "method_used": method_used,
            "provider_used": provider_used,
            "model_used": model_used,
            "failover_used": failover_used,
            "latency_ms": latency_ms,
            "summary": summary_text,
        }
