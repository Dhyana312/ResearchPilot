"""Secure authentication service: bcrypt passwords, persistent hashed sessions, password reset, and Google OAuth 2.0."""

from __future__ import annotations

import hashlib
import logging
import re
import secrets
import smtplib
import urllib.parse
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Any, Dict, Optional, Tuple

import bcrypt
import requests
from sqlalchemy import func, select, update

from config.settings import get_settings
from database.connection import get_db
from database.models import (
    LiteratureReview,
    Notebook,
    OAuthState,
    Paper,
    PaperComparison,
    PasswordResetToken,
    ResearchActivity,
    User,
    UserSession,
)
from utils.helpers import safe_json_dumps

logger = logging.getLogger("researchpilot.auth")

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256((raw_token or "").encode("utf-8")).hexdigest()


def _normalize_email(email: str) -> str:
    return (email or "").strip().lower()


def hash_password(password: str) -> str:
    """Hash password with salted bcrypt (cost factor 12)."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, password_hash: Optional[str]) -> bool:
    """Constant-time bcrypt password verification."""
    if not password or not password_hash:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def validate_email_input(email: str) -> Optional[str]:
    clean = _normalize_email(email)
    if not clean:
        return "Email address is required."
    if not EMAIL_REGEX.match(clean):
        return "Please enter a valid email address."
    return None


def validate_password_input(password: str) -> Optional[str]:
    if not password or len(password) < 8:
        return "Password must be at least 8 characters long."
    if not re.search(r"[A-Za-z]", password):
        return "Password must include at least one letter."
    if not re.search(r"\d", password):
        return "Password must include at least one number."
    return None


def get_google_oauth_credentials() -> Tuple[str, str, str]:
    """Read Google OAuth credentials from environment / .env or Streamlit secrets."""
    settings = get_settings()
    cid = (settings.google_client_id or "").strip()
    csec = (settings.google_client_secret or "").strip()
    redirect = (settings.google_redirect_uri or "http://localhost:8501").strip()

    if not cid or not csec:
        try:
            import streamlit as st

            gsec = st.secrets.get("google_oauth", {})
            if isinstance(gsec, dict):
                cid = cid or str(gsec.get("client_id", "")).strip()
                csec = csec or str(gsec.get("client_secret", "")).strip()
                redirect = str(gsec.get("redirect_uri", redirect)).strip() or redirect
        except Exception:
            pass
    return cid, csec, redirect


def is_google_oauth_configured() -> bool:
    cid, csec, _ = get_google_oauth_credentials()
    return bool(cid and csec)


def register_user(
    full_name: str,
    email: str,
    password: str,
    confirm_password: str,
) -> Dict[str, Any]:
    """Validate and register a new email/password account with duplicate protection."""
    clean_name = " ".join((full_name or "").split()).strip()
    if len(clean_name) < 2:
        return {"success": False, "error": "Please enter your full name (at least 2 characters)."}

    email_err = validate_email_input(email)
    if email_err:
        return {"success": False, "error": email_err}

    pw_err = validate_password_input(password)
    if pw_err:
        return {"success": False, "error": pw_err}

    if password != confirm_password:
        return {"success": False, "error": "Passwords do not match."}

    norm_email = _normalize_email(email)
    pw_hash = hash_password(password)

    with get_db() as session:
        existing = session.scalar(select(User).where(User.email == norm_email))
        if existing:
            return {
                "success": False,
                "error": "An account with this email address already exists. Please sign in instead.",
            }

        user = User(
            full_name=clean_name[:190],
            email=norm_email,
            password_hash=pw_hash,
            auth_provider="email",
            is_active=True,
            last_login_at=_utcnow(),
        )
        session.add(user)
        session.flush()
        safe = user.to_safe_dict()

    logger.info("Registered new email user id=%s", safe["id"])
    return {"success": True, "user": safe}


def authenticate_user(email: str, password: str) -> Dict[str, Any]:
    """Verify email/password credentials and return safe user profile dict."""
    email_err = validate_email_input(email)
    if email_err:
        return {"success": False, "error": email_err}
    if not password:
        return {"success": False, "error": "Please enter your password."}

    norm_email = _normalize_email(email)
    with get_db() as session:
        user = session.scalar(select(User).where(User.email == norm_email))
        if not user or not user.is_active:
            return {"success": False, "error": "Invalid email address or password."}

        if not user.password_hash:
            return {
                "success": False,
                "error": "This account uses Google Sign-In. Please click 'Continue with Google' or reset your password.",
            }

        if not verify_password(password, user.password_hash):
            return {"success": False, "error": "Invalid email address or password."}

        user.last_login_at = _utcnow()
        safe = user.to_safe_dict()

    return {"success": True, "user": safe}


def create_session(user_id: int, remember_me: bool = True) -> Dict[str, Any]:
    """Create a persistent hashed UserSession in SQLite and return the raw cookie token."""
    settings = get_settings()
    raw_token = secrets.token_urlsafe(48)
    token_hash = _hash_token(raw_token)
    now = _utcnow()
    delta = (
        timedelta(days=int(settings.auth_session_days))
        if remember_me
        else timedelta(hours=int(settings.auth_short_session_hours))
    )
    expires_at = now + delta

    with get_db() as session:
        sess = UserSession(
            user_id=int(user_id),
            token_hash=token_hash,
            remember_me=bool(remember_me),
            created_at=now,
            expires_at=expires_at,
        )
        session.add(sess)

    return {
        "token": raw_token,
        "expires_at": expires_at,
        "max_age_seconds": int(delta.total_seconds()),
        "remember_me": bool(remember_me),
    }


def validate_session_token(raw_token: Optional[str]) -> Optional[Dict[str, Any]]:
    """Verify a session token against SQLite; returns safe user dict or None if invalid/expired."""
    if not raw_token or len(raw_token) < 20:
        return None
    token_hash = _hash_token(raw_token)
    now = _utcnow()

    with get_db() as session:
        sess = session.scalar(select(UserSession).where(UserSession.token_hash == token_hash))
        if not sess or sess.revoked_at is not None or sess.expires_at <= now:
            return None
        user = session.get(User, sess.user_id)
        if not user or not user.is_active:
            return None
        return user.to_safe_dict()


def revoke_session_token(raw_token: Optional[str]) -> bool:
    """Revoke a persistent session token cleanly on logout."""
    if not raw_token:
        return False
    token_hash = _hash_token(raw_token)
    with get_db() as session:
        sess = session.scalar(select(UserSession).where(UserSession.token_hash == token_hash))
        if not sess or sess.revoked_at is not None:
            return False
        sess.revoked_at = _utcnow()
        return True


def revoke_all_user_sessions(user_id: int) -> None:
    now = _utcnow()
    with get_db() as session:
        session.execute(
            update(UserSession)
            .where(UserSession.user_id == int(user_id), UserSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )


def _send_reset_email(to_email: str, raw_token: str) -> bool:
    settings = get_settings()
    if not settings.has_smtp:
        return False
    try:
        msg = EmailMessage()
        msg["Subject"] = "ResearchPilot — Password Reset Code"
        msg["From"] = settings.smtp_from_email or settings.smtp_user
        msg["To"] = to_email
        msg.set_content(
            f"You requested a password reset for your ResearchPilot account.\n\n"
            f"Reset code (expires in 30 minutes):\n{raw_token}\n\n"
            f"If you did not request this, you can safely ignore this email."
        )
        with smtplib.SMTP(settings.smtp_host, int(settings.smtp_port), timeout=15) as server:
            server.starttls()
            server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(msg)
        return True
    except Exception as exc:
        logger.warning("SMTP password reset delivery failed: %s", exc)
        return False


def request_password_reset(email: str) -> Dict[str, Any]:
    """Create a single-use expiring password reset token and email it if SMTP is configured."""
    email_err = validate_email_input(email)
    if email_err:
        return {"success": False, "error": email_err}

    norm_email = _normalize_email(email)
    with get_db() as session:
        user = session.scalar(select(User).where(User.email == norm_email))
        if not user:
            # Generic message prevents email enumeration
            return {
                "success": True,
                "email_sent": False,
                "message": "If an account exists for that email, a reset code has been prepared.",
            }
        raw_token = secrets.token_urlsafe(24)
        session.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=_hash_token(raw_token),
                expires_at=_utcnow() + timedelta(minutes=30),
            )
        )

    sent = _send_reset_email(norm_email, raw_token)
    if sent:
        return {
            "success": True,
            "email_sent": True,
            "message": "A password reset code has been sent to your email address.",
        }
    return {
        "success": True,
        "email_sent": False,
        "dev_reset_code": raw_token,
        "message": (
            "SMTP email is not configured in `.env`. Use the one-time reset code below "
            "(valid for 30 minutes) to complete your reset locally."
        ),
    }


def reset_password_with_token(raw_token: str, new_password: str, confirm_password: str) -> Dict[str, Any]:
    """Reset a user's password using a single-use reset token and revoke old sessions."""
    if not raw_token or not raw_token.strip():
        return {"success": False, "error": "Please enter the reset code."}
    pw_err = validate_password_input(new_password)
    if pw_err:
        return {"success": False, "error": pw_err}
    if new_password != confirm_password:
        return {"success": False, "error": "Passwords do not match."}

    token_hash = _hash_token(raw_token.strip())
    now = _utcnow()
    with get_db() as session:
        tok = session.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash))
        if not tok or tok.used_at is not None or tok.expires_at <= now:
            return {"success": False, "error": "Invalid or expired reset code."}
        user = session.get(User, tok.user_id)
        if not user:
            return {"success": False, "error": "Account not found."}
        user.password_hash = hash_password(new_password)
        tok.used_at = now
        uid = user.id

    revoke_all_user_sessions(uid)
    return {"success": True, "message": "Password updated successfully. Please sign in with your new password."}


