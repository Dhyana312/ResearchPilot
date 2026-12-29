"""Tests for the reusable interactive tsParticles background component and page profiles."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

from components.particle_background import resolve_particle_profile

APP_PATH = Path(__file__).resolve().parent.parent / "app.py"
PARTICLES_JS = Path(__file__).resolve().parent.parent / "assets" / "particles.js"


def test_particle_profiles_match_page_roles():
    assert resolve_particle_profile("Home", is_landing=True) == "landing"
    assert resolve_particle_profile("Home", is_landing=False) == "dashboard"
    assert resolve_particle_profile("Discover Research", is_landing=False) == "dashboard"
    assert resolve_particle_profile("Knowledge Graph", is_landing=False) == "dashboard"
    assert resolve_particle_profile("Paper Analysis", is_landing=False) == "subtle"
    assert resolve_particle_profile("My Notebooks", is_landing=False) == "subtle"
    assert resolve_particle_profile("Settings", is_landing=False) == "subtle"


def test_particles_js_constraints_and_accessibility():
    js = PARTICLES_JS.read_text(encoding="utf-8")
    # Uses official tsParticles library with offline fallback
    assert "tsparticles" in js.lower()
    assert "mountFallbackCanvas" in js
    # Upgraded ResearchPilot color palette (royal blue, violet, cyan, light blue)
    assert "#315BDB" in js and "#8270E8" in js and "#55C6E8" in js and "#8CB8FF" in js
    # Subtle glow enabled
    assert "shadow" in js and "glowBlur" in js
    # Non-blocking pointer events & behind-content layering
    assert 'pointerEvents = "none"' in js
    assert 'zIndex = "0"' in js
    # Accessibility & performance guards
    assert "prefers-reduced-motion" in js
    assert "visibilitychange" in js
    assert "pauseOnBlur: true" in js
    assert "__rpParticles" in js  # Singleton guard across Streamlit reruns
    assert 'detectsOn: "window"' in js  # Hover/click still work despite pointer-events: none
    assert 'mode: "grab"' in js and 'mode: "repulse"' in js


def test_particle_layer_present_on_landing_and_dashboard(isolated_env):
    from services.auth_service import create_session, register_user

    def _collect_output(at_obj) -> str:
        parts = [m.value for m in at_obj.markdown]
        if hasattr(at_obj, "html"):
            parts.extend(str(getattr(h, "value", h)) for h in at_obj.html)
        return "\n".join(parts)

    # Landing page
    at = AppTest.from_file(str(APP_PATH), default_timeout=25)
    at.run()
    assert not at.exception
    out_landing = _collect_output(at)
    assert "#rp-particles-bg" in out_landing
    assert "pointer-events: none" in out_landing
    assert "z-index: 9999" in out_landing  # Modals/dropdowns stay strictly above
    assert "#FAFAFF" in out_landing

    # Authenticate to enter protected workspace
    reg = register_user("Particle Tester", "pt@test.edu", "Pass12345", "Pass12345")
    sess = create_session(reg["user"]["id"])
    at.session_state["auth_user"] = reg["user"]
    at.session_state["auth_user_id"] = reg["user"]["id"]
    at.session_state["auth_session_token"] = sess["token"]
    at.session_state["show_landing"] = False
    at.session_state["current_page"] = "Home"
    at.run()
    assert not at.exception
    out_home = _collect_output(at)
    assert "#rp-particles-bg" in out_home
    assert "pointer-events: none" in out_home

    # Focused Reading page (subtle profile)
    at.session_state["current_page"] = "Paper Analysis"
    at.run()
    assert not at.exception
