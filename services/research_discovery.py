"""Global multi-source academic research discovery orchestrator with parallel search, caching, deduplication, and merging."""

from __future__ import annotations

import logging
import re
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional, Sequence, Tuple

import requests

from config.settings import get_settings
from services.arxiv_service import search_arxiv
from services.crossref_service import search_crossref
from services.openalex_service import search_openalex
from services.pubmed_service import search_pubmed
from services.semantic_scholar_service import search_semantic_scholar

logger = logging.getLogger("researchpilot.discovery")

ALL_DISCOVERY_SOURCES = [
    "OpenAlex",
    "Crossref",
    "Semantic Scholar",
    "arXiv",
    "PubMed",
]

# Lightweight TTL cache so filter/pagination interactions stay instant
_cache_lock = threading.Lock()
_search_cache: Dict[str, Tuple[float, Dict[str, Any]]] = {}
CACHE_TTL_SECONDS = 300


def _search_core(
    query: str,
    max_results: int = 10,
    timeout: int = 12,
) -> List[Dict[str, Any]]:
    """Optional CORE API integration when CORE_API_KEY is configured."""
    api_key = (get_settings().core_api_key or "").strip()
    if not api_key:
        return []
    try:
        resp = requests.get(
            "https://api.core.ac.uk/v3/search/works",
            params={"q": query, "limit": min(max(1, max_results), 20)},
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=timeout,
        )
        resp.raise_for_status()
        payload = resp.json()
    except Exception as exc:
        logger.warning("CORE API search failed: %s", exc)
        return []

    out: List[Dict[str, Any]] = []
    for item in payload.get("results") or []:
        title = " ".join((item.get("title") or "").split()).strip()
        if not title:
            continue
        authors = [(a.get("name") or "").strip() for a in (item.get("authors") or [])[:10] if a.get("name")]
        pdf_url = (item.get("downloadUrl") or "").strip()
        out.append(
            {
                "title": title,
                "authors": authors,
                "authors_text": ", ".join(authors),
                "year": item.get("yearPublished"),
                "venue": (item.get("publisher") or "").strip(),
                "abstract": " ".join((item.get("abstract") or "").split()).strip(),
                "domain": "Open Access Research",
                "doi": (item.get("doi") or "").strip(),
                "sources": ["CORE"],
                "citations": item.get("citationCount"),
                "is_open_access": bool(pdf_url),
                "url": pdf_url or (item.get("sourceFulltextUrls") or [""])[0],
                "pdf_url": pdf_url,
                "publication_type": "Research Paper",
                "relevance_score": 0.68,
            }
        )
    return out


def google_scholar_search_url(query: str) -> str:
    """Return an official external Google Scholar search link (never scrapes Google Scholar)."""
    encoded = urllib.parse.quote_plus((query or "").strip())
    return f"https://scholar.google.com/scholar?q={encoded}"


def _normalize_title_key(title: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\s]", "", (title or "").lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def _normalize_doi(doi: str) -> str:
    return (
        (doi or "")
        .lower()
        .replace("https://doi.org/", "")
        .replace("http://doi.org/", "")
        .replace("doi:", "")
        .strip()
    )


def _merge_two_records(existing: Dict[str, Any], incoming: Dict[str, Any]) -> Dict[str, Any]:
    """Merge metadata from duplicate papers found across multiple academic databases."""
    merged = dict(existing)

    # Merge source database tags
    srcs = list(existing.get("sources") or [])
    for s in incoming.get("sources") or []:
        if s not in srcs:
            srcs.append(s)
    merged["sources"] = srcs

    # Keep richer abstract, venue, domain, DOI, URL, PDF URL
    if len(incoming.get("abstract") or "") > len(merged.get("abstract") or ""):
        merged["abstract"] = incoming["abstract"]
    if not merged.get("venue") and incoming.get("venue"):
        merged["venue"] = incoming["venue"]
    if (not merged.get("domain") or merged.get("domain") == "General Research") and incoming.get("domain"):
        merged["domain"] = incoming["domain"]
    if not merged.get("doi") and incoming.get("doi"):
        merged["doi"] = incoming["doi"]
    if not merged.get("year") and incoming.get("year"):
        merged["year"] = incoming["year"]
    if not merged.get("authors_text") and incoming.get("authors_text"):
        merged["authors"] = incoming.get("authors") or []
        merged["authors_text"] = incoming["authors_text"]
    if not merged.get("url") and incoming.get("url"):
        merged["url"] = incoming["url"]
    if not merged.get("pdf_url") and incoming.get("pdf_url"):
        merged["pdf_url"] = incoming["pdf_url"]
    merged["is_open_access"] = bool(merged.get("is_open_access")) or bool(incoming.get("is_open_access"))

    # Keep highest reported citation count (never invent or sum)
    c1 = merged.get("citations")
    c2 = incoming.get("citations")
    if c2 is not None and (c1 is None or int(c2) > int(c1)):
        merged["citations"] = int(c2)

    # Slight relevance boost when confirmed across multiple independent databases
    merged["relevance_score"] = min(
        1.0,
        max(float(merged.get("relevance_score") or 0.5), float(incoming.get("relevance_score") or 0.5))
        + 0.06,
    )
    return merged