def build_google_auth_url() -> Dict[str, Any]:
    """Build official Google OAuth 2.0 authorization URL with DB-backed CSRF state."""
    cid, csec, redirect_uri = get_google_oauth_credentials()
    if not cid or not csec:
        return {
            "success": False,
            "error": "Google OAuth is not yet configured. Add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in `.env` or Streamlit secrets (see AUTH_SETUP.md).",
        }

    state_token = secrets.token_urlsafe(32)
    with get_db() as session:
        session.add(
            OAuthState(
                state_token=state_token,
                provider="google",
                expires_at=_utcnow() + timedelta(minutes=10),
                used=False,
            )
        )

    params = {
        "client_id": cid,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state_token,
        "access_type": "offline",
        "prompt": "select_account",
    }
    return {"success": True, "url": f"{GOOGLE_AUTH_URL}?{urllib.parse.urlencode(params)}", "state": state_token}


def _map_oauth_error(err_code: str, detail: str = "") -> str:
    """Return clear, secret-free user-facing messages for Google OAuth failures."""
    code = (err_code or "").lower().strip()
    det = (detail or "").lower()
    if code == "access_denied":
        return "Google Sign-In was canceled before completion. Click 'Continue with Google' to try again."
    if "redirect_uri_mismatch" in code or "redirect_uri_mismatch" in det:
        _, _, ruri = get_google_oauth_credentials()
        return (
            f"Google OAuth redirect URI mismatch. Ensure `{ruri}` is added exactly under "
            "**Authorized redirect URIs** in Google Cloud Console."
        )
    if "invalid_client" in code or "invalid_client" in det or "unauthorized_client" in code:
        return (
            "Invalid Google OAuth credentials. Double-check `GOOGLE_CLIENT_ID` and "
            "`GOOGLE_CLIENT_SECRET` in your `.env` file."
        )
    if "invalid_grant" in code or "invalid_grant" in det:
        return "The Google authorization code expired or was already used. Please click 'Continue with Google' again."
    return "Google authentication failed while verifying your account. Please try again."


