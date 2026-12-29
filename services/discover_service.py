"""Backwards-compatible façade delegating to services.research_discovery."""

from services.research_discovery import (
    download_pdf_from_url,
    search_all_sources,
)


def discover_papers(query: str, source: str = "both", max_results: int = 8):
    src = (source or "both").lower()
    if src == "both":
        chosen = ["OpenAlex", "arXiv", "Crossref", "Semantic Scholar", "PubMed"]
    elif src == "openalex":
        chosen = ["OpenAlex"]
    elif src == "arxiv":
        chosen = ["arXiv"]
    else:
        chosen = None
    out = search_all_sources(query, sources=chosen, per_source_limit=max_results)
    # Normalize summary key for backwards compat
    for r in out.get("results", []):
        r.setdefault("summary", r.get("abstract", ""))
        r.setdefault("source", ", ".join(r.get("sources") or []))
    return {"query": out["query"], "results": out["results"], "errors": list(out.get("errors", {}).values())}


__all__ = ["discover_papers", "download_pdf_from_url"]
