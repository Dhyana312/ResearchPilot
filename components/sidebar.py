"""Modern collapsible sidebar navigation for ResearchPilot."""

from __future__ import annotations

import streamlit as st

from components.ui_helpers import normalize_page_name
from config.settings import get_settings
from database.repositories import get_dashboard_stats

NAV_SECTIONS = [
    (
        "WORKSPACE",
        [
            ("Home", "🏠  Home"),
            ("My Notebooks", "📓  My Notebooks"),
            ("Discover Research", "🌐  Discover Research"),
            ("My Sources", "📚  My Sources"),
        ],
    ),
    (
        "AI INTELLIGENCE",
        [
            ("Research Assistant", "🤖  Research Assistant"),
            ("Paper Analysis", "🔬  Paper Analysis"),
            ("AI Summarizer", "📝  AI Summarizer"),
            ("Semantic Search", "🔎  Semantic Search"),
        ],
    ),
    (
        "RESEARCH SYNTHESIS",
        [
            ("Paper Comparison", "⚖️  Paper Comparison"),
            ("Literature Review", "📖  Literature Review"),
            ("Knowledge Graph", "🕸️  Knowledge Graph"),
        ],
    ),
    (
        "SYSTEM",
        [
            ("Settings", "⚙️  Settings"),
        ],
    ),
]


def render_sidebar() -> str:
    """Render sidebar branding, grouped navigation, and live workspace + LLM status."""
    if "current_page" not in st.session_state:
        st.session_state["current_page"] = "Home"

    current = normalize_page_name(st.session_state["current_page"])
    st.session_state["current_page"] = current

    with st.sidebar:
        st.markdown(
            """
            <div class="rp-brand-box">
                <div class="rp-brand-mark">RP</div>
                <div>
                    <div class="rp-brand-title">ResearchPilot</div>
                    <div class="rp-brand-sub">AI Research Workspace</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        for group_label, items in NAV_SECTIONS:
            st.markdown(f'<div class="rp-nav-group">{group_label}</div>', unsafe_allow_html=True)
            for page_key, label in items:
                is_active = current == page_key
                if st.button(
                    label,
                    key=f"nav_btn_{page_key.lower().replace(' ', '_')}",
                    type="primary" if is_active else "secondary",
                    width="stretch",
                ):
                    st.session_state["current_page"] = page_key
                    st.rerun()

        settings = get_settings()
        try:
            stats = get_dashboard_stats()
            paper_cnt = stats["total_papers"]
            nb_cnt = stats["total_notebooks"]
        except Exception:
            paper_cnt, nb_cnt = 0, 0

        if settings.is_llm_configured:
            from services.llm_router import get_llm_router

            snap = get_llm_router().get_status_snapshot()
            active_disp = snap.get("active_provider_display", settings.llm_provider.title())
            fb_tag = " · Failover ON" if settings.enable_auto_failover and settings.fallback_provider_list else ""
            llm_line = f"🟢 {active_disp}{fb_tag}"
        else:
            llm_line = "🟡 Local NLP Mode"

        st.markdown(
            f"""
            <div class="rp-status-pill">
                <div style="font-weight:700; color:#132038; margin-bottom:2px;">Workspace Status</div>
                <div>{llm_line}</div>
                <div style="margin-top:2px; color:#5F6F87;">{paper_cnt} source(s) • {nb_cnt} notebook(s)</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Authenticated User Profile & Logout Footer
        auth_user = st.session_state.get("auth_user")
        if auth_user:
            name = auth_user.get("full_name") or "Researcher"
            email = auth_user.get("email") or ""
            provider = (auth_user.get("auth_provider") or "email").title()
            initials = "".join(part[0].upper() for part in name.split()[:2]) or "U"
            st.markdown(
                f"""
                <div class="rp-status-pill" style="margin-top:8px; display:flex; align-items:center; gap:10px; background:#FFFFFF;">
                    <div style="width:34px;height:34px;border-radius:10px;background:linear-gradient(135deg,#315BDB,#8270E8);color:#FFFFFF;font-weight:800;font-size:13px;display:flex;align-items:center;justify-content:center;flex-shrink:0;">{initials}</div>
                    <div style="overflow:hidden;">
                        <div style="font-weight:700;color:#132038;font-size:13.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{name}</div>
                        <div style="font-size:11.5px;color:#5F6F87;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{email} · {provider}</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button("🚪  Log Out", key="sidebar_logout_btn", width="stretch"):
                from components.auth_pages import perform_logout

                perform_logout()
                st.rerun()

    return st.session_state["current_page"]
