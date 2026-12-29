"""Crossref API client for verified DOI, venue, citation count, and bibliographic metadata."""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List

import requests

from config.settings import get_settings

logger = logging.getLogger("researchpilot.discovery.crossref")

CROSSREF_WORKS_URL = "https://api.crossref.org/works"


def _strip_jats_xml(raw: str) -> str:
    if not raw:
        return ""
    text = re.sub(r"<[^>]+>", " ", raw)
    return re.sub(r"\s+", " ", text).strip()


def _extract_year(item: Dict[str, Any]) -> int | None:
    for key in ("published-print", "published-online", "issued", "created"):
        part = (item.get(key) or {}).get("date-parts")
        if isinstance(part, list) and part and isinstance(part[0], list) and part[0]:
            try:
                y = int(part[0][0])
                if 1900 <= y <= 2035:
                    return y
            except (TypeError, ValueError):
                continue
    return None


def search_crossref(
    query: str,
    max_results: int = 12,
    year_from: int | None = None,
    year_to: int | None = None,
    timeout: int = 12,
) -> List[Dict[str, Any]]:
    """Query Crossref Works API politely and return normalized academic paper dictionaries."""
    q = (query or "").strip()
    if not q:
        return []

    mailto = get_settings().crossref_mailto
    params: Dict[str, Any] = {
        "query": q,
        "rows": min(max(1, int(max_results)), 25),
        "sort": "relevance",
        "mailto": mailto,
    }
    filters: List[str] = []
    if year_from:
        filters.append(f"from-pub-date:{int(year_from)}")
    if year_to:
        filters.append(f"until-pub-date:{int(year_to)}")
    if filters:
        params["filter"] = ",".join(filters)

    try:
        resp = requests.get(
            CROSSREF_WORKS_URL,
            params=params,
            headers={"User-Agent": f"ResearchPilot/2.0 (mailto:{mailto})"},
            timeout=timeout,
        )
        resp.raise_for_status()
        payload = resp.json()
    except Exception as exc:
        logger.warning("Crossref search failed: %s", exc)
        return []

    items = (payload.get("message") or {}).get("items") or []
    results: List[Dict[str, Any]] = []
    for item in items:
        titles = item.get("title") or []
        title = " ".join((titles[0] if titles else "").split()).strip()
        if not title:
            continue

        authors: List[str] = []
        for a in (item.get("author") or [])[:10]:
            given = (a.get("given") or "").strip()
            family = (a.get("family") or "").strip()
            full = " ".join(p for p in (given, family) if p)
            if full:
                authors.append(full)

        containers = item.get("container-title") or []
        venue = (containers[0] if containers else "").strip()
        doi = (item.get("DOI") or "").strip()
        url = (item.get("URL") or (f"https://doi.org/{doi}" if doi else "")).strip()
        abstract = _strip_jats_xml(item.get("abstract") or "")
        year = _extract_year(item)
        subjects = item.get("subject") or []
        domain = (subjects[0] if subjects else "General Research").strip()
        pub_type = (item.get("type") or "journal-article").replace("-", " ").title()

        # Detect open-access PDF link if legally exposed in link metadata
        pdf_url = ""
        is_oa = False
        for lnk in item.get("link") or []:
            ctype = (lnk.get("content-type") or "").lower()
            href = (lnk.get("URL") or "").strip()
            if "pdf" in ctype and href:
                pdf_url = href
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
                "domain": domain,
                "doi": doi,
                "sources": ["Crossref"],
                "citations": item.get("is-referenced-by-count"),
                "is_open_access": is_oa,
                "url": url,
                "pdf_url": pdf_url,
                "publication_type": pub_type,
                "relevance_score": float(item.get("score") or 0.65),
            }
        )
    return results
