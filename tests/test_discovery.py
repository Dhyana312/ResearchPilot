"""Mocked tests for multi-source academic discovery, deduplication, filtering, saving, and citations."""

from __future__ import annotations

from unittest.mock import patch

from database.repositories import (
    create_notebook,
    get_notebook_paper_ids,
    get_paper_by_id,
    get_publication_trends,
    list_papers,
    save_discovered_paper,
    update_notebook,
)
from services.analysis_service import AnalysisService
from services.citation_service import (
    format_apa_citation,
    format_bibtex_citation,
    format_ieee_citation,
)
from services.research_discovery import (
    deduplicate_papers,
    filter_and_sort_results,
    google_scholar_search_url,
    search_all_sources,
)


SAMPLE_OPENALEX = [
    {
        "title": "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks",
        "authors": ["Patrick Lewis", "Ethan Perez"],
        "authors_text": "Patrick Lewis, Ethan Perez",
        "year": 2020,
        "venue": "NeurIPS",
        "abstract": "We explore a general-purpose fine-tuning recipe for retrieval-augmented generation models.",
        "domain": "Natural Language Processing",
        "doi": "10.48550/arXiv.2005.11401",
        "sources": ["OpenAlex"],
        "citations": 5200,
        "is_open_access": True,
        "url": "https://arxiv.org/abs/2005.11401",
        "pdf_url": "https://arxiv.org/pdf/2005.11401.pdf",
        "publication_type": "Conference Paper",
        "relevance_score": 0.9,
    }
]

SAMPLE_CROSSREF = [
    {
        "title": "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks",
        "authors": ["Patrick Lewis", "Ethan Perez"],
        "authors_text": "Patrick Lewis, Ethan Perez",
        "year": 2020,
        "venue": "Advances in Neural Information Processing Systems",
        "abstract": "",
        "domain": "Computer Science",
        "doi": "10.48550/arXiv.2005.11401",
        "sources": ["Crossref"],
        "citations": 5400,
        "is_open_access": False,
        "url": "https://doi.org/10.48550/arXiv.2005.11401",
        "pdf_url": "",
        "publication_type": "Proceedings Article",
        "relevance_score": 0.8,
    }
]

SAMPLE_ARXIV = [
    {
        "title": "Retrieval Augmented Generation for Knowledge Intensive NLP Tasks",
        "authors": ["Patrick Lewis"],
        "authors_text": "Patrick Lewis",
        "year": 2020,
        "venue": "arXiv Preprint",
        "abstract": "Extended abstract covering DPR and BART retriever-generator architecture for RAG.",
        "domain": "Natural Language Processing",
        "doi": "",
        "sources": ["arXiv"],
        "citations": None,
        "is_open_access": True,
        "url": "https://arxiv.org/abs/2005.11401",
        "pdf_url": "https://arxiv.org/pdf/2005.11401.pdf",
        "publication_type": "Preprint",
        "relevance_score": 0.85,
    }
]

SAMPLE_PUBMED = [
    {
        "title": "Clinical Retrieval-Augmented Generation for Medical QA",
        "authors": ["Jane Doe", "John Smith"],
        "authors_text": "Jane Doe, John Smith",
        "year": 2024,
        "venue": "Journal of Biomedical Informatics",
        "abstract": "Evaluating RAG with PubMed corpus on MedQA benchmarks using transformer models.",
        "domain": "Biomedical & Healthcare",
        "doi": "10.1016/j.jbi.2024.100001",
        "sources": ["PubMed"],
        "citations": 42,
        "is_open_access": True,
        "url": "https://doi.org/10.1016/j.jbi.2024.100001",
        "pdf_url": "",
        "publication_type": "Journal Article",
        "relevance_score": 0.78,
    }
]


def test_deduplication_and_merging_by_doi_and_fuzzy_title():
    merged = deduplicate_papers(SAMPLE_OPENALEX + SAMPLE_CROSSREF + SAMPLE_ARXIV + SAMPLE_PUBMED)
    assert len(merged) == 2

    rag_item = next(p for p in merged if "Knowledge" in p["title"])
    assert set(rag_item["sources"]) == {"OpenAlex", "Crossref", "arXiv"}
    assert rag_item["citations"] == 5400  # Highest reported count preserved
    assert rag_item["is_open_access"] is True
    assert rag_item["pdf_url"].endswith(".pdf")


def test_parallel_search_orchestrator_and_filters():
    with (
        patch("services.research_discovery.search_openalex", return_value=SAMPLE_OPENALEX),
        patch("services.research_discovery.search_crossref", return_value=SAMPLE_CROSSREF),
        patch("services.research_discovery.search_semantic_scholar", return_value=[]),
        patch("services.research_discovery.search_arxiv", return_value=SAMPLE_ARXIV),
        patch("services.research_discovery.search_pubmed", return_value=SAMPLE_PUBMED),
    ):
        out = search_all_sources("Retrieval Augmented Generation", use_cache=False)

    assert len(out["results"]) == 2
    assert out["duplicates_removed"] == 2
    assert "scholar.google.com" in out["google_scholar_url"]
    assert "scholar.google.com" in google_scholar_search_url("RAG")

    # Filtering & sorting
    med_only = filter_and_sort_results(out["results"], year_from=2023, domain="Biomedical & Healthcare")
    assert len(med_only) == 1
    assert med_only[0]["doi"] == "10.1016/j.jbi.2024.100001"

    by_cit = filter_and_sort_results(out["results"], sort_by="Citations")
    assert by_cit[0]["citations"] == 5400

    by_new = filter_and_sort_results(out["results"], sort_by="Newest")
    assert by_new[0]["year"] == 2024


def test_save_discovered_paper_notebook_edit_and_analysis(isolated_env):
    nb = create_notebook("RAG Study", "Initial description", "#2E52A8")
    assert update_notebook(nb.id, "RAG Research Studio", "Updated scope", "#6355D8") is True

    saved = save_discovered_paper(SAMPLE_PUBMED[0], notebook_id=nb.id)
    assert saved["success"] is True
    assert saved["already_existed"] is False
    assert saved["linked_notebook"] is True

    # Deduplication on repeat save
    saved_again = save_discovered_paper(SAMPLE_PUBMED[0], notebook_id=nb.id)
    assert saved_again["already_existed"] is True
    assert saved_again["paper_id"] == saved["paper_id"]

    assert get_notebook_paper_ids(nb.id) == [saved["paper_id"]]
    assert len(list_papers()) == 1

    paper = get_paper_by_id(saved["paper_id"], include_chunks=True)
    assert paper is not None
    assert paper.source_type == "discovered_api"
    assert paper.citation_count == 42
    assert paper.is_open_access is True
    assert len(paper.chunks) == 1

    # Can run existing analysis pipeline directly on discovered paper!
    an = AnalysisService().analyze_paper(paper.id, use_llm=False)
    assert an["success"] is True
    assert "PubMed" in an["analysis"]["datasets_used"]

    # Publication trends reflects saved year
    trends = get_publication_trends()
    assert (2024, 1) in trends


def test_citation_formatting_is_factual():
    p = SAMPLE_PUBMED[0]
    apa = format_apa_citation(p)
    ieee = format_ieee_citation(p, 1)
    bib = format_bibtex_citation(p)
    assert "Jane Doe" in apa and "2024" in apa and "10.1016/j.jbi.2024.100001" in apa
    assert "[1]" in ieee and "Journal of Biomedical Informatics" in ieee
    assert "@article{" in bib and "doi = {10.1016/j.jbi.2024.100001}" in bib
