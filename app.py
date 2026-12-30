"""ResearchPilot: AI-Powered Academic Research Intelligence Platform (Streamlit Entry Point)."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

st.set_page_config(
    page_title="ResearchPilot — Academic Research Workspace",
    page_icon=":material/biotech:",
    layout="wide",
    initial_sidebar_state="auto",
)

from config.settings import configure_logging, get_settings
from database.connection import init_db


@st.cache_resource
def bootstrap_app() -> bool:
    configure_logging()
    settings = get_settings()
    settings.ensure_directories()
    init_db()
    return True


bootstrap_app()

from components.auth_pages import (
    complete_login_session,
    flush_pending_cookie_script,
    render_auth_page,
    try_restore_persistent_session,
)
from components.particle_background import (
    render_particle_background,
    resolve_particle_profile,
)
from services.auth_service import handle_google_oauth_callback

# 1. Handle Google OAuth 2.0 redirect callback (?code=...&state=... or ?error=...)
oauth_code = st.query_params.get("code")
oauth_state = st.query_params.get("state")
oauth_error = st.query_params.get("error")
if oauth_error:
    cb_res = handle_google_oauth_callback("", "", error=str(oauth_error))
    st.query_params.clear()
    st.session_state["auth_oauth_error"] = cb_res["error"]
    st.session_state["auth_view"] = "login"
    st.session_state["show_landing"] = False
elif oauth_code and oauth_state:
    cb_res = handle_google_oauth_callback(oauth_code, oauth_state)
    st.query_params.clear()
    if cb_res["success"]:
        complete_login_session(cb_res["user"], remember_me=True)
    else:
        st.session_state["auth_oauth_error"] = cb_res["error"]
        st.session_state["auth_view"] = "login"
        st.session_state["show_landing"] = False

# 2. Restore valid remembered session from persistent browser cookie or active state
is_authenticated = try_restore_persistent_session()

# 3. Inspect query-param navigation shortcuts (?view=login | ?view=register | ?view=landing | ?enter=app)
qp_view = (st.query_params.get("view") or "").lower().strip()
qp_enter = (st.query_params.get("enter") or "").lower().strip()

if qp_view in ("login", "register"):
    st.session_state["auth_view"] = qp_view
    st.session_state["show_landing"] = False
    st.query_params.clear()
elif qp_view == "landing":
    st.session_state["show_landing"] = True
    st.session_state["auth_view"] = None
    st.query_params.clear()
elif qp_enter == "app":
    st.query_params.clear()
    if is_authenticated:
        st.session_state["show_landing"] = False
        st.session_state["auth_view"] = None
        st.session_state["current_page"] = "Home"
    else:
        # Strict route protection: unauthenticated users MUST sign in before dashboard access
        st.session_state["show_landing"] = False
        st.session_state["auth_view"] = "login"

# 4. Returning authenticated user bypasses landing/login straight to their workspace
if is_authenticated and not st.session_state.get("show_landing", False):
    st.session_state["auth_view"] = None
elif not is_authenticated:
    if "show_landing" not in st.session_state and "auth_view" not in st.session_state:
        st.session_state["show_landing"] = True

# 5. Render unauthenticated routes (Landing Page or Login / Register)
if not is_authenticated:
    auth_view = st.session_state.get("auth_view")
    if auth_view in ("login", "register"):
        render_auth_page(mode=auth_view)
        render_particle_background(resolve_particle_profile("", is_auth=True))
        flush_pending_cookie_script()
        st.stop()
    else:
        from components.landing_page import render_landing_page

        render_landing_page()
        render_particle_background(resolve_particle_profile("", is_landing=True))
        flush_pending_cookie_script()
        st.stop()

# 6. Authenticated Workspace Shell (Existing ResearchPilot Dashboard & Tools)
css_path = Path(__file__).parent / "assets" / "styles.css"
if css_path.exists():
    # st.html routes pure <style> tags to the event container (zero vertical layout gap)
    st.html(f"<style>{css_path.read_text(encoding='utf-8')}</style>")

from components.comparison import render_comparison
from components.discover_research import render_discover_research
from components.home import render_home
from components.knowledge_graph import render_knowledge_graph
from components.literature_review import render_literature_review
from components.notebooks import render_notebooks
from components.paper_analysis import render_paper_analysis
from components.research_assistant import render_research_assistant
from components.research_library import render_research_library
from components.semantic_search import render_semantic_search
from components.settings import render_settings
from components.sidebar import render_sidebar
from components.summarizer import render_summarizer
from components.ui_helpers import normalize_page_name

ROUTES = {
    "Home": render_home,
    "Dashboard": render_home,
    "My Notebooks": render_notebooks,
    "Discover Research": render_discover_research,
    "My Sources": render_research_library,
    "Research Library": render_research_library,
    "Research Assistant": render_research_assistant,
    "Paper Analysis": render_paper_analysis,
    "AI Summarizer": render_summarizer,
    "Semantic Search": render_semantic_search,
    "Paper Comparison": render_comparison,
    "Literature Review": render_literature_review,
    "Knowledge Graph": render_knowledge_graph,
    "Settings": render_settings,
}


def main() -> None:
    page = normalize_page_name(render_sidebar())
    render_particle_background(resolve_particle_profile(page, is_landing=False))
    flush_pending_cookie_script()
    renderer = ROUTES.get(page, render_home)
    try:
        renderer()
    except Exception as exc:
        st.error(f"An unexpected error occurred while rendering **{page}**: {exc}")
        with st.expander("Technical Details"):
            st.exception(exc)


if __name__ == "__main__":
    main()