def handle_google_oauth_callback(code: str, state: str, error: str = "") -> Dict[str, Any]:
    """Verify CSRF state, exchange Google auth code server-side, and link/create user account."""
    if error:
        return {"success": False, "error": _map_oauth_error(error)}
    if not code or not state:
        return {"success": False, "error": "Missing OAuth authorization code or state parameter."}

    cid, csec, redirect_uri = get_google_oauth_credentials()
    if not cid or not csec:
        return {"success": False, "error": "Google OAuth credentials are not configured on the server."}

    now = _utcnow()
    with get_db() as session:
        st_row = session.scalar(
            select(OAuthState).where(OAuthState.state_token == state, OAuthState.provider == "google")
        )
        if not st_row or st_row.used or st_row.expires_at <= now:
            return {"success": False, "error": "Invalid or expired OAuth session state. Please try signing in again."}
        st_row.used = True

    try:
        tok_resp = requests.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": cid,
                "client_secret": csec,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
            timeout=15,
        )
        if tok_resp.status_code >= 400:
            err_json = {}
            try:
                err_json = tok_resp.json()
            except Exception:
                pass
            return {
                "success": False,
                "error": _map_oauth_error(
                    str(err_json.get("error") or ""),
                    str(err_json.get("error_description") or ""),
                ),
            }
        access_token = tok_resp.json().get("access_token")
        if not access_token:
            return {"success": False, "error": "Google did not return a valid access token."}

        info_resp = requests.get(
            GOOGLE_USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=15,
        )
        info_resp.raise_for_status()
        info = info_resp.json()
    except requests.exceptions.RequestException:
        logger.warning("Google OAuth network error during token exchange.")
        return {
            "success": False,
            "error": "Network error while contacting Google servers. Please check your connection and try again.",
        }
    except Exception as exc:
        logger.warning("Google OAuth token exchange failed: %s", type(exc).__name__)
        return {"success": False, "error": "Google authentication failed while verifying your account. Please try again."}

    email = _normalize_email(info.get("email") or "")
    google_sub = str(info.get("sub") or "").strip()
    full_name = (info.get("name") or email.split("@")[0] or "Researcher").strip()
    avatar_url = (info.get("picture") or "").strip()
    if not email or not google_sub:
        return {"success": False, "error": "Google account did not supply required email identity."}

    with get_db() as session:
        user = session.scalar(select(User).where(User.google_sub == google_sub))
        if not user:
            user = session.scalar(select(User).where(User.email == email))
        if user:
            user.google_sub = google_sub
            user.auth_provider = "google" if not user.password_hash else user.auth_provider
            if avatar_url:
                user.avatar_url = avatar_url
            user.last_login_at = _utcnow()
        else:
            user = User(
                full_name=full_name[:190],
                email=email,
                password_hash=None,
                auth_provider="google",
                google_sub=google_sub,
                avatar_url=avatar_url[:990],
                is_active=True,
                last_login_at=_utcnow(),
            )
            session.add(user)
            session.flush()
        safe = user.to_safe_dict()

    return {"success": True, "user": safe}


