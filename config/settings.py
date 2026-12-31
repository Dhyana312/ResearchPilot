"""Application configuration and environment management for ResearchPilot."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Dict, Optional

from dotenv import load_dotenv, set_key
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / ".env"

# Load .env if present (do not override explicit process environment variables)
if ENV_FILE.exists():
    load_dotenv(dotenv_path=ENV_FILE, override=False)


class Settings(BaseSettings):
    """Strongly-typed application settings loaded from environment / .env."""

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # App info
    app_name: str = "ResearchPilot"
    app_tagline: str = "Your intelligent workspace for academic research and knowledge discovery."

    # LLM Provider settings
    llm_provider: str = Field(default="gemini")
    gemini_api_key: str = Field(default="")
    gemini_model: str = Field(default="gemini-2.5-flash")

    groq_api_key: str = Field(default="")
    groq_model: str = Field(default="llama-3.3-70b-versatile")

    openai_api_key: str = Field(default="")
    openai_base_url: str = Field(default="https://api.openai.com/v1")
    openai_model: str = Field(default="gpt-4o-mini")

    # Multi-LLM failover & resilience settings
    enable_auto_failover: bool = Field(default=True)
    llm_fallback_order: str = Field(default="groq")
    llm_timeout_seconds: int = Field(default=60, ge=5, le=300)
    llm_max_retries: int = Field(default=1, ge=0, le=5)
    llm_cooldown_seconds: int = Field(default=60, ge=5, le=1800)

    # Embedding & Reranking models
    embedding_model: str = Field(default="all-MiniLM-L6-v2")
    reranker_model: str = Field(default="cross-encoder/ms-marco-MiniLM-L-6-v2")
    enable_reranker: bool = Field(default=True)

    # Document processing
    max_upload_size_mb: int = Field(default=50, ge=1, le=500)
    chunk_size: int = Field(default=1000, ge=200, le=4000)
    chunk_overlap: int = Field(default=200, ge=0, le=1000)

    # Storage paths
    database_url: str = Field(default=f"sqlite:///{(BASE_DIR / 'storage' / 'researchpilot.db').as_posix()}")
    upload_dir: str = Field(default="storage/uploads")
    export_dir: str = Field(default="storage/exports")
    vector_store_dir: str = Field(default="vector_store")

    # Optional academic discovery API keys / polite contact
    semantic_scholar_api_key: str = Field(default="")
    core_api_key: str = Field(default="")
    crossref_mailto: str = Field(default="researchpilot-app@example.com")

    # Authentication & Google OAuth 2.0 (never exposed to browser JS)
    google_client_id: str = Field(default="")
    google_client_secret: str = Field(default="")
    google_redirect_uri: str = Field(default="http://localhost:8501")
    auth_cookie_name: str = Field(default="rp_session")
    auth_session_days: int = Field(default=30, ge=1, le=90)
    auth_short_session_hours: int = Field(default=24, ge=1, le=168)

    # Optional SMTP for password reset email delivery
    smtp_host: str = Field(default="")
    smtp_port: int = Field(default=587)
    smtp_user: str = Field(default="")
    smtp_password: str = Field(default="")
    smtp_from_email: str = Field(default="")

    # Logging
    log_level: str = Field(default="INFO")

    @property
    def base_dir(self) -> Path:
        return BASE_DIR

    @property
    def upload_path(self) -> Path:
        p = Path(self.upload_dir)
        return p if p.is_absolute() else BASE_DIR / p

    @property
    def export_path(self) -> Path:
        p = Path(self.export_dir)
        return p if p.is_absolute() else BASE_DIR / p

    @property
    def vector_store_path(self) -> Path:
        p = Path(self.vector_store_dir)
        return p if p.is_absolute() else BASE_DIR / p

    @property
    def log_file_path(self) -> Path:
        return BASE_DIR / "storage" / "researchpilot.log"

    @property
    def resolved_database_url(self) -> str:
        url = self.database_url
        if url.startswith("sqlite:///") and not url.startswith("sqlite:///:memory:"):
            raw_path = url[len("sqlite:///"):]
            p = Path(raw_path)
            if not p.is_absolute():
                abs_path = (BASE_DIR / p).resolve()
                abs_path.parent.mkdir(parents=True, exist_ok=True)
                return f"sqlite:///{abs_path.as_posix()}"
            p.parent.mkdir(parents=True, exist_ok=True)
        return url

    @property
    def has_gemini_key(self) -> bool:
        return bool(self.gemini_api_key and self.gemini_api_key.strip())

    @property
    def has_groq_key(self) -> bool:
        return bool(self.groq_api_key and self.groq_api_key.strip())

    @property
    def has_openai_key(self) -> bool:
        return bool(self.openai_api_key and self.openai_api_key.strip())

    @property
    def has_google_oauth(self) -> bool:
        return bool(
            self.google_client_id and self.google_client_id.strip()
            and self.google_client_secret and self.google_client_secret.strip()
        )

    @property
    def has_smtp(self) -> bool:
        return bool(self.smtp_host.strip() and self.smtp_user.strip() and self.smtp_password.strip())

    @property
    def fallback_provider_list(self) -> list[str]:
        raw = (self.llm_fallback_order or "").strip()
        if not raw:
            return []
        primary = (self.llm_provider or "none").lower().strip()
        items: list[str] = []
        for token in raw.split(","):
            name = token.strip().lower()
            if name and name != primary and name not in items:
                items.append(name)
        return items

    def is_provider_configured(self, provider_name: str) -> bool:
        p = (provider_name or "").lower().strip()
        if p == "gemini":
            return self.has_gemini_key
        if p == "groq":
            return self.has_groq_key
        if p == "openai_compatible":
            return (
                self.has_openai_key
                or "localhost" in self.openai_base_url
                or "127.0.0.1" in self.openai_base_url
            )
        return False

    @property
    def is_llm_configured(self) -> bool:
        primary = (self.llm_provider or "none").lower().strip()
        if primary == "none":
            return False
        if self.is_provider_configured(primary):
            return True
        if self.enable_auto_failover:
            return any(self.is_provider_configured(fb) for fb in self.fallback_provider_list)
        return False

    def ensure_directories(self) -> None:
        self.upload_path.mkdir(parents=True, exist_ok=True)
        self.export_path.mkdir(parents=True, exist_ok=True)
        self.vector_store_path.mkdir(parents=True, exist_ok=True)
        self.log_file_path.parent.mkdir(parents=True, exist_ok=True)


_settings_instance: Optional[Settings] = None
_env_file_mtime: Optional[float] = None
_secrets_signature: Optional[tuple] = None

_GOOGLE_OAUTH_ALIASES = {
    "client_id": "GOOGLE_CLIENT_ID",
    "client_secret": "GOOGLE_CLIENT_SECRET",
    "redirect_uri": "GOOGLE_REDIRECT_URI",
}


def _sync_streamlit_secrets_to_env() -> tuple:
    """Safely mirror Streamlit secrets (st.secrets) into process env vars without overwriting explicit env values."""
    synced_keys: list[tuple[str, int]] = []
    try:
        import streamlit as st

        secrets_obj = getattr(st, "secrets", None)
        if secrets_obj is None:
            return ()
        raw_dict = secrets_obj.to_dict() if hasattr(secrets_obj, "to_dict") else dict(secrets_obj)
    except Exception:
        return ()

    if not isinstance(raw_dict, dict):
        return ()

    def _assign(env_key: str, raw_val: object) -> None:
        k_up = (env_key or "").strip().upper()
        if not k_up or raw_val is None or isinstance(raw_val, (dict, list, tuple)):
            return
        val_str = str(raw_val).strip()
        if not val_str:
            return
        if not (os.environ.get(k_up) or "").strip():
            os.environ[k_up] = val_str
        synced_keys.append((k_up, len(os.environ.get(k_up, ""))))

    for key, val in raw_dict.items():
        if isinstance(val, dict):
            sec_low = str(key).strip().lower()
            for sub_k, sub_v in val.items():
                sub_low = str(sub_k).strip().lower()
                if sec_low in ("google_oauth", "google", "oauth") and sub_low in _GOOGLE_OAUTH_ALIASES:
                    _assign(_GOOGLE_OAUTH_ALIASES[sub_low], sub_v)
                else:
                    _assign(str(sub_k), sub_v)
        else:
            _assign(str(key), val)

    return tuple(sorted(synced_keys))


def _current_env_mtime() -> Optional[float]:
    try:
        return ENV_FILE.stat().st_mtime if ENV_FILE.exists() else None
    except OSError:
        return None


def get_settings() -> Settings:
    """Return cached Settings instance, auto-reloading if .env or st.secrets was updated."""
    global _settings_instance, _env_file_mtime, _secrets_signature
    mtime = _current_env_mtime()
    sec_sig = _sync_streamlit_secrets_to_env()
    if _settings_instance is None:
        if ENV_FILE.exists():
            load_dotenv(dotenv_path=ENV_FILE, override=False)
        _settings_instance = Settings()
        _settings_instance.ensure_directories()
        _env_file_mtime = mtime
        _secrets_signature = sec_sig
    elif (
        (mtime is not None and _env_file_mtime is not None and mtime != _env_file_mtime)
        or (sec_sig and sec_sig != _secrets_signature)
    ):
        # Pick up newly added keys in .env or st.secrets without wiping explicit process overrides
        if ENV_FILE.exists():
            load_dotenv(dotenv_path=ENV_FILE, override=False)
        _settings_instance = Settings()
        _settings_instance.ensure_directories()
        _env_file_mtime = mtime
        _secrets_signature = sec_sig
    return _settings_instance


def reload_settings(load_env_file: bool = True) -> Settings:
    """Reload settings from environment and optionally .env / st.secrets (env vars take precedence)."""
    global _settings_instance, _env_file_mtime, _secrets_signature
    sec_sig = ()
    if load_env_file:
        if ENV_FILE.exists():
            load_dotenv(dotenv_path=ENV_FILE, override=False)
        sec_sig = _sync_streamlit_secrets_to_env()
    _settings_instance = Settings()
    _settings_instance.ensure_directories()
    _env_file_mtime = _current_env_mtime()
    _secrets_signature = sec_sig
    return _settings_instance


def save_env_values(updates: Dict[str, str]) -> None:
    """Persist selected configuration updates to .env safely without exposing keys in UI logs."""
    if not ENV_FILE.exists():
        ENV_FILE.write_text("# ResearchPilot Environment Configuration\n", encoding="utf-8")
    for key, value in updates.items():
        clean_val = "" if value is None else str(value).strip()
        set_key(str(ENV_FILE), key, clean_val, quote_mode="never")
        os.environ[key] = clean_val
    reload_settings()


def configure_logging() -> logging.Logger:
    """Configure root application logger writing to both file and console."""
    settings = get_settings()
    logger = logging.getLogger("researchpilot")
    if logger.handlers:
        return logger

    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    logger.setLevel(level)
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    try:
        fh = logging.FileHandler(settings.log_file_path, encoding="utf-8")
        fh.setLevel(level)
        fh.setFormatter(formatter)
        logger.addHandler(fh)
    except OSError:
        pass

    ch = logging.StreamHandler()
    ch.setLevel(level)
    ch.setFormatter(formatter)
    logger.addHandler(ch)
    return logger