def _compute_query_relevance(query: str, paper: Dict[str, Any]) -> float:
    """Compute a transparent 0..1 lexical relevance score from query overlap with title & abstract."""
    q_terms = {t for t in re.findall(r"[a-z0-9]{2,}", (query or "").lower()) if t not in {"the", "and", "for", "with", "using", "from", "that", "this"}}
    if not q_terms:
        return 0.5
    title_l = (paper.get("title") or "").lower()
    abs_l = (paper.get("abstract") or "").lower()

    title_hits = sum(1 for t in q_terms if t in title_l)
    abs_hits = sum(1 for t in q_terms if t in abs_l)

    score = (0.65 * (title_hits / len(q_terms))) + (0.30 * (abs_hits / len(q_terms)))
    # Small multi-source confirmation bonus
    if len(paper.get("sources") or []) >= 2:
        score += 0.08
    return round(min(0.99, max(0.15, score)), 3)


def deduplicate_papers(papers: Sequence[Dict[str, Any]], similarity_threshold: float = 0.88) -> List[Dict[str, Any]]:
    """Deduplicate papers by DOI and fuzzy title similarity, merging rich metadata across sources."""
    deduped: List[Dict[str, Any]] = []
    doi_index: Dict[str, int] = {}
    title_keys: List[str] = []

    for p in papers:
        title = (p.get("title") or "").strip()
        if not title:
            continue
        doi_norm = _normalize_doi(p.get("doi") or "")
        tkey = _normalize_title_key(title)

        # 1. Exact DOI match
        if doi_norm and doi_norm in doi_index:
            idx = doi_index[doi_norm]
            deduped[idx] = _merge_two_records(deduped[idx], p)
            continue

        # 2. Exact or fuzzy title match
        match_idx: Optional[int] = None
        for idx, existing_tkey in enumerate(title_keys):
            if tkey == existing_tkey:
                match_idx = idx
                break
            if len(tkey) > 18 and len(existing_tkey) > 18:
                if abs(len(tkey) - len(existing_tkey)) < 25:
                    if SequenceMatcher(None, tkey, existing_tkey).ratio() >= similarity_threshold:
                        match_idx = idx
                        break

        if match_idx is not None:
            deduped[match_idx] = _merge_two_records(deduped[match_idx], p)
            if doi_norm and doi_norm not in doi_index:
                doi_index[doi_norm] = match_idx
            continue

        new_idx = len(deduped)
        deduped.append(dict(p))
        title_keys.append(tkey)
        if doi_norm:
            doi_index[doi_norm] = new_idx

    return deduped


def filter_and_sort_results(
    results: Sequence[Dict[str, Any]],
    year_from: Optional[int] = None,
    year_to: Optional[int] = None,
    domain: str = "All",
    venue_filter: str = "",
    open_access_only: bool = False,
    sort_by: str = "Relevance",
) -> List[Dict[str, Any]]:
    """Apply user-facing filters and sorting cleanly over cached discovery results."""
    filtered: List[Dict[str, Any]] = []
    vf = (venue_filter or "").strip().lower()
    dom = (domain or "All").strip()

    for item in results:
        y = item.get("year")
        if year_from and y is not None and int(y) < int(year_from):
            continue
        if year_to and y is not None and int(y) > int(year_to):
            continue
        if open_access_only and not item.get("is_open_access"):
            continue
        if dom != "All" and (item.get("domain") or "").lower() != dom.lower():
            continue
        if vf and vf not in (item.get("venue") or "").lower():
            continue
        filtered.append(item)

    if sort_by == "Citations":
        filtered.sort(key=lambda x: (x.get("citations") or -1, x.get("relevance_score") or 0.0), reverse=True)
    elif sort_by == "Newest":
        filtered.sort(key=lambda x: (x.get("year") or 0, x.get("relevance_score") or 0.0), reverse=True)
    else:
        filtered.sort(key=lambda x: (x.get("relevance_score") or 0.0, x.get("citations") or 0), reverse=True)
    return filtered