def update_user_profile(user_id: int, full_name: str, preferences: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    clean_name = " ".join((full_name or "").split()).strip()
    if len(clean_name) < 2:
        return {"success": False, "error": "Full name must be at least 2 characters."}
    with get_db() as session:
        user = session.get(User, int(user_id))
        if not user:
            return {"success": False, "error": "User not found."}
        user.full_name = clean_name[:190]
        if preferences is not None:
            user.preferences_json = safe_json_dumps(preferences)
        return {"success": True, "user": user.to_safe_dict()}


def count_unowned_legacy_records() -> int:
    """Count existing research records created before authentication was enabled."""
    with get_db() as session:
        p = session.scalar(select(func.count(Paper.id)).where(Paper.user_id.is_(None))) or 0
        n = session.scalar(select(func.count(Notebook.id)).where(Notebook.user_id.is_(None))) or 0
        return int(p) + int(n)


def claim_legacy_unowned_data(user_id: int) -> Dict[str, int]:
    """Assign existing pre-auth records (user_id IS NULL) to this authenticated user without deleting anything."""
    uid = int(user_id)
    with get_db() as session:
        p_res = session.execute(update(Paper).where(Paper.user_id.is_(None)).values(user_id=uid))
        n_res = session.execute(update(Notebook).where(Notebook.user_id.is_(None)).values(user_id=uid))
        c_res = session.execute(update(PaperComparison).where(PaperComparison.user_id.is_(None)).values(user_id=uid))
        r_res = session.execute(update(LiteratureReview).where(LiteratureReview.user_id.is_(None)).values(user_id=uid))
        a_res = session.execute(update(ResearchActivity).where(ResearchActivity.user_id.is_(None)).values(user_id=uid))
        return {
            "papers": p_res.rowcount or 0,
            "notebooks": n_res.rowcount or 0,
            "comparisons": c_res.rowcount or 0,
            "reviews": r_res.rowcount or 0,
            "activities": a_res.rowcount or 0,
        }
