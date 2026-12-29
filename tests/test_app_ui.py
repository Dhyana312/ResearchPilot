"""Headless Streamlit UI smoke tests verifying all 12 pages render cleanly (empty and populated)."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

from database.repositories import add_paper_to_notebook, create_notebook
from services.analysis_service import AnalysisService
from services.comparison_service import ComparisonService
from services.knowledge_graph_service import KnowledgeGraphService
from services.literature_service import LiteratureReviewService
from services.pdf_service import upload_and_process_pdf

APP_PATH = Path(__file__).resolve().parent.parent / "app.py"

ALL_PAGES = [
    "Home",
    "My Notebooks",
    "Discover Research",
    "My Sources",
    "Research Assistant",
    "Paper Analysis",
    "AI Summarizer",
    "Semantic Search",
    "Paper Comparison",
    "Literature Review",
    "Knowledge Graph",
    "Settings",
]


def _login_apptest(at: AppTest) -> None:
    from services.auth_service import create_session, register_user

    res = register_user("UI Tester", "uitester@test.edu", "TestPass123", "TestPass123")
    if res["success"]:
        user = res["user"]
    else:
        from services.auth_service import authenticate_user

        user = authenticate_user("uitester@test.edu", "TestPass123")["user"]
    sess = create_session(user["id"], remember_me=True)
    at.session_state["auth_user"] = user
    at.session_state["auth_user_id"] = user["id"]
    at.session_state["auth_session_token"] = sess["token"]
    at.session_state["show_landing"] = False


def test_all_pages_render_empty_state(isolated_env):
    at = AppTest.from_file(str(APP_PATH), default_timeout=30)
    _login_apptest(at)
    at.run()
    assert not at.exception, f"Home raised exception: {at.exception}"

    for page in ALL_PAGES:
        at.session_state["show_landing"] = False
        at.session_state["current_page"] = page
        at.run()
        assert not at.exception, f"Empty page '{page}' raised exception: {at.exception}"


def test_all_pages_render_populated_state(isolated_env, medical_pdf_bytes, fraud_pdf_bytes):
    r1 = upload_and_process_pdf("medical.pdf", medical_pdf_bytes)
    r2 = upload_and_process_pdf("fraud.pdf", fraud_pdf_bytes)
    assert r1.success and r2.success

    nb = create_notebook("Applied AI", "Medical & Finance papers", "#3457A4")
    add_paper_to_notebook(nb.id, r1.paper_id)
    add_paper_to_notebook(nb.id, r2.paper_id)

    an = AnalysisService()
    an.analyze_paper(r1.paper_id, use_llm=False)
    an.analyze_paper(r2.paper_id, use_llm=False)
    an.generate_summary(r1.paper_id, "short", use_llm=False)
    ComparisonService(analysis_service=an).compare_papers([r1.paper_id, r2.paper_id], use_llm=False)
    LiteratureReviewService(analysis_service=an).generate_review([r1.paper_id, r2.paper_id], use_llm=False)
    KnowledgeGraphService().rebuild_graph()

    at = AppTest.from_file(str(APP_PATH), default_timeout=30)
    _login_apptest(at)
    at.run()
    assert not at.exception, f"Populated Home raised exception: {at.exception}"

    for page in ALL_PAGES:
        at.session_state["show_landing"] = False
        at.session_state["current_page"] = page
        at.run()
        assert not at.exception, f"Populated page '{page}' raised exception: {at.exception}"