def search_all_sources(
    query: str,
    sources: Optional[Sequence[str]] = None,
    per_source_limit: int = 10,
    year_from: Optional[int] = None,
    year_to: Optional[int] = None,
    open_access_only: bool = False,
    use_cache: bool = True,
) -> Dict[str, Any]:
    """Execute parallel federated search across official academic APIs and merge deduplicated results."""
    clean_q = (query or "").strip()
    if not clean_q:
        return {"query": "", "results": [], "source_counts": {}, "errors": {}, "duplicates_removed": 0, "google_scholar_url": ""}

    selected = list(sources) if sources else list(ALL_DISCOVERY_SOURCES)
    if get_settings().core_api_key and "CORE" not in selected and sources is None:
        selected.append("CORE")

    cache_key = f"{clean_q.lower()}|{','.join(sorted(selected))}|{per_source_limit}|{year_from}|{year_to}|{open_access_only}"
    if use_cache:
        with _cache_lock:
            entry = _search_cache.get(cache_key)
            if entry and (time.monotonic() - entry[0]) < CACHE_TTL_SECONDS:
                return entry[1]

    dispatch = {
        "OpenAlex": lambda: search_openalex(clean_q, per_source_limit, year_from, year_to, open_access_only),
        "Crossref": lambda: search_crossref(clean_q, per_source_limit, year_from, year_to),
        "Semantic Scholar": lambda: search_semantic_scholar(clean_q, per_source_limit, year_from, year_to, open_access_only),
        "arXiv": lambda: search_arxiv(clean_q, per_source_limit, year_from, year_to),
        "PubMed": lambda: search_pubmed(clean_q, per_source_limit, year_from, year_to, open_access_only),
        "CORE": lambda: _search_core(clean_q, per_source_limit),
    }

    raw_results: List[Dict[str, Any]] = []
    source_counts: Dict[str, int] = {}
    errors: Dict[str, str] = {}

    active_sources = [s for s in selected if s in dispatch]
    with ThreadPoolExecutor(max_workers=max(1, len(active_sources))) as executor:
        future_map = {executor.submit(dispatch[s]): s for s in active_sources}
        for future in as_completed(future_map):
            sname = future_map[future]
            try:
                items = future.result(timeout=18)
                source_counts[sname] = len(items)
                raw_results.extend(items)
            except Exception as exc:
                source_counts[sname] = 0
                errors[sname] = f"{sname} unavailable: {str(exc)[:120]}"
                logger.warning("Discovery source %s failed: %s", sname, exc)

    merged = deduplicate_papers(raw_results)
    for item in merged:
        item["relevance_score"] = _compute_query_relevance(clean_q, item)
    merged.sort(key=lambda x: (x.get("relevance_score") or 0.0, x.get("citations") or 0), reverse=True)

    output = {
        "query": clean_q,
        "results": merged,
        "raw_count": len(raw_results),
        "duplicates_removed": max(0, len(raw_results) - len(merged)),
        "source_counts": source_counts,
        "errors": errors,
        "google_scholar_url": google_scholar_search_url(clean_q),
    }

    if use_cache:
        with _cache_lock:
            _search_cache[cache_key] = (time.monotonic(), output)
    return output


def download_pdf_from_url(pdf_url: str, timeout: int = 25) -> Optional[bytes]:
    """Safely download a legally accessible open-access PDF URL into bytes."""
    if not pdf_url or not pdf_url.startswith(("https://", "http://")):
        return None
    try:
        resp = requests.get(
            pdf_url,
            headers={"User-Agent": "ResearchPilot/2.0 (Academic Research Platform)"},
            timeout=timeout,
            stream=True,
        )
        resp.raise_for_status()
        data = resp.content
        if len(data) > 50 * 1024 * 1024:
            return None
        return data
    except Exception as exc:
        logger.warning("PDF download from %s failed: %s", pdf_url, exc)
        return None
