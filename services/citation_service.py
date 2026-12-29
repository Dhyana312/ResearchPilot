"""Citation formatting utilities producing strictly factual APA, IEEE, and BibTeX references."""

from __future__ import annotations

import re
from typing import Any, Dict, Sequence


def _normalize_authors_list(authors: Sequence[str] | str | None) -> list[str]:
    if not authors:
        return []
    if isinstance(authors, str):
        return [a.strip() for a in re.split(r"[,;]| and ", authors) if a.strip()]
    return [str(a).strip() for a in authors if str(a).strip()]


def format_apa_citation(paper: Dict[str, Any]) -> str:
    """Format a strictly factual APA-style citation from stored/API metadata."""
    authors = _normalize_authors_list(paper.get("authors") or paper.get("authors_text"))
    if not authors:
        auth_str = "Unknown Author(s)"
    elif len(authors) > 6:
        auth_str = ", ".join(authors[:6]) + ", et al."
    else:
        auth_str = ", ".join(authors)

    year = str(paper.get("year") or paper.get("publication_year") or "n.d.")
    title = (paper.get("title") or "Untitled Paper").strip().rstrip(".")
    venue = (paper.get("venue") or paper.get("journal_or_venue") or "").strip()
    doi = (paper.get("doi") or "").strip()
    url = (paper.get("url") or paper.get("external_url") or "").strip()

    parts = [f"{auth_str} ({year}). {title}."]
    if venue:
        parts.append(f"*{venue}*.")
    if doi:
        parts.append(f"https://doi.org/{doi}")
    elif url:
        parts.append(url)
    return " ".join(parts)


def format_ieee_citation(paper: Dict[str, Any], index: int = 1) -> str:
    """Format a strictly factual IEEE-style numbered citation."""
    authors = _normalize_authors_list(paper.get("authors") or paper.get("authors_text"))
    if not authors:
        auth_str = "Unknown Author(s)"
    elif len(authors) > 3:
        auth_str = f"{authors[0]} et al."
    else:
        auth_str = ", ".join(authors)

    title = (paper.get("title") or "Untitled Paper").strip().rstrip(".")
    venue = (paper.get("venue") or paper.get("journal_or_venue") or "").strip()
    year = str(paper.get("year") or paper.get("publication_year") or "n.d.")
    doi = (paper.get("doi") or "").strip()

    parts = [f'[{index}] {auth_str}, "{title},"']
    if venue:
        parts.append(f"*{venue}*,")
    parts.append(f"{year}.")
    if doi:
        parts.append(f"doi: {doi}.")
    return " ".join(parts)


def format_bibtex_citation(paper: Dict[str, Any]) -> str:
    """Generate a clean BibTeX entry strictly from available metadata."""
    authors = _normalize_authors_list(paper.get("authors") or paper.get("authors_text"))
    first_surname = re.sub(r"[^a-zA-Z0-9]", "", authors[0].split()[-1]).lower() if authors else "paper"
    year = str(paper.get("year") or paper.get("publication_year") or "nd")
    title = (paper.get("title") or "Untitled Paper").strip()
    key = f"{first_surname}{year}" + re.sub(r"[^a-zA-Z0-9]", "", title.split()[0]).lower()
    venue = (paper.get("venue") or paper.get("journal_or_venue") or "").strip()
    doi = (paper.get("doi") or "").strip()
    url = (paper.get("url") or paper.get("external_url") or "").strip()

    lines = [
        f"@article{{{key},",
        f"  title = {{{title}}},",
    ]
    if authors:
        lines.append(f"  author = {{{' and '.join(authors)}}},")
    if year != "nd":
        lines.append(f"  year = {{{year}}},")
    if venue:
        lines.append(f"  journal = {{{venue}}},")
    if doi:
        lines.append(f"  doi = {{{doi}}},")
    if url:
        lines.append(f"  url = {{{url}}},")
    lines.append("}")
    return "\n".join(lines)
