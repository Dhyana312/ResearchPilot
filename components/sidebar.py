"""Compact Linear-inspired sidebar navigation for ResearchPilot."""

from __future__ import annotations

import html

import streamlit as st

from components.ui_helpers import normalize_page_name
from config.settings import get_settings
from database.repositories import get_dashboard_stats

NAV_SECTIONS = [
    (
        "WORKSPACE",
        [
            ("Home", "Home", ":material/home:"),
            ("My Notebooks", "My Notebooks", ":material/book_2:"),
            ("Discover Research", "Discover Research", ":material/travel_explore:"),
            ("My Sources", "My Sources", ":material/library_books:"),
        ],
    ),
    (
        "INTELLIGENCE",
        [
            ("Research Assistant", "Research Assistant", ":material/psychology:"),
            ("Paper Analysis", "Paper Analysis", ":material/biotech:"),
            ("AI Summarizer", "AI Summarizer", ":material/summarize:"),
            ("Semantic Search", "Semantic Search", ":material/manage_search:"),
        ],
    ),
    (
        "SYNTHESIS",
        [
            ("Paper Comparison", "Paper Comparison", ":material/compare_arrows:"),
            ("Literature Review", "Literature Review", ":material/menu_book:"),
            ("Knowledge Graph", "Knowledge Graph", ":material/hub:"),
        ],
    ),
    (
        "SYSTEM",
        [
            ("Settings", "Settings", ":material/settings:"),
        ],
    ),
]


def render_sidebar() -> str:
    """Render compact translucent sidebar navigation, live status, and user profile."""
    if "current_page" not in st.session_state:
        st.session_state["current_page"] = "Home"

    current = normalize_page_name(st.session_state["current_page"])
    st.session_state["current_page"] = current

    with st.sidebar:
        st.markdown(
            '<div class="rp-brand-box">'
            '<div class="rp-brand-mark" aria-hidden="true">'
            '<svg width="20" height="20" viewBox="0 0 24 24" fill="none">'
            '<circle cx="12" cy="5" r="2.2" fill="#FFFFFF"/>'
            '<circle cx="5.5" cy="17.5" r="2.2" fill="#55C6E8"/>'
            '<circle cx="18.5" cy="17.5" r="2.2" fill="#FFFFFF"/>'
            '<path d="M12 7.2L6.6 15.6M12 7.2L17.4 15.6M7.7 17.5H16.3" stroke="#FFFFFF" stroke-width="1.8" stroke-linecap="round"/>'
            "</svg></div>"
            '<div style="min-width:0;">'
            '<div class="rp-brand-title">ResearchPilot</div>'
            '<div class="rp-brand-sub">Academic Workspace</div>'
            "</div></div>",
            unsafe_allow_html=True,
        )

        for group_label, items in NAV_SECTIONS:
            st.markdown(f'<div class="rp-nav-group">{group_label}</div>', unsafe_allow_html=True)
            for page_key, label, icon_name in items:
                is_active = current == page_key
                if st.button(
                    label,
                    icon=icon_name,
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
            short_disp = active_disp.replace("Google ", "").strip()
            fb_tag = " · Failover" if settings.enable_auto_failover and settings.fallback_provider_list else ""
            dot_color = "#10B981"
            llm_line = f"{html.escape(short_disp)}{html.escape(fb_tag)}"
        else:
            dot_color = "#8270E8"
            llm_line = "Local NLP Engine"

        src_lbl = "source" if paper_cnt == 1 else "sources"
        nb_lbl = "notebook" if nb_cnt == 1 else "notebooks"
        st.markdown(
            f'<div class="rp-sidebar-meta">'
            f'<div class="rp-sidebar-meta-row">'
            f'<span class="rp-live-dot" style="background:{dot_color};"></span>'
            f'<span class="rp-sidebar-llm">{llm_line}</span>'
            f"</div>"
            f'<div class="rp-sidebar-counts">{paper_cnt} {src_lbl} · {nb_cnt} {nb_lbl}</div>'
            f"</div>",
            unsafe_allow_html=True,
        )

        # Authenticated User Profile & Sign Out Footer
        auth_user = st.session_state.get("auth_user")
        if auth_user:
            name = auth_user.get("full_name") or "Researcher"
            email = auth_user.get("email") or ""
            provider = (auth_user.get("auth_provider") or "email").title()
            initials = "".join(part[0].upper() for part in name.split()[:2]) or "U"
            st.markdown(
                f'<div class="rp-profile-row">'
                f'<div class="rp-profile-avatar">{html.escape(initials)}</div>'
                f'<div style="min-width:0; flex:1;">'
                f'<div class="rp-profile-name">{html.escape(name)}</div>'
                f'<div class="rp-profile-email">{html.escape(email)} · {html.escape(provider)}</div>'
                f"</div></div>",
                unsafe_allow_html=True,
            )
            if st.button("Sign out", icon=":material/logout:", key="sidebar_logout_btn", width="stretch"):
                from components.auth_pages import perform_logout

                perform_logout()
                st.rerun()

    return st.session_state["current_page"]
