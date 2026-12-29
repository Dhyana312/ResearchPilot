"""Semantic Scholar Graph API client with graceful rate-limit handling."""

from __future__ import annotations

import logging
from typing import Any, Dict, List

import requests

from config.settings import get_settings

logger = logging.getLogger("researchpilot.discovery.s2")

S2_SEARCH_URL = "https://api.semanticscholar.org/graph/v1/paper/search"
S2_FIELDS = "title,authors,year,venue,abstract,externalIds,citationCount,isOpenAccess,openAccessPdf,url,fieldsOfStudy,publicationTypes"


def search_semantic_scholar(
    query: str,
    max_results: int = 12,
    year_from: int | None = None,
    year_to: int | None = None,
    open_access_only: bool = False,
    timeout: int = 12,
) -> List[Dict[str, Any]]:
    """Query Semantic Scholar Graph API and handle HTTP 429 rate limits gracefully."""
    q = (query or "").strip()
    if not q:
        return []

    params: Dict[str, Any] = {
        "query": q,
        "limit": min(max(1, int(max_results)), 25),
        "fields": S2_FIELDS,
    }
    if year_from or year_to:
        yf = str(int(year_from)) if year_from else ""
        yt = str(int(year_to)) if year_to else ""
        params["year"] = f"{yf}-{yt}"
    if open_access_only:
        params["openAccessPdf"] = ""

    headers = {"User-Agent": "ResearchPilot/2.0 (Academic Research Platform)"}
    api_key = (get_settings().semantic_scholar_api_key or "").strip()
    if api_key:
        headers["x-api-key"] = api_key

    try:
        resp = requests.get(S2_SEARCH_URL, params=params, headers=headers, timeout=timeout)
        if resp.status_code == 429:
            logger.info("Semantic Scholar public rate limit reached (HTTP 429); skipping gracefully.")
            return []
        resp.raise_for_status()
        payload = resp.json()
    except Exception as exc:
        logger.warning("Semantic Scholar search failed: %s", exc)
        return []

    results: List[Dict[str, Any]] = []
    for item in payload.get("data") or []:
        title = " ".join((item.get("title") or "").split()).strip()
        if not title:
            continue
        authors = [
            (a.get("name") or "").strip()
            for a in (item.get("authors") or [])[:10]
            if a.get("name")
        ]
        ext_ids = item.get("externalIds") or {}
        doi = (ext_ids.get("DOI") or "").strip()
        oa_pdf = item.get("openAccessPdf") or {}
        pdf_url = (oa_pdf.get("url") or "").strip()
        fields = item.get("fieldsOfStudy") or []
        domain = (fields[0] if fields else "General Research").strip()
        pub_types = item.get("publicationTypes") or []
        pub_type = (pub_types[0] if pub_types else "Research Paper").strip()
        year = item.get("year")

        results.append(
            {
                "title": title,
                "authors": authors,
                "authors_text": ", ".join(authors),
                "year": int(year) if isinstance(year, int) else None,
                "venue": (item.get("venue") or "").strip(),
                "abstract": " ".join((item.get("abstract") or "").split()).strip(),
                "domain": domain,
                "doi": doi,
                "sources": ["Semantic Scholar"],
                "citations": item.get("citationCount"),
                "is_open_access": bool(item.get("isOpenAccess")) or bool(pdf_url),
                "url": (item.get("url") or (f"https://doi.org/{doi}" if doi else "")).strip(),
                "pdf_url": pdf_url,
                "publication_type": pub_type,
                "relevance_score": 0.78,
            }
        )
    return results
