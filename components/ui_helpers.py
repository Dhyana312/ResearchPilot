"""Shared UI design-system primitives for ResearchPilot."""

from __future__ import annotations

import html
from typing import Iterable, Optional, Sequence, Tuple

import streamlit as st

PAGE_ALIASES = {
    "Dashboard": "Home",
    "Research Library": "My Sources",
}


def normalize_page_name(page: str) -> str:
    return PAGE_ALIASES.get(page, page)


def render_page_header(title: str, subtitle: str = "", eyebrow: str = "") -> None:
    """Render an open editorial header with zero outer box clutter."""
    eyebrow_html = (
        f'<div class="rp-hero-eyebrow">{html.escape(eyebrow)}</div>' if eyebrow else ""
    )
    sub_html = f'<p class="rp-page-subtitle">{html.escape(subtitle)}</p>' if subtitle else ""
    st.markdown(
        f'<div class="rp-page-header">{eyebrow_html}<div class="rp-page-title">{html.escape(title)}</div>{sub_html}</div>',
        unsafe_allow_html=True,
    )


def render_stat_strip(items: Sequence[Tuple[str, str | int, str]]) -> None:
    """Render an open horizontal analytical bar separated by thin vertical hairlines.

    Each item is ``(label, value, footnote)``.
    """
    if not items:
        return
    cols_count = len(items)
    cells = []
    for label, value, foot in items:
        cells.append(
            f'<div class="rp-kpi-item">'
            f'<div class="rp-kpi-label">{html.escape(str(label))}</div>'
            f'<div class="rp-kpi-row">'
            f'<span class="rp-kpi-value">{html.escape(str(value))}</span>'
            f'<span class="rp-kpi-foot">{html.escape(str(foot))}</span>'
            f"</div></div>"
        )
    st.markdown(
        f'<div class="rp-kpi-strip" style="grid-template-columns:repeat({cols_count}, minmax(0, 1fr));">{"".join(cells)}</div>',
        unsafe_allow_html=True,
    )


def render_empty_state(icon: str, title: str, text: str) -> None:
    """Render an open translucent empty state with monochrome monospace badge."""
    glyph_map = {
        "📚": "LIB",
        "🌐": "API",
        "📄": "PDF",
        "📓": "NB",
        "🤖": "RAG",
        "🔬": "15F",
        "📋": "DOC",
        "📝": "SUM",
        "🔎": "HYB",
        "⚖️": "CMP",
        "📖": "REV",
        "🕸️": "KG",
        "🔍": "Q",
        "📭": "0",
    }
    badge_text = glyph_map.get(icon.strip(), icon.strip() or "RP")
    st.markdown(
        f'<div class="rp-empty"><div class="rp-empty-icon">{html.escape(badge_text)}</div>'
        f'<div class="rp-empty-title">{html.escape(title)}</div>'
        f'<div class="rp-empty-text">{html.escape(text)}</div></div>',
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
    """Show a concise status notice if no LLM provider is configured, or failover notice if active."""
    from config.settings import get_settings
    from services.llm_router import get_llm_router

    settings = get_settings()
    if not settings.is_llm_configured:
        st.info(
            "Cloud LLM generation is currently **not configured** — running in **local NLP & retrieval mode**. "
            "Configure a Gemini or Groq key in **Settings** to enable generative synthesis."
        )
        return

    snap = get_llm_router().get_status_snapshot()
    if snap.get("last_successful_provider") and snap["last_successful_provider"] != snap["primary_provider"]:
        st.warning(
            f"Automatic failover active: responding via **{snap['last_successful_provider_display']}** "
            f"(`{snap['last_successful_model']}`)."
        )


def apply_plotly_theme(fig, height: int = 340):
    """Apply uniform transparent Inter/Manrope academic styling to Plotly charts."""
    fig.update_layout(
        height=height,
        margin=dict(l=18, r=18, t=42, b=24),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color="#18243B", size=14),
        title_font=dict(size=18, color="#18243B", family="Manrope, Inter, sans-serif"),
        hoverlabel=dict(
            bgcolor="rgba(255,255,255,0.96)",
            font_size=14,
            font_color="#18243B",
            bordercolor="#D6DEEF",
        ),
    )
    fig.update_xaxes(showgrid=False, linecolor="#E2E6F2", tickfont=dict(color="#697386", size=13))
    fig.update_yaxes(gridcolor="rgba(24, 36, 59, 0.08)", zeroline=False, tickfont=dict(color="#697386", size=13))
    return fig
