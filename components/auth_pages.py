"""Premium Login & Registration pages with bcrypt auth, persistent cookies, password reset, and real Google OAuth."""

from __future__ import annotations

import html
import textwrap
from typing import Optional

import streamlit as st

from config.settings import get_settings
from services.auth_service import (
    authenticate_user,
    build_google_auth_url,
    create_session,
    is_google_oauth_configured,
    register_user,
    request_password_reset,
    reset_password_with_token,
    revoke_session_token,
    validate_session_token,
)

AUTH_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Manrope:wght@600;700;800&display=swap');

section[data-testid="stSidebar"],
[data-testid="stSidebarCollapsedControl"],
header[data-testid="stHeader"],
#MainMenu,
footer {
    display: none !important;
    visibility: hidden !important;
}

.main .block-container {
    max-width: 1080px !important;
    padding-top: 2.8rem !important;
    padding-bottom: 3rem !important;
}

.rp-auth-brand {
    display: flex;
    align-items: center;
    gap: 11px;
    margin-bottom: 22px;
    text-decoration: none !important;
}

.rp-auth-logo {
    width: 40px;
    height: 40px;
    border-radius: 12px;
    background: linear-gradient(135deg, #315BDB 0%, #8270E8 62%, #55C6E8 100%);
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 8px 18px rgba(49, 91, 219, 0.25);
    flex-shrink: 0;
}

.rp-auth-brand-name {
    font-family: 'Manrope', 'Inter', sans-serif;
    font-size: 21px;
    font-weight: 800;
    color: #132038;
    letter-spacing: -0.028em;
}

.rp-auth-heading {
    font-family: 'Manrope', 'Inter', sans-serif;
    font-size: 32px;
    font-weight: 800;
    color: #132038;
    letter-spacing: -0.03em;
    margin: 0 0 6px 0;
    line-height: 1.18;
}

.rp-auth-sub {
    font-size: 15.5px;
    color: #556680;
    margin: 0 0 22px 0;
    line-height: 1.5;
}

.rp-auth-side-panel {
    background: linear-gradient(145deg, rgba(255,255,255,0.92) 0%, rgba(239,243,254,0.90) 58%, rgba(234,248,253,0.88) 100%);
    border: 1px solid #D8E2F5;
    border-radius: 22px;
    padding: 36px 34px;
    box-shadow: 0 18px 46px rgba(49, 91, 219, 0.08);
    height: 100%;
}

.rp-auth-side-title {
    font-family: 'Manrope', 'Inter', sans-serif;
    font-size: 28px;
    font-weight: 800;
    color: #132038;
    letter-spacing: -0.028em;
    line-height: 1.2;
    margin: 14px 0 12px 0;
}

.rp-auth-side-grad {
    background: linear-gradient(110deg, #315BDB 0%, #8270E8 60%, #55C6E8 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}

.rp-auth-perk {
    display: flex;
    gap: 12px;
    align-items: flex-start;
    margin-top: 16px;
}

.rp-auth-perk-dot {
    width: 24px;
    height: 24px;
    border-radius: 8px;
    background: #EEF2FD;
    color: #315BDB;
    font-size: 13px;
    font-weight: 800;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    margin-top: 2px;
}

.rp-auth-perk-title {
    font-size: 14.5px;
    font-weight: 700;
    color: #132038;
}

.rp-auth-perk-desc {
    font-size: 13.5px;
    color: #556680;
    line-height: 1.45;
}

.rp-auth-divider {
    display: flex;
    align-items: center;
    gap: 12px;
    margin: 16px 0;
    color: #7D8BA1;
    font-size: 13px;
    font-weight: 600;
}

.rp-auth-divider::before,
.rp-auth-divider::after {
    content: "";
    flex: 1;
    height: 1px;
    background: #E2E8F3;
}

.rp-google-btn {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 10px;
    width: 100%;
    padding: 11px 16px;
    border-radius: 11px;
    background: #FFFFFF;
    border: 1px solid #D3DCEF;
    color: #1F2F49 !important;
    text-decoration: none !important;
    font-size: 15px;
    font-weight: 600;
    box-shadow: 0 2px 6px rgba(19, 32, 56, 0.04);
    transition: all 0.16s ease;
    box-sizing: border-box;
}

.rp-google-btn:hover {
    background: #F6F8FE;
    border-color: #9FB2DF;
    transform: translateY(-1px);
    box-shadow: 0 6px 14px rgba(49, 91, 219, 0.09);
}

.main .stButton > button[kind="primary"] {
    background: linear-gradient(135deg, #315BDB 0%, #8270E8 100%) !important;
    border: none !important;
    color: #FFFFFF !important;
    border-radius: 11px !important;
    min-height: 44px !important;
    font-size: 15.5px !important;
    font-weight: 600 !important;
    box-shadow: 0 6px 18px rgba(49, 91, 219, 0.25) !important;
}

.main .stButton > button[kind="secondary"] {
    background: #FFFFFF !important;
    border: 1px solid #D3DCEF !important;
    color: #253651 !important;
    border-radius: 11px !important;
    min-height: 42px !important;
    font-size: 14.5px !important;
    font-weight: 600 !important;
}

.stTextInput > div > div > input {
    border-radius: 11px !important;
    min-height: 46px !important;
    border: 1px solid #D3DCEF !important;
    background: #FFFFFF !important;
    font-size: 15.5px !important;
}

div[data-testid="stVerticalBlockBorderWrapper"] {
    background: rgba(255, 255, 255, 0.94) !important;
    backdrop-filter: blur(14px);
    border: 1px solid #DCE4F5 !important;
    border-radius: 22px !important;
    padding: 26px 28px !important;
    box-shadow: 0 18px 46px rgba(49, 91, 219, 0.09) !important;
}
</style>
"""

_LOGO_SVG = (
    '<svg width="21" height="21" viewBox="0 0 24 24" fill="none" '
    'stroke="#FFFFFF" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">'
    '<circle cx="12" cy="5" r="2.2"/><circle cx="5.5" cy="17.5" r="2.2"/>'
    '<circle cx="18.5" cy="17.5" r="2.2"/>'
    '<path d="M10.8 6.8 6.7 15.6M13.2 6.8l4.1 8.8M7.7 17.5h8.6"/></svg>'
)

_GOOGLE_SVG = (
    '<svg width="18" height="18" viewBox="0 0 48 48">'
    '<path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"/>'
    '<path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z"/>'
    '<path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z"/>'
    '<path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"/></svg>'
)


def read_session_cookie() -> Optional[str]:
    """Read the persistent session token cookie via Streamlit 1.69 st.context.cookies."""
    cookie_name = get_settings().auth_cookie_name
    try:
        return st.context.cookies.get(cookie_name)
    except Exception:
        return None


def queue_set_cookie(token: str, max_age_seconds: int) -> None:
    """Queue setting the browser session cookie securely on the next rendered page."""
    st.session_state["_rp_pending_cookie"] = ("set", token, int(max_age_seconds))


def queue_clear_cookie() -> None:
    """Queue clearing the browser session cookie on the next rendered page."""
    st.session_state["_rp_pending_cookie"] = ("clear", "", 0)


def flush_pending_cookie_script() -> None:
    """Emit minimal cookie sync JS (runs once per auth transition, never exposes secrets)."""
    action = st.session_state.pop("_rp_pending_cookie", None)
    if not action:
        return
    mode, token, max_age = action
    cookie_name = get_settings().auth_cookie_name
    if mode == "set" and token:
        script = f"""
<script>
(function() {{
  var sec = location.protocol === "https:" ? "; Secure" : "";
  document.cookie = "{cookie_name}=" + encodeURIComponent("{token}") + "; Path=/; Max-Age={int(max_age)}; SameSite=Lax" + sec;
}})();
</script>
"""
    else:
        script = f"""
<script>
(function() {{
  document.cookie = "{cookie_name}=; Path=/; Max-Age=0; SameSite=Lax";
}})();
</script>
"""
    st.html(script, unsafe_allow_javascript=True)


def complete_login_session(user: dict, remember_me: bool = True) -> None:
    """Create persistent server-side UserSession, populate session_state, and queue cookie."""
    sess = create_session(user["id"], remember_me=remember_me)
    st.session_state["auth_user"] = user
    st.session_state["auth_user_id"] = int(user["id"])
    st.session_state["auth_session_token"] = sess["token"]
    st.session_state["auth_view"] = None
    st.session_state["show_landing"] = False
    st.session_state["current_page"] = "Home"
    queue_set_cookie(sess["token"], sess["max_age_seconds"])


def perform_logout() -> None:
    """Revoke server-side session token, clear session_state, queue cookie wipe, return to Landing."""
    tok = st.session_state.get("auth_session_token") or read_session_cookie()
    if tok:
        revoke_session_token(tok)
    for k in list(st.session_state.keys()):
        if k.startswith(("auth_", "rag_", "nb_", "cmp_", "lit_", "disc_", "hybrid_", "selected_paper_id")):
            st.session_state.pop(k, None)
    st.session_state["show_landing"] = True
    st.session_state["auth_view"] = None
    st.session_state["current_page"] = "Home"
    queue_clear_cookie()


def try_restore_persistent_session() -> bool:
    """Restore an authenticated user session from session_state or persistent browser cookie."""
    if st.session_state.get("auth_user") and st.session_state.get("auth_session_token"):
        # Re-validate lightly against SQLite so revoked/expired sessions fail cleanly
        user = validate_session_token(st.session_state.get("auth_session_token"))
        if user:
            st.session_state["auth_user"] = user
            st.session_state["auth_user_id"] = int(user["id"])
            return True
        st.session_state.pop("auth_user", None)
        st.session_state.pop("auth_user_id", None)
        st.session_state.pop("auth_session_token", None)
        return False

    cookie_token = read_session_cookie()
    if not cookie_token:
        return False

    user = validate_session_token(cookie_token)
    if user:
        st.session_state["auth_user"] = user
        st.session_state["auth_user_id"] = int(user["id"])
        st.session_state["auth_session_token"] = cookie_token
        return True
    return False


def _render_side_showcase() -> None:
    html_block = f"""
<div class="rp-auth-side-panel">
<div class="rp-auth-brand">
<div class="rp-auth-logo">{_LOGO_SVG}</div>
<span class="rp-auth-brand-name">ResearchPilot</span>
</div>
<div class="rp-auth-side-title">
Your personal <span class="rp-auth-side-grad">AI research</span> knowledge workspace.
</div>
<p style="font-size:15px; color:#556680; line-height:1.58; margin:0 0 18px 0;">
Sign in to continue your private notebooks, uploaded PDFs, saved discoveries, literature reviews, and multi-LLM analyses.
</p>
<div class="rp-auth-perk">
<div class="rp-auth-perk-dot">&#10003;</div>
<div>
<div class="rp-auth-perk-title">Private, Persistent Workspace</div>
<div class="rp-auth-perk-desc">All papers, notebooks, summaries, and comparisons stay tied securely to your account.</div>
</div>
</div>
<div class="rp-auth-perk">
<div class="rp-auth-perk-dot">&#10003;</div>
<div>
<div class="rp-auth-perk-title">Evidence-Grounded AI</div>
<div class="rp-auth-perk-desc">Hybrid BM25 + vector search with page-level citations and resilient Gemini &amp; Groq failover.</div>
</div>
</div>
<div class="rp-auth-perk">
<div class="rp-auth-perk-dot">&#10003;</div>
<div>
<div class="rp-auth-perk-title">Global Scholarly Discovery</div>
<div class="rp-auth-perk-desc">Search OpenAlex, Crossref, arXiv, Semantic Scholar, and PubMed in parallel.</div>
</div>
</div>
</div>
"""
    st.markdown("\n".join(line.lstrip() for line in textwrap.dedent(html_block).splitlines()), unsafe_allow_html=True)


def _render_google_button(label: str, key_suffix: str) -> None:
    st.markdown('<div class="rp-auth-divider">or continue with</div>', unsafe_allow_html=True)
    if is_google_oauth_configured():
        out = build_google_auth_url()
        if out["success"]:
            st.markdown(
                f'<a href="{html.escape(out["url"])}" target="_self" class="rp-google-btn">{_GOOGLE_SVG}<span>{html.escape(label)}</span></a>',
                unsafe_allow_html=True,
            )
            return
    if st.button(f"G   {label}", key=f"auth_google_info_{key_suffix}", width="stretch"):
        st.info(
            "Real Google OAuth 2.0 is ready to activate — add **`GOOGLE_CLIENT_ID`** and "
            "**`GOOGLE_CLIENT_SECRET`** to your `.env` file or `.streamlit/secrets.toml` "
            "(see **AUTH_SETUP.md** for the exact Google Cloud Console steps)."
        )


def render_auth_page(mode: str = "login") -> None:
    """Render either the Login or Create Account authentication view."""
    st.markdown(AUTH_CSS, unsafe_allow_html=True)

    # Top back link
    bc1, _ = st.columns([1.4, 5.0])
    with bc1:
        if st.button("← Back to Home", key=f"auth_back_home_{mode}", width="stretch"):
            st.session_state["show_landing"] = True
            st.session_state["auth_view"] = None
            st.rerun()

    left, right = st.columns([1.05, 1.05], gap="large")
    with left:
        _render_side_showcase()

    with right:
        with st.container(border=True):
            oauth_err = st.session_state.pop("auth_oauth_error", None)
            if oauth_err:
                st.error(oauth_err)

            if mode == "login":
                st.markdown(
                    '<div class="rp-auth-heading">Welcome Back</div>'
                    '<p class="rp-auth-sub">Sign in to access your ResearchPilot workspace.</p>',
                    unsafe_allow_html=True,
                )
                email = st.text_input("Email address", placeholder="you@university.edu", key="login_email")
                pw_col1, pw_col2 = st.columns([4.0, 1.1])
                show_pw = st.session_state.get("login_show_pw", False)
                with pw_col1:
                    password = st.text_input(
                        "Password",
                        type="default" if show_pw else "password",
                        placeholder="Enter your password",
                        key="login_password",
                    )
                with pw_col2:
                    st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
                    if st.button("Hide" if show_pw else "Show", key="login_toggle_pw", width="stretch"):
                        st.session_state["login_show_pw"] = not show_pw
                        st.rerun()

                remember_me = st.checkbox("Remember me for 30 days", value=True, key="login_remember_me")

                if st.button("Sign In", type="primary", width="stretch", key="login_submit_btn"):
                    res = authenticate_user(email, password)
                    if res["success"]:
                        complete_login_session(res["user"], remember_me=remember_me)
                        st.rerun()
                    else:
                        st.error(res["error"])

                _render_google_button("Continue with Google", "login")

                st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)
                with st.expander("Forgot password?", expanded=False):
                    rp_email = st.text_input("Account email", value=email, key="reset_req_email")
                    if st.button("Send Reset Code", key="reset_req_btn", width="stretch"):
                        r_out = request_password_reset(rp_email)
                        if r_out["success"]:
                            st.info(r_out["message"])
                            if r_out.get("dev_reset_code"):
                                st.code(r_out["dev_reset_code"], language="text")
                        else:
                            st.error(r_out["error"])

                    code_in = st.text_input("Reset code", key="reset_code_in")
                    new_pw = st.text_input("New password (8+ chars, letter + number)", type="password", key="reset_new_pw")
                    new_pw2 = st.text_input("Confirm new password", type="password", key="reset_new_pw2")
                    if st.button("Update Password", key="reset_apply_btn", width="stretch"):
                        up_out = reset_password_with_token(code_in, new_pw, new_pw2)
                        if up_out["success"]:
                            st.success(up_out["message"])
                        else:
                            st.error(up_out["error"])

                st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
                if st.button("New to ResearchPilot? Create an Account", width="stretch", key="login_go_register"):
                    st.session_state["auth_view"] = "register"
                    st.session_state["show_landing"] = False
                    st.rerun()

            else:
                st.markdown(
                    '<div class="rp-auth-heading">Create Account</div>'
                    '<p class="rp-auth-sub">Start your private AI-powered academic research workspace.</p>',
                    unsafe_allow_html=True,
                )
                full_name = st.text_input("Full name", placeholder="Dr. Maya Rao", key="reg_full_name")
                email = st.text_input("Email address", placeholder="you@university.edu", key="reg_email")
                show_pw = st.session_state.get("reg_show_pw", False)
                rc1, rc2 = st.columns([4.0, 1.1])
                with rc1:
                    password = st.text_input(
                        "Password",
                        type="default" if show_pw else "password",
                        placeholder="Min 8 characters, letter + number",
                        key="reg_password",
                    )
                with rc2:
                    st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
                    if st.button("Hide" if show_pw else "Show", key="reg_toggle_pw", width="stretch"):
                        st.session_state["reg_show_pw"] = not show_pw
                        st.rerun()
                confirm_pw = st.text_input(
                    "Confirm password",
                    type="default" if show_pw else "password",
                    placeholder="Re-enter your password",
                    key="reg_confirm_pw",
                )

                if st.button("Create Account", type="primary", width="stretch", key="reg_submit_btn"):
                    res = register_user(full_name, email, password, confirm_pw)
                    if res["success"]:
                        complete_login_session(res["user"], remember_me=True)
                        st.rerun()
                    else:
                        st.error(res["error"])

                _render_google_button("Continue with Google", "register")

                st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)
                if st.button("Already have an account? Sign In", width="stretch", key="reg_go_login"):
                    st.session_state["auth_view"] = "login"
                    st.session_state["show_landing"] = False
                    st.rerun()
