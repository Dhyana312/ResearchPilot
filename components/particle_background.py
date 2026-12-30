"""Reusable interactive tsParticles background component for ResearchPilot."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import streamlit as st

ParticleProfile = Literal["landing", "auth", "dashboard", "subtle"]

_ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
_PARTICLES_JS_PATH = _ASSETS_DIR / "particles.js"

# Clean #FAFAFF academic SaaS canvas backgrounds with subtle royal-blue/violet aura
_PROFILE_BACKGROUNDS = {
    "landing": (
        "radial-gradient(ellipse 65% 48% at 80% 14%, rgba(130, 112, 232, 0.12), transparent 64%),"
        "radial-gradient(ellipse 55% 42% at 12% 18%, rgba(49, 91, 219, 0.10), transparent 62%),"
        "radial-gradient(ellipse 48% 36% at 54% 88%, rgba(85, 198, 232, 0.09), transparent 60%),"
        "#FAFAFF"
    ),
    "auth": (
        "radial-gradient(ellipse 58% 44% at 84% 16%, rgba(130, 112, 232, 0.11), transparent 62%),"
        "radial-gradient(ellipse 54% 40% at 14% 82%, rgba(85, 198, 232, 0.10), transparent 60%),"
        "#FAFAFF"
    ),
    "dashboard": (
        "radial-gradient(circle at 86% 8%, rgba(130, 112, 232, 0.065), transparent 38%),"
        "radial-gradient(circle at 14% 22%, rgba(49, 91, 219, 0.055), transparent 40%),"
        "radial-gradient(circle at 52% 92%, rgba(85, 198, 232, 0.045), transparent 42%),"
        "#FAFAFF"
    ),
    "subtle": (
        "radial-gradient(circle at 88% 10%, rgba(130, 112, 232, 0.045), transparent 36%),"
        "#FAFAFF"
    ),
}

_DASHBOARD_PAGES = {"Home", "Dashboard", "Discover Research", "Knowledge Graph"}


def resolve_particle_profile(page_name: str, is_landing: bool = False, is_auth: bool = False) -> ParticleProfile:
    """Choose the appropriate visual intensity profile for the active view."""
    if is_landing:
        return "landing"
    if is_auth:
        return "auth"
    if page_name in _DASHBOARD_PAGES:
        return "dashboard"
    return "subtle"


def _build_layer_css(profile: ParticleProfile) -> str:
    bg = _PROFILE_BACKGROUNDS[profile]
    return f"""
<style>
#rp-particles-bg {{
    position: fixed !important;
    inset: 0 !important;
    width: 100vw !important;
    height: 100vh !important;
    z-index: 0 !important;
    pointer-events: none !important;
    background: {bg} !important;
    overflow: hidden !important;
}}

/* Let the particle layer show delicately behind transparent app shells without blocking UI */
.stApp,
[data-testid="stAppViewContainer"],
[data-testid="stMain"],
.main {{
    background: transparent !important;
}}

[data-testid="stAppViewContainer"] > section,
.main .block-container,
.rp-lp-root {{
    position: relative !important;
    z-index: 1 !important;
}}

/* Keep sidebar, popovers, dropdowns, modals, and tooltips strictly above particles */
section[data-testid="stSidebar"] {{
    z-index: 20 !important;
}}

[data-baseweb="popover"],
[data-baseweb="menu"],
[role="dialog"],
[data-testid="stModal"] {{
    z-index: 9999 !important;
}}
</style>
"""


def render_particle_background(profile: ParticleProfile = "subtle") -> None:
    """Mount or switch the singleton interactive tsParticles background behind the page."""
    safe_profile: ParticleProfile = profile if profile in _PROFILE_BACKGROUNDS else "subtle"
    js_code = ""
    if _PARTICLES_JS_PATH.exists():
        js_code = _PARTICLES_JS_PATH.read_text(encoding="utf-8")

    # Route pure <style> through st.html so Streamlit places it in the event container (0px layout gap)
    st.html(_build_layer_css(safe_profile))

    # Execute tsParticles config directly in document (NOT iframed) so it spans full viewport
    if js_code:
        payload = f"""
<script>
{js_code}
if (typeof window.rpMountParticles === "function") {{
    window.rpMountParticles("{safe_profile}");
}}
</script>
"""
        st.html(payload, unsafe_allow_javascript=True)
