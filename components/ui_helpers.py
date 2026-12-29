"""Shared UI helpers for readable academic SaaS rendering, routing, and Plotly theming."""

from __future__ import annotations

import html
from typing import Iterable, Optional

import streamlit as st

PAGE_ALIASES = {
    "Dashboard": "Home",
    "Research Library": "My Sources",
}


def normalize_page_name(page: str) -> str:
    return PAGE_ALIASES.get(page, page)


def render_page_header(title: str, subtitle: str = "", eyebrow: str = "") -> None:
    eyebrow_html = (
        f'<div class="rp-hero-eyebrow">{html.escape(eyebrow)}</div>' if eyebrow else ""
    )
    sub_html = f'<p class="rp-page-subtitle">{html.escape(subtitle)}</p>' if subtitle else ""
    st.markdown(
        f"""
        <div class="rp-page-header">
            {eyebrow_html}
            <div class="rp-page-title">{html.escape(title)}</div>
            {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_empty_state(icon: str, title: str, text: str) -> None:
    st.markdown(
        f"""
        <div class="rp-empty">
            <div class="rp-empty-icon">{icon}</div>
            <div class="rp-empty-title">{html.escape(title)}</div>
            <div class="rp-empty-text">{html.escape(text)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def status_badge(status: str) -> str:
    s = (status or "").lower()
    mapping = {
        "completed": ("Completed", "rp-badge-success"),
        "processing": ("Processing", "rp-badge-info"),
        "pending": ("Pending", "rp-badge-neutral"),
        "needs_ocr": ("Needs OCR", "rp-badge-warn"),
        "failed": ("Failed", "rp-badge-danger"),
        "indexed": ("Indexed", "rp-badge-accent"),
        "analyzed": ("Analyzed", "rp-badge-violet"),
        "open_access": ("Open Access", "rp-badge-success"),
        "discovered": ("Discovered", "rp-badge-violet"),
    }
    label, cls = mapping.get(s, (status.title() or "Unknown", "rp-badge-neutral"))
    return f'<span class="rp-badge {cls}">{html.escape(label)}</span>'


def render_chips(items: Iterable[str], badge_class: str = "rp-badge-info") -> str:
    parts = [
        f'<span class="rp-badge {badge_class}">{html.escape(str(item))}</span>'
        for item in items
        if str(item).strip()
    ]
    return "".join(parts)


def navigate_to(
    page: str,
    paper_id: Optional[int] = None,
    search_query: Optional[str] = None,
    trigger_search: bool = False,
    notebook_id: Optional[int] = None,
) -> None:
    """Safely navigate between ResearchPilot views with optional context payload."""
    st.session_state["current_page"] = normalize_page_name(page)
    if paper_id is not None:
        st.session_state["selected_paper_id"] = int(paper_id)
    if search_query is not None:
        st.session_state["prefill_search_query"] = search_query
    if trigger_search:
        st.session_state["trigger_auto_search"] = True
    if notebook_id is not None:
        st.session_state["active_notebook_id"] = int(notebook_id)
    st.rerun()


def render_llm_notice() -> None:
    """Show a clear notice if no LLM provider is configured, or failover notice if active."""
    from config.settings import get_settings
    from services.llm_router import get_llm_router

    settings = get_settings()
    if not settings.is_llm_configured:
        st.info(
            "Cloud LLM generation is currently **not configured**. ResearchPilot is running in "
            "**local NLP & retrieval mode**. Add a Gemini or Groq API key in **Settings** to enable generative AI synthesis."
        )
        return

    snap = get_llm_router().get_status_snapshot()
    if snap.get("last_successful_provider") and snap["last_successful_provider"] != snap["primary_provider"]:
        st.warning(
            f"Automatic failover active: responding via **{snap['last_successful_provider_display']}** "
            f"(`{snap['last_successful_model']}`) because the primary provider was temporarily unavailable."
        )


def apply_plotly_theme(fig, height: int = 310):
    """Apply clean, large-font light academic styling to Plotly charts."""
    fig.update_layout(
        height=height,
        margin=dict(l=16, r=16, t=34, b=20),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color="#132038", size=14),
        title_font=dict(size=16, color="#132038", family="Manrope, Inter, sans-serif"),
        hoverlabel=dict(bgcolor="#FFFFFF", font_size=14, font_color="#132038", bordercolor="#CBD5E7"),
    )
    fig.update_xaxes(showgrid=False, linecolor="#E4E9F2", tickfont=dict(color="#4A5B75", size=13))
    fig.update_yaxes(gridcolor="#EEF2F7", zeroline=False, tickfont=dict(color="#4A5B75", size=13))
    return fig
