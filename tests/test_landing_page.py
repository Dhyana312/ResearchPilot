"""Tests verifying the standalone ResearchPilot landing page, fixed navbar, and auth routing."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parent.parent / "app.py"


def test_landing_page_renders_by_default_and_has_all_sections(isolated_env):
    at = AppTest.from_file(str(APP_PATH), default_timeout=25)
    at.run()
    assert not at.exception, f"Landing page raised exception: {at.exception}"

    parts = [m.value for m in at.markdown]
    if hasattr(at, "html"):
        parts.extend(str(getattr(h, "value", h)) for h in at.html)
    html_content = "\n".join(parts)
    # 1. Fixed Floating Navbar near top (20px) with Sign In & Get Started
    assert "position: fixed" in html_content
    assert "top: 20px" in html_content
    assert "ResearchPilot" in html_content
    assert 'href="#features"' in html_content
    assert 'href="#about"' in html_content
    assert 'href="?view=login"' in html_content
    assert 'href="?view=register"' in html_content
    # 2. Hero
    assert "AI-Powered Research Intelligence" in html_content
    assert "Research smarter." in html_content
    assert "Discover beyond papers." in html_content
    assert "Explore ResearchPilot" in html_content
    assert "Discover Features" in html_content
    # 3. Capabilities
    assert "Intelligent Research Discovery" in html_content
    assert "AI-Powered Paper Analysis" in html_content
    assert "Knowledge Exploration" in html_content
    assert "Evidence-Based Insights" in html_content
    # 4. All 8 Feature Cards
    for feat in (
        "Global Research Discovery",
        "Intelligent Paper Analysis",
        "AI Summarization",
        "Semantic & Hybrid Search",
        "Research Assistant",
        "Paper Comparison",
        "Literature Review Generation",
        "Interactive Knowledge Graphs",
    ):
        assert feat in html_content
    # 5. How It Works Timeline
    for step in ("Discover Papers", "Upload & Organise", "Analyse with AI", "Compare Research", "Discover Insights"):
        assert step in html_content
    # 6. Final CTA & 7. Footer
    assert "Your next research discovery starts here." in html_content
    assert "Get Started" in html_content
    assert "2026 ResearchPilot" in html_content


def test_landing_links_route_to_login_and_register(isolated_env):
    at = AppTest.from_file(str(APP_PATH), default_timeout=25)
    at.query_params["view"] = "login"
    at.run()
    assert not at.exception
    assert "Welcome Back" in "\n".join(m.value for m in at.markdown)

    at2 = AppTest.from_file(str(APP_PATH), default_timeout=25)
    at2.query_params["view"] = "register"
    at2.run()
    assert not at2.exception
    assert "Create Account" in "\n".join(m.value for m in at2.markdown)
