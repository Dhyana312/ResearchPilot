"""Multi-paper structured comparison service."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Sequence

from sqlalchemy import select
from sqlalchemy.orm import joinedload

from database.connection import get_db
from database.models import Paper, PaperComparison
from database.repositories import log_activity
from services.analysis_service import AnalysisService
from services.llm_service import LLMService
from utils.helpers import NOT_STATED, safe_json_dumps

logger = logging.getLogger("researchpilot.comparison")

COMPARISON_DIMENSIONS = [
    ("research_objectives", "Research Objectives"),
    ("problem_statement", "Problem Statement"),
    ("research_methodology", "Methodology"),
    ("algorithms_used", "Algorithms / Models"),
    ("datasets_used", "Datasets"),
    ("results_and_metrics", "Evaluation Metrics & Results"),
    ("experimental_setup", "Experimental Setup"),
    ("research_contributions", "Key Contributions"),
    ("limitations", "Limitations"),
    ("future_directions", "Future Scope"),
]


class ComparisonService:
    """Builds and persists multi-paper comparison tables, similarities, differences, and AI insights."""

    def __init__(
        self,
        analysis_service: Optional[AnalysisService] = None,
        llm_service: Optional[LLMService] = None,
    ) -> None:
        self.llm_service = llm_service or LLMService()
        self.analysis_service = analysis_service or AnalysisService(llm_service=self.llm_service)

    def compare_papers(
        self,
        paper_ids: Sequence[int],
        title: Optional[str] = None,
        use_llm: bool = True,
    ) -> Dict[str, Any]:
        """Compare 2+ papers across 10 structured dimensions and save the report."""
        unique_ids = list(dict.fromkeys(int(pid) for pid in paper_ids))
        if len(unique_ids) < 2:
            return {"success": False, "error": "Please select at least two papers to compare."}

        # Ensure every selected paper has an analysis record
        for pid in unique_ids:
            with get_db() as session:
                p = session.scalar(
                    select(Paper).options(joinedload(Paper.analysis)).where(Paper.id == pid)
                )
                if not p:
                    return {"success": False, "error": f"Paper #{pid} was not found."}
                has_analysis = p.analysis is not None
            if not has_analysis:
                self.analysis_service.analyze_paper(pid, use_llm=use_llm)

        paper_snapshots: List[Dict[str, Any]] = []
        with get_db() as session:
            for pid in unique_ids:
                p = session.scalar(
                    select(Paper).options(joinedload(Paper.analysis)).where(Paper.id == pid)
                )
                if not p:
                    continue
                an = p.analysis
                paper_snapshots.append(
                    {
                        "id": p.id,
                        "title": p.title,
                        "short_label": f"[P{p.id}] {p.title[:48]}{'...' if len(p.title) > 48 else ''}",
                        "authors": p.authors_text or NOT_STATED,
                        "year": str(p.publication_year) if p.publication_year else NOT_STATED,
                        "domain": p.domain or "General Research",
                        "research_objectives": an.research_objectives if an else NOT_STATED,
                        "problem_statement": an.problem_statement if an else NOT_STATED,
                        "research_methodology": an.research_methodology if an else NOT_STATED,
                        "algorithms_used": an.algorithms_used if an else [],
                        "datasets_used": an.datasets_used if an else [],
                        "results_and_metrics": an.results_and_metrics if an else NOT_STATED,
                        "experimental_setup": an.experimental_setup if an else NOT_STATED,
                        "research_contributions": an.research_contributions if an else NOT_STATED,
                        "limitations": an.limitations if an else NOT_STATED,
                        "future_directions": an.future_directions if an else NOT_STATED,
                    }
                )

        # Build table rows
        table_rows: List[Dict[str, Any]] = []
        for field_key, label in COMPARISON_DIMENSIONS:
            row: Dict[str, Any] = {"Dimension": label}
            for snap in paper_snapshots:
                val = snap.get(field_key, NOT_STATED)
                if isinstance(val, list):
                    row[snap["short_label"]] = ", ".join(val) if val else NOT_STATED
                else:
                    row[snap["short_label"]] = str(val or NOT_STATED)
            table_rows.append(row)

        # Deterministic similarities and differences
        similarities: List[str] = []
        differences: List[str] = []

        algo_sets = [set(s["algorithms_used"]) for s in paper_snapshots]
        shared_algos = sorted(set.intersection(*algo_sets)) if algo_sets else []
        if shared_algos:
            similarities.append(f"Shared algorithms/models across all selected papers: {', '.join(shared_algos)}.")
        all_algos = set.union(*algo_sets) if algo_sets else set()
        unique_algos = sorted(all_algos - set(shared_algos))
        if unique_algos:
            differences.append(f"Distinct algorithms/models appearing in specific studies: {', '.join(unique_algos[:12])}.")

        ds_sets = [set(s["datasets_used"]) for s in paper_snapshots]
        shared_ds = sorted(set.intersection(*ds_sets)) if ds_sets else []
        if shared_ds:
            similarities.append(f"Common datasets used across all papers: {', '.join(shared_ds)}.")
        all_ds = set.union(*ds_sets) if ds_sets else set()
        unique_ds = sorted(all_ds - set(shared_ds))
        if unique_ds:
            differences.append(f"Datasets unique to subsets of papers: {', '.join(unique_ds[:12])}.")

        domains = list({s["domain"] for s in paper_snapshots if s["domain"]})
        if len(domains) == 1:
            similarities.append(f"All selected papers fall within the same primary domain: {domains[0]}.")
        else:
            differences.append(f"Papers span multiple research domains: {', '.join(domains)}.")

        if not similarities:
            similarities.append("No identical algorithm, dataset, or domain overlap detected automatically; inspect the table for conceptual parallels.")
        if not differences:
            differences.append("Selected papers share highly overlapping extracted metadata; review methodology and findings rows for nuanced differences.")

        # Optional LLM comparative insights
        ai_insights = ""
        provider_used = "none"
        model_used = ""
        failover_used = False
        if use_llm and self.llm_service.is_available:
            digest = "\n\n".join(
                f"Paper {i+1}: {s['title']} ({s['year']})\n"
                f"- Domain: {s['domain']}\n"
                f"- Objectives: {s['research_objectives']}\n"
                f"- Methodology: {s['research_methodology']}\n"
                f"- Algorithms: {', '.join(s['algorithms_used']) or NOT_STATED}\n"
                f"- Datasets: {', '.join(s['datasets_used']) or NOT_STATED}\n"
                f"- Results/Metrics: {s['results_and_metrics']}\n"
                f"- Limitations: {s['limitations']}"
                for i, s in enumerate(paper_snapshots)
            )
            prompt = f"""Compare these {len(paper_snapshots)} academic research papers strictly based on the extracted evidence below.
