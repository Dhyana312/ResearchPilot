"""PDF upload, validation, metadata extraction, cleaning, chunking, and retry service."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import fitz  # PyMuPDF
from sqlalchemy import delete, select

from config.settings import get_settings
from database.connection import get_db
from database.models import Paper, PaperChunk
from database.repositories import get_paper_by_hash, log_activity, sync_paper_authors
from utils.helpers import (
    clean_extracted_text,
    compute_sha256,
    sanitize_filename,
)
from utils.validators import validate_pdf_bytes, validate_year

logger = logging.getLogger("researchpilot.pdf")

SECTION_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    ("Abstract", re.compile(r"^\s*(?:\d+[\.\)]\s*)?abstract\s*:?\s*$", re.IGNORECASE)),
    ("Introduction", re.compile(r"^\s*(?:\d+[\.\)]\s*|[IVX]+[\.\)]\s*)?introduction\s*$", re.IGNORECASE)),
    (
        "Related Work",
        re.compile(
            r"^\s*(?:\d+[\.\)]\s*|[IVX]+[\.\)]\s*)?(?:related work|literature review|background|prior work)\s*$",
            re.IGNORECASE,
        ),
    ),
    (
        "Methodology",
        re.compile(
            r"^\s*(?:\d+[\.\)]\s*|[IVX]+[\.\)]\s*)?(?:methodology|method(?:s)?|proposed (?:method|approach|model|framework|system)|materials and methods|architecture)\s*$",
            re.IGNORECASE,
        ),
    ),
    (
        "Experiments",
        re.compile(
            r"^\s*(?:\d+[\.\)]\s*|[IVX]+[\.\)]\s*)?(?:experiments?(?:al setup)?|evaluation|implementation|dataset(?:s)?)\s*$",
            re.IGNORECASE,
        ),
    ),
    (
        "Results",
        re.compile(
            r"^\s*(?:\d+[\.\)]\s*|[IVX]+[\.\)]\s*)?(?:results?(?:\s+and\s+discussion)?|findings|performance evaluation)\s*$",
            re.IGNORECASE,
        ),
    ),
    (
        "Discussion",
        re.compile(r"^\s*(?:\d+[\.\)]\s*|[IVX]+[\.\)]\s*)?discussion\s*$", re.IGNORECASE),
    ),
    (
        "Limitations",
        re.compile(
            r"^\s*(?:\d+[\.\)]\s*|[IVX]+[\.\)]\s*)?(?:limitations?|threats to validity)\s*$",
            re.IGNORECASE,
        ),
    ),
    (
        "Future Work",
        re.compile(
            r"^\s*(?:\d+[\.\)]\s*|[IVX]+[\.\)]\s*)?(?:future (?:work|directions?|scope)|conclusions? and future work)\s*$",
            re.IGNORECASE,
        ),
    ),
    (
        "Conclusion",
        re.compile(r"^\s*(?:\d+[\.\)]\s*|[IVX]+[\.\)]\s*)?conclusions?\s*$", re.IGNORECASE),
    ),
    (
        "References",
        re.compile(r"^\s*(?:\d+[\.\)]\s*|[IVX]+[\.\)]\s*)?(?:references|bibliography)\s*$", re.IGNORECASE),
    ),
]

DOI_REGEX = re.compile(r"\b(10\.\d{4,9}/[-._;()/:A-Z0-9]+)\b", re.IGNORECASE)
YEAR_REGEX = re.compile(r"\b(19[89]\d|20[0-3]\d)\b")
GENERIC_TITLE_PATTERNS = re.compile(
    r"^(?:untitled|microsoft word|latex|arxiv|document\d*|paper\d*|main|template|pdf)$",
    re.IGNORECASE,
)


@dataclass
class UploadResult:
    """Outcome of uploading and extracting a single PDF."""

    success: bool
    paper_id: Optional[int] = None
    title: str = ""
    status: str = ""
    is_duplicate: bool = False
    message: str = ""
    logs: List[str] = field(default_factory=list)


def _append_log(logs: List[str], message: str) -> None:
    timestamp = datetime.now().strftime("%H:%M:%S")
    entry = f"[{timestamp}] {message}"
    logs.append(entry)
    logger.info(message)


def _detect_section(line: str, current_section: str) -> str:
    candidate = line.strip()
    if not candidate or len(candidate) > 80:
        return current_section
    for label, pattern in SECTION_PATTERNS:
        if pattern.match(candidate):
            return label
    return current_section


def _extract_doi(text: str, metadata: Dict[str, str]) -> Optional[str]:
    for key in ("subject", "keywords", "title"):
        val = metadata.get(key) or ""
        m = DOI_REGEX.search(val)
        if m:
            return m.group(1).rstrip(".,;)")
    head = (text or "")[:6000]
    m = DOI_REGEX.search(head)
    if m:
        return m.group(1).rstrip(".,;)")
    return None


def _extract_year(text: str, metadata: Dict[str, str]) -> Optional[int]:
    for key in ("creationDate", "modDate"):
        raw = metadata.get(key) or ""
        m = re.search(r"D:(\d{4})", raw)
        if m:
            y = validate_year(int(m.group(1)))
            if y:
                return y
    head = (text or "")[:4000]
    years = [int(y) for y in YEAR_REGEX.findall(head) if validate_year(int(y))]
    if years:
        # Prefer the most recent plausible year from the header area (usually pub year)
        return max(y for y in years if y <= datetime.now().year + 1) if any(
            y <= datetime.now().year + 1 for y in years
        ) else years[0]
    return None


def _extract_title(doc_meta: Dict[str, str], first_page_text: str, fallback_filename: str) -> str:
    meta_title = (doc_meta.get("title") or "").strip()
    if (
        meta_title
        and len(meta_title) >= 8
        and not GENERIC_TITLE_PATTERNS.match(meta_title)
        and not meta_title.lower().endswith(".pdf")
        and not meta_title.lower().startswith("microsoft word")
    ):
        return re.sub(r"\s+", " ", meta_title)[:450]

    # Heuristic from top lines of page 1
    lines = [ln.strip() for ln in (first_page_text or "").splitlines() if ln.strip()]
    title_candidates: List[str] = []
    for ln in lines[:12]:
        if re.match(r"^(?:arxiv:|preprint|published|accepted|proceedings|doi:|https?://|vol\.|issue|page)", ln, re.I):
            continue
        if re.match(r"^(?:abstract|introduction|keywords)\b", ln, re.I):
            break
        if len(ln) < 12 or len(ln) > 220:
            continue
        if "@" in ln or re.search(r"\b(?:university|department|institute|school of|college)\b", ln, re.I):
            break
        title_candidates.append(ln)
        if len(" ".join(title_candidates)) >= 40:
            break

    if title_candidates:
        return " ".join(title_candidates)[:450]

    return Path(fallback_filename).stem.replace("_", " ").replace("-", " ").strip()[:450] or "Untitled Paper"


def _extract_authors(doc_meta: Dict[str, str], first_page_text: str) -> List[str]:
    meta_author = (doc_meta.get("author") or "").strip()
    if meta_author and meta_author.lower() not in {"unknown", "author", "admin", "user", "latex"}:
        parts = re.split(r"[,;]| and ", meta_author)
        cleaned = [re.sub(r"\s+", " ", p).strip() for p in parts if 2 <= len(p.strip()) <= 80]
        if cleaned and not any(w in cleaned[0].lower() for w in ("microsoft", "adobe", "pdf")):
            return cleaned[:15]

    # Heuristic: look at lines between title and abstract
    lines = [ln.strip() for ln in (first_page_text or "").splitlines() if ln.strip()]
    candidate_lines: List[str] = []
    for ln in lines[1:14]:
        if re.match(r"^(?:abstract|introduction|keywords|1\.\s*introduction)\b", ln, re.I):
            break
        if "@" in ln or re.search(r"\b(?:university|department|institute|school|college|laboratory|research center|http|doi)\b", ln, re.I):
            continue
        # Lines that look like comma-separated proper names
        if re.search(r"[A-Z][a-z]+\s+[A-Z][a-z]+", ln) and len(ln) < 180:
            if not ln.endswith(".") or "," in ln:
                candidate_lines.append(ln)
                if len(candidate_lines) >= 2:
                    break

    authors: List[str] = []
    for ln in candidate_lines:
        clean_ln = re.sub(r"[0-9\*†‡§]+", "", ln)
        for p in re.split(r"[,;&]| and ", clean_ln):
            name = " ".join(p.split()).strip(" .")
            if 2 <= len(name.split()) <= 4 and all(c.isalpha() or c in ".-' " for c in name):
                authors.append(name)
    return authors[:15]


def _extract_abstract(full_text: str) -> str:
    if not full_text:
        return ""
    match = re.search(
        r"\babstract\b\s*[:\-\n]?\s*([\s\S]{80,2600}?)(?=\n\s*(?:keywords|index terms|1\.?\s*introduction|i\.?\s*introduction|\n\n\s*[A-Z][A-Za-z\s]{2,25}\n))",
        full_text,
        re.IGNORECASE,
    )
    if match:
        return re.sub(r"\s+", " ", match.group(1)).strip()[:2200]
    return ""


def extract_pdf_pages(file_path: Path) -> Tuple[Dict[str, str], List[Tuple[int, str]], int]:
    """Open a PDF with PyMuPDF and return (metadata, [(page_num, text), ...], page_count)."""
    with fitz.open(str(file_path)) as doc:
        if doc.is_encrypted:
            raise ValueError("PDF is password-protected or encrypted and cannot be read.")
        metadata = {k: (str(v) if v is not None else "") for k, v in (doc.metadata or {}).items()}
        pages: List[Tuple[int, str]] = []
        for idx in range(len(doc)):
            page = doc[idx]
            text = page.get_text("text") or ""
            pages.append((idx + 1, text))
        return metadata, pages, len(doc)


def chunk_pages(
    pages: List[Tuple[int, str]],
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
) -> List[Dict[str, object]]:
    """Split extracted pages into overlapping semantic chunks retaining page number and section."""
    chunks: List[Dict[str, object]] = []
    chunk_index = 0
    current_section = "Front Matter"

    safe_size = max(250, chunk_size)
    safe_overlap = min(max(0, chunk_overlap), safe_size // 2)
    step = max(100, safe_size - safe_overlap)

    for page_num, raw_page_text in pages:
        cleaned_page = clean_extracted_text(raw_page_text)
        if not cleaned_page:
            continue

        lines = cleaned_page.splitlines()
        page_buffer: List[str] = []
        page_section = current_section

        for ln in lines:
            new_sec = _detect_section(ln, current_section)
            if new_sec != current_section:
                if page_buffer:
                    block_text = "\n".join(page_buffer).strip()
                    if len(block_text) >= 40:
                        for start in range(0, len(block_text), step):
                            piece = block_text[start : start + safe_size].strip()
                            if len(piece) < 40:
                                continue
                            chunks.append(
                                {
                                    "chunk_index": chunk_index,
                                    "page_number": page_num,
                                    "section_name": page_section,
                                    "content": piece,
                                    "token_estimate": max(1, len(piece.split())),
                                }
                            )
                            chunk_index += 1
                            if start + safe_size >= len(block_text):
                                break
                    page_buffer = []
                current_section = new_sec
                page_section = new_sec
            page_buffer.append(ln)

        if page_buffer:
            block_text = "\n".join(page_buffer).strip()
            if len(block_text) >= 40:
                for start in range(0, len(block_text), step):
                    piece = block_text[start : start + safe_size].strip()
                    if len(piece) < 40:
                        continue
                    chunks.append(
                        {
                            "chunk_index": chunk_index,
                            "page_number": page_num,
                            "section_name": page_section,
                            "content": piece,
                            "token_estimate": max(1, len(piece.split())),
                        }
                    )
                    chunk_index += 1
                    if start + safe_size >= len(block_text):
                        break

    return chunks


def _process_existing_paper_record(paper_id: int, logs: List[str]) -> UploadResult:
    """Run text extraction, metadata parsing, and chunking for a saved Paper record."""
    settings = get_settings()
    with get_db() as session:
        paper = session.get(Paper, paper_id)
        if not paper:
            return UploadResult(False, message="Paper record not found.")

        file_path = Path(paper.file_path)
        if not file_path.exists():
            paper.processing_status = "failed"
            paper.processing_error = f"Source PDF file missing at: {file_path}"
            _append_log(logs, paper.processing_error)
            paper.processing_log = "\n".join(logs)
            return UploadResult(False, paper_id=paper.id, status="failed", message=paper.processing_error, logs=logs)

        paper.processing_status = "processing"
        paper.processing_error = None
        _append_log(logs, f"Starting PyMuPDF extraction for '{paper.file_name}'.")

        try:
            metadata, pages, page_count = extract_pdf_pages(file_path)
            raw_full = "\n\n".join(text for _, text in pages)
            cleaned_full = clean_extracted_text(raw_full)
            first_page = clean_extracted_text(pages[0][1]) if pages else ""

            paper.page_count = page_count
            paper.raw_text = raw_full
            paper.cleaned_text = cleaned_full
            paper.word_count = len(cleaned_full.split())

            title = _extract_title(metadata, first_page, paper.file_name)
            authors = _extract_authors(metadata, first_page)
            doi = _extract_doi(cleaned_full, metadata)
            pub_year = _extract_year(cleaned_full, metadata)
            abstract = _extract_abstract(cleaned_full)

            paper.title = title
            paper.doi = doi
            paper.publication_year = pub_year
            paper.abstract = abstract
            if authors:
                sync_paper_authors(session, paper, authors)

            _append_log(
                logs,
                f"Extracted {page_count} page(s), {paper.word_count} word(s). Detected title: '{title[:80]}'.",
            )

            # Detect scanned / image-only / unreadable PDF
            if len(cleaned_full) < 80:
                paper.processing_status = "needs_ocr"
                paper.processing_error = (
                    "Little or no selectable text was found in this PDF. "
                    "It appears to be a scanned/image-based document and requires OCR before analysis."
                )
                _append_log(logs, paper.processing_error)
                paper.processing_log = "\n".join(logs)
                log_activity(
                    session,
                    "paper_warning",
                    f"OCR needed: {paper.title[:100]}",
                    description=paper.processing_error,
                    paper_id=paper.id,
                )
                return UploadResult(
                    False,
                    paper_id=paper.id,
                    title=paper.title,
                    status="needs_ocr",
                    message=paper.processing_error,
                    logs=logs,
                )

            # Rebuild chunks idempotently
            session.execute(delete(PaperChunk).where(PaperChunk.paper_id == paper.id))
            chunk_dicts = chunk_pages(
                pages,
                chunk_size=settings.chunk_size,
                chunk_overlap=settings.chunk_overlap,
            )
            for cd in chunk_dicts:
                vec_id = f"paper_{paper.id}_chunk_{cd['chunk_index']}"
                session.add(
                    PaperChunk(
                        paper_id=paper.id,
                        chunk_index=int(cd["chunk_index"]),
                        page_number=int(cd["page_number"]),
                        section_name=str(cd["section_name"]),
                        content=str(cd["content"]),
                        token_estimate=int(cd["token_estimate"]),
                        vector_id=vec_id,
                    )
                )

            paper.chunk_count = len(chunk_dicts)
            paper.is_indexed = False
            paper.processing_status = "completed"
            paper.processing_error = None
            _append_log(logs, f"Created {len(chunk_dicts)} text chunk(s) for retrieval and RAG.")
            paper.processing_log = "\n".join(logs)

            log_activity(
                session,
                "paper_uploaded",
                f"Processed paper: {paper.title[:110]}",
                description=f"{page_count} pages • {paper.word_count} words • {len(chunk_dicts)} chunks",
                paper_id=paper.id,
            )
            return UploadResult(
                True,
                paper_id=paper.id,
                title=paper.title,
                status="completed",
                message=f"Successfully processed '{paper.title}' ({page_count} pages, {len(chunk_dicts)} chunks).",
                logs=logs,
            )
        except Exception as exc:
            err_msg = f"PDF extraction failed: {exc}"
            logger.exception("Error processing paper %s", paper_id)
            paper.processing_status = "failed"
            paper.processing_error = err_msg
            _append_log(logs, err_msg)
            paper.processing_log = "\n".join(logs)
            log_activity(
                session,
                "paper_failed",
                f"Extraction failed: {paper.file_name}",
                description=err_msg,
                paper_id=paper.id,
            )
            return UploadResult(
                False,
                paper_id=paper.id,
                title=paper.title,
                status="failed",
                message=err_msg,
                logs=logs,
            )


def upload_and_process_pdf(filename: str, content: bytes) -> UploadResult:
    """Validate, store, deduplicate, and extract a newly uploaded PDF file."""
    settings = get_settings()
    logs: List[str] = []

    validation = validate_pdf_bytes(filename, content, max_size_mb=settings.max_upload_size_mb)
    if not validation.is_valid:
        return UploadResult(False, status="rejected", message=validation.error or "Invalid PDF file.")

    file_hash = compute_sha256(content)
    existing = get_paper_by_hash(file_hash)
    if existing:
        return UploadResult(
            False,
            paper_id=existing.id,
            title=existing.title,
            status="duplicate",
            is_duplicate=True,
            message=f"Duplicate document detected. Already in library as '{existing.title}'.",
        )

    settings.ensure_directories()
    safe_name = sanitize_filename(filename)
    unique_name = f"{file_hash[:12]}_{safe_name}"
    dest_path = settings.upload_path / unique_name
    dest_path.write_bytes(content)
    _append_log(logs, f"Saved file to {dest_path.name} ({len(content)} bytes).")

    from database.repositories import get_active_user_id

    with get_db() as session:
        paper = Paper(
            user_id=get_active_user_id(),
            title=Path(filename).stem.replace("_", " ").strip()[:450] or "Untitled Paper",
            file_name=filename,
            file_path=str(dest_path.resolve()),
            file_hash=file_hash,
            file_size_bytes=len(content),
            processing_status="pending",
            processing_log="\n".join(logs),
        )
        session.add(paper)
        session.flush()
        paper_id = paper.id

    return _process_existing_paper_record(paper_id, logs)


def retry_paper_processing(paper_id: int) -> UploadResult:
    """Retry PDF extraction and chunking for an existing paper."""
    logs: List[str] = []
    _append_log(logs, "Manual retry requested.")
    return _process_existing_paper_record(paper_id, logs)


def get_paper_count() -> int:
    with get_db() as session:
        return len(list(session.scalars(select(Paper.id)).all()))
