"""OpenAlex API client for peer-reviewed scholarly metadata and open-access links."""

from __future__ import annotations

import logging
from typing import Any, Dict, List

import requests

logger = logging.getLogger("researchpilot.discovery.openalex")

OPENALEX_WORKS_URL = "https://api.openalex.org/works"


def _reconstruct_abstract(inverted_index: Any) -> str:
    if not isinstance(inverted_index, dict) or not inverted_index:
        return ""
    max_pos = max((pos for positions in inverted_index.values() for pos in positions), default=-1)
    if max_pos < 0:
        return ""
    limit = min(max_pos, 320)
    words = [""] * (limit + 1)
    for word, positions in inverted_index.items():
        for pos in positions:
            if 0 <= pos <= limit:
                words[pos] = word
    return " ".join(w for w in words if w).strip()


def search_openalex(
    query: str,
    max_results: int = 12,
    year_from: int | None = None,
    year_to: int | None = None,
    open_access_only: bool = False,
    timeout: int = 12,
) -> List[Dict[str, Any]]:
    """Query OpenAlex Works API and return normalized academic paper dictionaries."""
    q = (query or "").strip()
    if not q:
        return []

    filters: List[str] = []
    if year_from:
        filters.append(f"from_publication_date:{int(year_from)}-01-01")
    if year_to:
        filters.append(f"to_publication_date:{int(year_to)}-12-31")
    if open_access_only:
        filters.append("open_access.is_oa:true")

    params: Dict[str, Any] = {
        "search": q,
        "per-page": min(max(1, int(max_results)), 25),
        "sort": "relevance_score:desc",
    }
    if filters:
        params["filter"] = ",".join(filters)

    try:
        resp = requests.get(
            OPENALEX_WORKS_URL,
            params=params,
            headers={"User-Agent": "ResearchPilot/2.0 (Academic Research Platform)"},
            timeout=timeout,
        )
        resp.raise_for_status()
        payload = resp.json()
    except Exception as exc:
        logger.warning("OpenAlex search failed: %s", exc)
        return []

    results: List[Dict[str, Any]] = []
    for work in payload.get("results") or []:
        title = " ".join((work.get("title") or "").split()).strip()
        if not title:
            continue
        authors = [
            (a.get("author") or {}).get("display_name", "").strip()
            for a in (work.get("authorships") or [])[:10]
            if (a.get("author") or {}).get("display_name")
        ]
        year = work.get("publication_year")
        doi = (work.get("doi") or "").replace("https://doi.org/", "").replace("http://doi.org/", "").strip()

        primary_loc = work.get("primary_location") or {}
        source_info = primary_loc.get("source") or {}
        venue = (source_info.get("display_name") or "").strip()
        landing = (primary_loc.get("landing_page_url") or work.get("id") or "").strip()
        oa_info = work.get("open_access") or {}
        is_oa = bool(oa_info.get("is_oa")) or bool(primary_loc.get("is_oa"))
        pdf_url = (primary_loc.get("pdf_url") or oa_info.get("oa_url") or "").strip()
        if pdf_url and not pdf_url.lower().endswith(".pdf") and "pdf" not in pdf_url.lower():
            # Keep as external link rather than claiming direct PDF if landing page
            if not landing:
                landing = pdf_url
            pdf_url = ""

        concepts = [
            (c.get("display_name") or "").strip()
            for c in (work.get("concepts") or [])[:3]
            if c.get("display_name")
        ]
        domain = concepts[0] if concepts else "General Research"
        pub_type = (work.get("type") or "article").replace("-", " ").title()
        abstract = _reconstruct_abstract(work.get("abstract_inverted_index"))

        results.append(
            {
                "title": title,
                "authors": authors,
                "authors_text": ", ".join(authors),
                "year": int(year) if isinstance(year, int) else None,
                "venue": venue,
                "abstract": abstract,
                "domain": domain,
                "doi": doi,
                "sources": ["OpenAlex"],
                "citations": work.get("cited_by_count"),
                "is_open_access": is_oa,
                "url": landing or (f"https://doi.org/{doi}" if doi else ""),
                "pdf_url": pdf_url,
                "publication_type": pub_type,
                "relevance_score": float(work.get("relevance_score") or 0.7),
            }
        )
    return results