Provide:
1. Key Strengths & Trade-offs
2. Methodological Similarities & Differences
3. Dataset & Evaluation Comparability
4. Synthesis Recommendation (which study suits which scenario)

Do not invent metrics or facts not shown below.

{digest}
"""
            resp = self.llm_service.generate(
                prompt=prompt,
                system_prompt="You are a senior academic reviewer writing objective comparative analyses.",
                temperature=0.2,
                max_tokens=1500,
            )
            if resp.success:
                ai_insights = resp.text
                provider_used = resp.provider
                model_used = resp.model
                failover_used = resp.failover_used

        if not ai_insights:
            ai_insights = (
                "### Automated Structural Synthesis\n"
                "Cloud LLM insights are not configured, so this synthesis summarizes verified extracted attributes:\n\n"
                + "\n".join(f"- **Similarity:** {s}" for s in similarities)
                + "\n"
                + "\n".join(f"- **Difference:** {d}" for d in differences)
            )

        comp_title = (title or "").strip() or (
            "Comparison: " + " vs ".join(s["title"][:28] for s in paper_snapshots[:3])
            + ("..." if len(paper_snapshots) > 3 else "")
        )

        from database.repositories import get_active_user_id

        with get_db() as session:
            record = PaperComparison(
                user_id=get_active_user_id(),
                title=comp_title[:290],
                paper_ids_json=safe_json_dumps(unique_ids),
                comparison_table_json=safe_json_dumps(table_rows),
                similarities_json=safe_json_dumps(similarities),
                differences_json=safe_json_dumps(differences),
                ai_insights=ai_insights,
            )
            session.add(record)
            session.flush()
            comp_id = record.id
            log_activity(
                session,
                "comparison_created",
                f"Compared {len(unique_ids)} papers",
                description=comp_title,
            )

        return {
            "success": True,
            "comparison_id": comp_id,
            "title": comp_title,
            "paper_ids": unique_ids,
            "papers": paper_snapshots,
            "comparison_table": table_rows,
            "similarities": similarities,
            "differences": differences,
            "ai_insights": ai_insights,
            "provider_used": provider_used,
            "model_used": model_used,
            "failover_used": failover_used,
        }
