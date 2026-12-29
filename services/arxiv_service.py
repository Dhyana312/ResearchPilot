"""arXiv Atom API client for open-access preprints in CS, AI, Physics, Math, and Q-Bio."""

from __future__ import annotations

import logging
import xml.etree.ElementTree as ET
from typing import Any, Dict, List

import requests

logger = logging.getLogger("researchpilot.discovery.arxiv")

ARXIV_API_URL = "https://export.arxiv.org/api/query"

ARXIV_CATEGORY_MAP = {
    "cs.AI": "Artificial Intelligence",
    "cs.LG": "Machine Learning",
    "cs.CL": "Natural Language Processing",
    "cs.CV": "Computer Vision",
    "cs.CR": "Cybersecurity",
    "cs.IR": "Information Retrieval",
    "cs.NE": "Neural & Evolutionary Computing",
    "cs.RO": "Robotics",
    "stat.ML": "Machine Learning",
    "q-bio": "Biomedical & Life Sciences",
}


def search_arxiv(
    query: str,
    max_results: int = 12,
    year_from: int | None = None,
    year_to: int | None = None,
    timeout: int = 14,
) -> List[Dict[str, Any]]:
    """Query the public arXiv Atom API and return normalized preprint metadata."""
    q = (query or "").strip()
    if not q:
        return []

    params: Dict[str, Any] = {
        "search_query": f"all:{q}",
        "start": 0,
        "max_results": min(max(1, int(max_results)), 25),
        "sortBy": "relevance",
        "sortOrder": "descending",
    }

    try:
        resp = requests.get(
            ARXIV_API_URL,
            params=params,
            headers={"User-Agent": "ResearchPilot/2.0 (Academic Research Platform)"},
            timeout=timeout,
        )
        resp.raise_for_status()
        root = ET.fromstring(resp.content)
    except Exception as exc:
        logger.warning("arXiv search failed: %s", exc)
        return []

    ns = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
    results: List[Dict[str, Any]] = []
    for entry in root.findall("atom:entry", ns):
        title = " ".join((entry.findtext("atom:title", "", ns) or "").split()).strip()
        if not title:
            continue
        abstract = " ".join((entry.findtext("atom:summary", "", ns) or "").split()).strip()
        published = (entry.findtext("atom:published", "", ns) or "")[:4]
        year = int(published) if published.isdigit() else None
        if year_from and year and year < int(year_from):
            continue
        if year_to and year and year > int(year_to):
            continue

        link = (entry.findtext("atom:id", "", ns) or "").strip()
        authors = [
            " ".join((a.findtext("atom:name", "", ns) or "").split()).strip()
            for a in entry.findall("atom:author", ns)
        ]
        authors = [a for a in authors if a][:10]

        pdf_url = ""
        for ln in entry.findall("atom:link", ns):
            if ln.attrib.get("title") == "pdf":
                pdf_url = (ln.attrib.get("href") or "").strip()
                break
        if not pdf_url and "/abs/" in link:
            pdf_url = link.replace("/abs/", "/pdf/") + ".pdf"

        doi = (entry.findtext("arxiv:doi", "", ns) or "").strip()
        primary_cat = entry.find("arxiv:primary_category", ns)
        cat_term = primary_cat.attrib.get("term", "") if primary_cat is not None else ""
        domain = ARXIV_CATEGORY_MAP.get(cat_term, cat_term or "Preprint Research")

        results.append(
            {
                "title": title,
                "authors": authors,
                "authors_text": ", ".join(authors),
                "year": year,
                "venue": "arXiv Preprint",
                "abstract": abstract,
                "domain": domain,
                "doi": doi,
                "sources": ["arXiv"],
                "citations": None,
                "is_open_access": True,
                "url": link,
                "pdf_url": pdf_url,
                "publication_type": "Preprint",
                "relevance_score": 0.72,
            }
        )
    return results
