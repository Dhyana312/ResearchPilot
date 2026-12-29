"""PDF upload, validation, text extraction, scanned PDF detection, and duplicate prevention tests."""

from __future__ import annotations

import fitz

from database.repositories import get_paper_by_id
from services.pdf_service import retry_paper_processing, upload_and_process_pdf


def test_pdf_upload_and_extraction(isolated_env, medical_pdf_bytes):
    res = upload_and_process_pdf("vit_medical.pdf", medical_pdf_bytes)
    assert res.success is True
    assert res.status == "completed"
    paper = get_paper_by_id(res.paper_id, include_chunks=True)
    assert paper is not None
    assert paper.page_count >= 1
    assert paper.word_count > 50
    assert len(paper.chunks) >= 1
    assert "ChestX-ray14" in paper.cleaned_text
    assert paper.doi == "10.1234/rp.2025.001"


def test_duplicate_pdf_detection(isolated_env, medical_pdf_bytes):
    first = upload_and_process_pdf("paper_a.pdf", medical_pdf_bytes)
    second = upload_and_process_pdf("paper_a_copy.pdf", medical_pdf_bytes)
    assert first.success is True
    assert second.success is False
    assert second.is_duplicate is True
    assert second.paper_id == first.paper_id


def test_invalid_file_and_corrupted_pdf_rejection(isolated_env):
    bad_ext = upload_and_process_pdf("notes.txt", b"hello world")
    assert bad_ext.success is False
    assert bad_ext.status == "rejected"

    bad_magic = upload_and_process_pdf("fake.pdf", b"not a real pdf header")
    assert bad_magic.success is False
    assert bad_magic.status == "rejected"


def test_scanned_empty_pdf_flagged_needs_ocr(isolated_env):
    doc = fitz.open()
    doc.new_page()
    blank_pdf = doc.tobytes()
    doc.close()

    res = upload_and_process_pdf("scanned_blank.pdf", blank_pdf)
    assert res.success is False
    assert res.status == "needs_ocr"

    retry = retry_paper_processing(res.paper_id)
    assert retry.status == "needs_ocr"
