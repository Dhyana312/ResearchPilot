"""Comprehensive tests for bcrypt auth, persistent sessions, Google OAuth, password reset, routing, and user data isolation."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

from sqlalchemy import select
from streamlit.testing.v1 import AppTest

from database.connection import get_db
from database.models import User, UserSession
from database.repositories import (
    create_notebook,
    get_dashboard_stats,
    list_notebooks,
    list_papers,
    save_discovered_paper,
)
from services.auth_service import (
    authenticate_user,
    build_google_auth_url,
    claim_legacy_unowned_data,
    count_unowned_legacy_records,
    create_session,
    handle_google_oauth_callback,
    register_user,
    request_password_reset,
    reset_password_with_token,
    revoke_session_token,
    validate_session_token,
)

APP_PATH = Path(__file__).resolve().parent.parent / "app.py"


def test_registration_bcrypt_and_duplicate_protection(isolated_env):
    # Invalid inputs
    assert register_user("A", "bad-email", "Pass1234", "Pass1234")["success"] is False
    assert register_user("Alice", "alice@test.edu", "short1", "short1")["success"] is False
    assert register_user("Alice", "alice@test.edu", "NoDigitsHere", "NoDigitsHere")["success"] is False
    assert register_user("Alice", "alice@test.edu", "Pass1234", "Mismatch1")["success"] is False

    # Valid registration
    res = register_user("Dr. Alice Rao", "Alice@Test.edu", "SecurePass123", "SecurePass123")
    assert res["success"] is True
    assert res["user"]["email"] == "alice@test.edu"
    assert "password_hash" not in res["user"]

    # Verify salted bcrypt hash stored in DB (never plaintext)
    with get_db() as session:
        u = session.scalar(select(User).where(User.email == "alice@test.edu"))
        assert u is not None
        assert u.password_hash != "SecurePass123"
        assert u.password_hash.startswith("$2b$")

    # Duplicate email blocked
    dup = register_user("Alice Clone", "alice@test.edu", "SecurePass123", "SecurePass123")
    assert dup["success"] is False
    assert "already exists" in dup["error"].lower()


def test_login_session_persistence_expiry_and_logout(isolated_env):
    reg = register_user("Bob Patel", "bob@test.edu", "Research99", "Research99")
    assert reg["success"] is True

    # Invalid password rejected
    assert authenticate_user("bob@test.edu", "WrongPass99")["success"] is False

    # Valid login
    auth = authenticate_user("bob@test.edu", "Research99")
    assert auth["success"] is True

    # Create remembered session (raw token never stored in DB)
    sess = create_session(auth["user"]["id"], remember_me=True)
    with get_db() as session:
        db_sess = session.scalar(select(UserSession).where(UserSession.user_id == auth["user"]["id"]))
        assert db_sess is not None
        assert db_sess.token_hash != sess["token"]
        assert len(db_sess.token_hash) == 64

    # Validate active session (simulates returning user after refresh)
    restored = validate_session_token(sess["token"])
    assert restored is not None and restored["email"] == "bob@test.edu"

    # Logout revokes session
    assert revoke_session_token(sess["token"]) is True
    assert validate_session_token(sess["token"]) is None

    # Expired session rejected
    s2 = create_session(auth["user"]["id"], remember_me=False)
    with get_db() as session:
        db_s2 = session.scalar(select(UserSession).where(UserSession.user_id == auth["user"]["id"], UserSession.revoked_at.is_(None)))
        db_s2.expires_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=5)
    assert validate_session_token(s2["token"]) is None


def test_password_reset_single_use_and_revokes_sessions(isolated_env):
    reg = register_user("Cara Lin", "cara@test.edu", "OldPass123", "OldPass123")
    uid = reg["user"]["id"]
    old_sess = create_session(uid, remember_me=True)

    req = request_password_reset("cara@test.edu")
    assert req["success"] is True
    code = req["dev_reset_code"]

    ok = reset_password_with_token(code, "NewPass456", "NewPass456")
    assert ok["success"] is True

    # Prior sessions revoked, token cannot be reused
    assert validate_session_token(old_sess["token"]) is None
    assert reset_password_with_token(code, "Another789", "Another789")["success"] is False
    assert authenticate_user("cara@test.edu", "OldPass123")["success"] is False
    assert authenticate_user("cara@test.edu", "NewPass456")["success"] is True


def test_google_oauth_csrf_state_and_mocked_callback(isolated_env, monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "fake-client-id.apps.googleusercontent.com")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "fake-server-secret")
    monkeypatch.setenv("GOOGLE_REDIRECT_URI", "http://localhost:8501")

    from config.settings import reload_settings

    reload_settings(load_env_file=False)

    url_out = build_google_auth_url()
    assert url_out["success"] is True
    assert "accounts.google.com/o/oauth2/v2/auth" in url_out["url"]
    assert "fake-server-secret" not in url_out["url"]  # Secret NEVER in URL

    # Invalid CSRF state rejected
    bad = handle_google_oauth_callback("abc", "wrong-state")
    assert bad["success"] is False

    # Valid mocked OAuth token exchange & userinfo
    tok_resp = MagicMock()
    tok_resp.status_code = 200
    tok_resp.raise_for_status.return_value = None
    tok_resp.json.return_value = {"access_token": "mock_access_tok"}

    info_resp = MagicMock()
    info_resp.raise_for_status.return_value = None
    info_resp.json.return_value = {
        "sub": "google-sub-12345",
        "email": "maya@gmail.com",
        "name": "Maya Research",
        "picture": "https://example.com/avatar.png",
    }

    with (
        patch("services.auth_service.requests.post", return_value=tok_resp),
        patch("services.auth_service.requests.get", return_value=info_resp),
    ):
        cb = handle_google_oauth_callback("good_code", url_out["state"])
    assert cb["success"] is True
    assert cb["user"]["email"] == "maya@gmail.com"
    assert cb["user"]["auth_provider"] == "google"

    # Replaying same state token is blocked
    replay = handle_google_oauth_callback("good_code", url_out["state"])
    assert replay["success"] is False

    # Clear user-friendly error when user denies consent or redirect URI mismatches
    denied = handle_google_oauth_callback("", "", error="access_denied")
    assert denied["success"] is False and "canceled" in denied["error"].lower()

    url_out2 = build_google_auth_url()
    bad_tok = MagicMock()
    bad_tok.status_code = 400
    bad_tok.json.return_value = {"error": "redirect_uri_mismatch", "error_description": "mismatch"}
    with patch("services.auth_service.requests.post", return_value=bad_tok):
        mm = handle_google_oauth_callback("bad_code", url_out2["state"])
    assert mm["success"] is False and "redirect uri mismatch" in mm["error"].lower()


def test_real_env_google_oauth_url_generation_no_secret_leak(isolated_env):
    """Ensure live Google OAuth keys are cleanly detected when read from .env (never printing secrets)."""
    from config.settings import reload_settings
    from services.auth_service import get_google_oauth_credentials

    # Clear monkeypatched blanks temporarily just to check if .env carries real keys
    import os
    os.environ.pop("GOOGLE_CLIENT_ID", None)
    os.environ.pop("GOOGLE_CLIENT_SECRET", None)
    reload_settings(load_env_file=True)
    cid, csec, ruri = get_google_oauth_credentials()
    if cid and csec:
        out = build_google_auth_url()
        assert out["success"] is True
        assert out["url"].startswith("https://accounts.google.com/o/oauth2/v2/auth?")
        assert csec not in out["url"]
        assert "redirect_uri=" in out["url"]


def test_user_data_isolation_and_legacy_claim(isolated_env):
    # Pre-auth legacy record (user_id=None)
    legacy_nb = create_notebook("Legacy Pre-Auth", "Before login", user_id=None)
    assert count_unowned_legacy_records() == 1

    u1 = register_user("User One", "u1@test.edu", "Alpha1234", "Alpha1234")["user"]
    u2 = register_user("User Two", "u2@test.edu", "Beta12345", "Beta12345")["user"]

    # User 1 creates private notebook & saves paper
    create_notebook("User1 Private NB", "Secret notes", user_id=u1["id"])
    import streamlit as st

    with patch.dict(st.session_state, {"auth_user_id": u1["id"]}, clear=False):
        save_discovered_paper(
            {
                "title": "User One Private Paper",
                "authors": ["User One"],
                "year": 2025,
                "doi": "10.9999/u1.2025",
                "abstract": "Private abstract",
                "sources": ["OpenAlex"],
            },
            notebook_id=None,
        )

    assert len(list_notebooks(user_id=u1["id"])) == 1
    assert len(list_papers(user_id=u1["id"])) == 1
    assert get_dashboard_stats(user_id=u1["id"])["total_papers"] == 1

    # User 2 CANNOT see User 1's data
    assert len(list_notebooks(user_id=u2["id"])) == 0
    assert len(list_papers(user_id=u2["id"])) == 0
    assert get_dashboard_stats(user_id=u2["id"])["total_papers"] == 0

    # User 1 claims legacy record safely
    claimed = claim_legacy_unowned_data(u1["id"])
    assert claimed["notebooks"] == 1
    assert count_unowned_legacy_records() == 0
    assert any(n["id"] == legacy_nb.id for n in list_notebooks(user_id=u1["id"]))


def test_unauthenticated_dashboard_route_is_blocked(isolated_env):
    at = AppTest.from_file(str(APP_PATH), default_timeout=25)
    at.query_params["enter"] = "app"
    at.run()
    assert not at.exception
    # Must redirect strictly to Login screen, NOT expose Home dashboard
    md = "\n".join(m.value for m in at.markdown)
    assert "Welcome Back" in md
    assert "Search, analyze, and synthesize literature." not in md


def test_authenticated_user_enters_dashboard(isolated_env):
    reg = register_user("Demo User", "demo@test.edu", "DemoPass1", "DemoPass1")
    sess = create_session(reg["user"]["id"], remember_me=True)

    at = AppTest.from_file(str(APP_PATH), default_timeout=25)
    at.session_state["auth_user"] = reg["user"]
    at.session_state["auth_user_id"] = reg["user"]["id"]
    at.session_state["auth_session_token"] = sess["token"]
    at.session_state["show_landing"] = False
    at.session_state["current_page"] = "Home"
    at.run()
    assert not at.exception
    md = "\n".join(m.value for m in at.markdown)
    assert "Search, analyze, and synthesize literature." in md
    assert "Demo User" in md
