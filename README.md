# ResearchPilot: AI-Powered Academic Research Intelligence Platform

> **Full Title:** *ResearchPilot: An AI-Powered Research Paper Analysis, Comparison and Knowledge Discovery Platform*

ResearchPilot is a modular, end-to-end academic research workspace built with **Python 3.12**, **Streamlit**, **SQLAlchemy (SQLite)**, **PyMuPDF**, **NLTK/spaCy**, **Sentence Transformers**, **Cross-Encoder Reranking**, **ChromaDB**, **BM25**, **NetworkX/PyVis**, and a configurable **LLM provider interface** (Google Gemini API + OpenAI-compatible endpoints).

---

## Problem Statement

Academic researchers and students often spend hours manually reading dense PDFs, extracting methodologies and metrics, tracking datasets across studies, comparing competing papers, drafting literature reviews, and discovering cross-paper relationships. Manual synthesis is slow, error-prone, and difficult to reproduce.

## Objectives

1. Automate academic PDF ingestion, metadata extraction, duplicate detection, and chunking.
2. Perform structured 15-field paper analysis grounded strictly in document text without hallucination.
3. Enable fast **hybrid semantic + lexical search** combining BM25, ChromaDB dense vectors, Reciprocal Rank Fusion (RRF), and Cross-Encoder reranking.
4. Provide an evidence-based **RAG Research Assistant** with inline source citations and exact page references.
5. Automate multi-paper comparison matrices and verified, citation-grounded literature review generation with DOCX/PDF export.
6. Construct an interactive **Knowledge Graph** linking papers, authors, algorithms, datasets, domains, methodologies, and topics.

## Key Features

- **Modern Light-Themed SaaS UI**: Custom CSS built on Inter typography, `#F7F8FC` canvas, deep navy typography, royal blue and cyan accents, and compact sidebar navigation.
- **Dashboard**: Real-time SQLite KPIs, research category donut chart, top extracted algorithms & datasets bar charts, recent notebooks, recent papers, and activity audit log.
- **Research Library**: Multi-PDF upload, validation (`.pdf`, header signature, size limits), SHA-256 duplicate prevention, PyMuPDF text/metadata extraction, scanned PDF (`needs_ocr`) detection, retry extraction, processing logs, notebook assignment, and ChromaDB indexing sync.
- **My Notebooks**: Organize papers into color-coded thematic notebooks for scoped RAG Q&A and comparisons.
- **Discover Research**: Search live open-access literature via **OpenAlex** and **arXiv**, with one-click PDF import when a direct open PDF link is available.
- **Paper Analysis**: 15-field Pydantic-validated structured extraction (`research_title`, `authors`, `publication_year`, `research_domain`, `research_objectives`, `problem_statement`, `research_methodology`, `algorithms_used`, `datasets_used`, `experimental_setup`, `main_findings`, `results_and_metrics`, `research_contributions`, `limitations`, `future_directions`) with DOCX/PDF export.
- **AI Summarizer**: 6 academic formats — Short, Detailed, Technical, Methodology, Findings & Contributions, and Limitations — with DOCX/PDF export.
- **Semantic & Hybrid Search**: Natural language queries processed through BM25 → ChromaDB vector retrieval → RRF fusion → Cross-Encoder reranking.
- **RAG Research Assistant**: Ask questions across all papers, a single notebook, or selected papers with inline `[Source N]` citations, page numbers, and source excerpts.
- **Paper Comparison**: Side-by-side matrix across 10 dimensions, deterministic similarity/difference detection, optional AI insights, persistence, and DOCX/PDF export.
- **Literature Review Generator**: 9-section publication-style synthesis referencing strictly the selected uploaded papers (zero invented authors/DOIs), saved in SQLite with DOCX/PDF export.
- **Knowledge Graph**: NetworkX + PyVis interactive graph with entity/relationship filters, search focus, and live rebuild.
- **System Settings**: Secure `.env`-based API key configuration (masked status display, never leaked in UI), model selection, upload/chunk settings, and ChromaDB sync diagnostics.

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | Streamlit, Custom CSS (Inter), Plotly, PyVis |
| Backend | Python 3.12.10, Modular Service Architecture |
| Database | SQLite, SQLAlchemy 2.0 ORM |
| PDF Processing | PyMuPDF (`fitz`) |
| NLP | NLTK, optional spaCy (`en_core_web_sm`), domain/entity lexicons |
| Embeddings & ML | Sentence Transformers (`all-MiniLM-L6-v2`), Cross-Encoder (`ms-marco-MiniLM-L-6-v2`) |
| Vector Store | ChromaDB (persistent local storage, cosine similarity) |
| Retrieval | BM25 (`rank-bm25`) + Vector Search + RRF Fusion + Cross-Encoder Reranking |
| LLM Layer | Provider abstraction (`google-genai` Gemini API + OpenAI-compatible HTTP) |
| Knowledge Graph | NetworkX, PyVis |
| Exporters | `python-docx`, ReportLab (PDF) |
| Testing | Pytest |

