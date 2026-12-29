"""Database initialization, CRUD, notebook, and persistence tests."""

from __future__ import annotations

from database.connection import init_db, reset_engine
from database.repositories import (
    add_paper_to_notebook,
    create_notebook,
    get_dashboard_stats,
    get_notebook_paper_ids,
    list_notebooks,
    list_papers,
)
from services.pdf_service import upload_and_process_pdf


def test_app_startup_and_db_init(isolated_env):
    stats = get_dashboard_stats()
    assert stats["total_papers"] == 0
    assert stats["analyzed_papers"] == 0
    assert stats["total_notebooks"] == 0
    assert stats["total_comparisons"] == 0
    assert stats["total_reviews"] == 0


def test_paper_creation_and_notebook_relations(isolated_env, medical_pdf_bytes):
    res = upload_and_process_pdf("medical_vit.pdf", medical_pdf_bytes)
    assert res.success is True
    assert res.paper_id is not None

    nb = create_notebook("Medical Imaging", "Core healthcare papers", "#3457A4")
    assert add_paper_to_notebook(nb.id, res.paper_id) is True
    # Duplicate assignment should return False gracefully
    assert add_paper_to_notebook(nb.id, res.paper_id) is False
    assert get_notebook_paper_ids(nb.id) == [res.paper_id]

    notebooks = list_notebooks()
    assert len(notebooks) == 1
    assert notebooks[0]["paper_count"] == 1


def test_database_persistence_after_restart(isolated_env, medical_pdf_bytes):
    res = upload_and_process_pdf("persist_check.pdf", medical_pdf_bytes)
    assert res.success is True
    paper_id = res.paper_id

    # Simulate application restart by disposing & re-initializing engine against same SQLite file
    reset_engine(database_url=isolated_env["db_url"])
    init_db(database_url=isolated_env["db_url"])

    papers = list_papers()
    assert len(papers) == 1
    assert papers[0].id == paper_id
    assert "Vision Transformer" in papers[0].title or "Medical Image" in papers[0].title
