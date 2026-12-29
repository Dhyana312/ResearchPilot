"""PubMed / Europe PMC REST API client for biomedical and clinical research papers."""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List

import requests

logger = logging.getLogger("researchpilot.discovery.pubmed")

EUROPE_PMC_URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"


def search_pubmed(
    query: str,
    max_results: int = 12,
    year_from: int | None = None,
    year_to: int | None = None,
    open_access_only: bool = False,
    timeout: int = 12,
) -> List[Dict[str, Any]]:
    """Query Europe PMC (indexing PubMed & PMC open access) and return normalized paper dicts."""
    q = (query or "").strip()
    if not q:
        return []

    query_expr = q
    if year_from or year_to:
        yf = int(year_from) if year_from else 1900
        yt = int(year_to) if year_to else 2035
        query_expr = f"({q}) AND (PUB_YEAR:[{yf} TO {yt}])"
    if open_access_only:
        query_expr = f"({query_expr}) AND OPEN_ACCESS:y"

    params: Dict[str, Any] = {
        "query": query_expr,
        "format": "json",
        "pageSize": min(max(1, int(max_results)), 25),
        "resultType": "core",
    }

    try:
        resp = requests.get(
            EUROPE_PMC_URL,
            params=params,
            headers={"User-Agent": "ResearchPilot/2.0 (Academic Research Platform)"},
            timeout=timeout,
        )
        resp.raise_for_status()
        payload = resp.json()
    except Exception as exc:
        logger.warning("PubMed/Europe PMC search failed: %s", exc)
        return []

    items = ((payload.get("resultList") or {}).get("result")) or []
    results: List[Dict[str, Any]] = []
    for item in items:
        title = re.sub(r"<[^>]+>", "", (item.get("title") or "")).strip().rstrip(".")
        if not title:
            continue

        author_str = (item.get("authorString") or "").strip()
        authors = [a.strip() for a in author_str.split(",") if a.strip()][:10]
        year_raw = item.get("pubYear")
        year = int(year_raw) if str(year_raw).isdigit() else None
        doi = (item.get("doi") or "").strip()
        pmid = (item.get("pmid") or "").strip()
        pmcid = (item.get("pmcid") or "").strip()
        venue = (item.get("journalTitle") or "").strip()
        abstract = re.sub(r"<[^>]+>", "", (item.get("abstractText") or "")).strip()
        is_oa = str(item.get("isOpenAccess", "N")).upper() == "Y"

        # Prefer PubMed link or DOI link
        if doi:
            url = f"https://doi.org/{doi}"
        elif pmid:
            url = f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
        elif pmcid:
            url = f"https://europepmc.org/article/PMC/{pmcid}"
        else:
            url = ""

        # Check legally available open-access full text PDF link
        pdf_url = ""
        for ft in ((item.get("fullTextUrlList") or {}).get("fullTextUrl")) or []:
            if (ft.get("documentStyle") or "").lower() == "pdf" and (ft.get("availabilityCode") or "").upper() in ("OA", "F"):
                pdf_url = (ft.get("url") or "").strip()
                is_oa = True
                break

        results.append(
            {
                "title": title,
                "authors": authors,
                "authors_text": ", ".join(authors),
                "year": year,
                "venue": venue,
                "abstract": abstract,
                "domain": "Biomedical & Healthcare",
                "doi": doi,
                "sources": ["PubMed"],
                "citations": item.get("citedByCount"),
                "is_open_access": is_oa,
                "url": url,
                "pdf_url": pdf_url,
                "publication_type": (item.get("pubType") or "Journal Article").strip().title(),
                "relevance_score": 0.74,
            }
        )
    return results