## Architecture

```mermaid
flowchart LR
    UI["Streamlit UI\n(Light Academic SaaS)"] --> Services["Service Layer"]
    Services --> PDF["PDF Service\n(PyMuPDF + Chunking)"]
    Services --> NLP["NLP & Analysis\n(Pydantic + LLM/Fallback)"]
    Services --> Search["Hybrid Search\n(BM25 + RRF + Cross-Encoder)"]
    Services --> RAG["RAG Assistant\n(Grounded Citations)"]
    Services --> Synth["Comparison & Literature\n(DOCX / PDF Export)"]
    Services --> KG["Knowledge Graph\n(NetworkX + PyVis)"]
    PDF --> DB[("SQLite\n(SQLAlchemy ORM)")]
    NLP --> DB
    Search --> Chroma[("ChromaDB\nVector Store")]
    Search --> DB
    RAG --> Search
    RAG --> LLM["Configurable LLM\n(Gemini / OpenAI-Compat)"]
    Synth --> DB
    KG --> DB
```

## Folder Structure

```text
ResearchPilot/
├── app.py
├── requirements.txt
├── .env.example
├── .gitignore
├── setup.ps1
├── run.ps1
├── README.md
├── .streamlit/config.toml
├── config/
│   ├── __init__.py
│   └── settings.py
├── database/
│   ├── __init__.py
│   ├── connection.py
│   ├── models.py
│   └── repositories.py
├── services/
│   ├── pdf_service.py
│   ├── nlp_service.py
│   ├── embedding_service.py
│   ├── vector_service.py
│   ├── search_service.py
│   ├── llm_service.py
│   ├── rag_service.py
│   ├── analysis_service.py
│   ├── comparison_service.py
│   ├── literature_service.py
│   ├── knowledge_graph_service.py
│   └── discover_service.py
├── components/
│   ├── ui_helpers.py
│   ├── sidebar.py
│   ├── dashboard.py
│   ├── research_library.py
│   ├── notebooks.py
│   ├── discover_research.py
│   ├── paper_analysis.py
│   ├── summarizer.py
│   ├── semantic_search.py
│   ├── research_assistant.py
│   ├── comparison.py
│   ├── literature_review.py
│   ├── knowledge_graph.py
│   └── settings.py
├── utils/
│   ├── validators.py
│   ├── helpers.py
│   └── exporters.py
├── storage/
│   ├── uploads/
│   └── exports/
├── vector_store/
├── assets/
│   ├── styles.css
│   └── logo.png
└── tests/
    ├── conftest.py
    ├── test_database.py
    ├── test_pdf.py
    ├── test_search.py
    ├── test_rag.py
    └── test_analysis.py
```

## Installation & Setup (Windows PowerShell)

```powershell
# Automated setup (creates .venv with Python 3.12 and installs dependencies)
.\setup.ps1
```

Or manually:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

## Environment & API Configuration

Edit `.env` or configure directly inside **System → Settings** in the app:

```env
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash
```

**Graceful Offline / No-Key Mode:** If no LLM API key is configured, ResearchPilot still supports PDF upload, extraction, deduplication, ChromaDB indexing, BM25/vector hybrid search, extractive 15-field analysis, multi-format summaries, paper comparison, literature review generation, and knowledge graphs.

## Launching the Application

```powershell
.\run.ps1
```

Or directly:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## Running Automated Tests

All tests use isolated temporary SQLite databases, upload directories, and vector stores — real user data is never modified.

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

## Screenshots

*(Add screenshots after launching for academic submission and GitHub portfolio.)*

- Dashboard Overview
- Research Library & PDF Processing Logs
- Structured 15-Field Paper Analysis
- Hybrid Search Results & RAG Citations
- Multi-Paper Comparison Matrix
- Interactive Knowledge Graph

## Limitations

- Scanned / image-only PDFs without embedded text layers are flagged as `needs_ocr` (Tesseract OCR integration is listed as a future enhancement).
- Initial download of Sentence Transformer and Cross-Encoder models requires internet connectivity once; subsequent runs use the local Hugging Face cache.
- Cloud LLM synthesis depends on a configured Gemini or OpenAI-compatible API key.

## Future Enhancements

- Built-in OCR pipeline (Tesseract / PaddleOCR) for scanned archival papers.
- Multi-user authentication and cloud PostgreSQL/pgvector deployment.
- Automated citation graph ingestion via Semantic Scholar & CrossRef.
- Inline PDF viewer highlighting exact cited sentences.
