"""Unified LLM provider implementations (Gemini, Groq, OpenAI-compatible) and error taxonomy."""

from __future__ import annotations

import logging
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Sequence

import requests

logger = logging.getLogger("researchpilot.llm.providers")

PROVIDER_DISPLAY_NAMES: Dict[str, str] = {
    "gemini": "Google Gemini",
    "groq": "Groq",
    "openai_compatible": "OpenAI-Compatible",
    "none": "Disabled",
}


class LLMErrorCategory(str, Enum):
    """Normalized classification of LLM request outcomes for retry/failover decisions."""

    NONE = "none"
    RATE_LIMIT = "rate_limit"
    QUOTA_EXHAUSTED = "quota_exhausted"
    AUTH_ERROR = "auth_error"
    INVALID_MODEL = "invalid_model"
    SERVER_ERROR = "server_error"
    NETWORK_ERROR = "network_error"
    TIMEOUT = "timeout"
    INVALID_INPUT = "invalid_input"
    NOT_CONFIGURED = "not_configured"
    UNKNOWN = "unknown"


# Categories eligible for same-provider retry before failing over
RETRYABLE_CATEGORIES = {
    LLMErrorCategory.RATE_LIMIT,
    LLMErrorCategory.SERVER_ERROR,
    LLMErrorCategory.NETWORK_ERROR,
    LLMErrorCategory.TIMEOUT,
}

# Categories eligible for automatic failover to backup providers
FAILOVER_CATEGORIES = {
    LLMErrorCategory.RATE_LIMIT,
    LLMErrorCategory.QUOTA_EXHAUSTED,
    LLMErrorCategory.AUTH_ERROR,
    LLMErrorCategory.INVALID_MODEL,
    LLMErrorCategory.SERVER_ERROR,
    LLMErrorCategory.NETWORK_ERROR,
    LLMErrorCategory.TIMEOUT,
    LLMErrorCategory.NOT_CONFIGURED,
}

# Categories that should trigger temporary provider cooldown
COOLDOWN_CATEGORIES = {
    LLMErrorCategory.RATE_LIMIT,
    LLMErrorCategory.QUOTA_EXHAUSTED,
    LLMErrorCategory.AUTH_ERROR,
    LLMErrorCategory.INVALID_MODEL,
    LLMErrorCategory.SERVER_ERROR,
    LLMErrorCategory.NETWORK_ERROR,
    LLMErrorCategory.TIMEOUT,
}


@dataclass
class LLMResponse:
    """Standardized response envelope returned by providers and the centralized LLMRouter."""

    success: bool
    text: str = ""
    provider: str = "none"
    model: str = ""
    latency_ms: int = 0
    error: Optional[str] = None
    error_category: LLMErrorCategory = LLMErrorCategory.NONE
    status_code: Optional[int] = None
    is_retryable: bool = False
    should_failover: bool = False
    failover_used: bool = False
    fallback_from: Optional[str] = None
    attempts: List[Dict[str, Any]] = field(default_factory=list)


def sanitize_error_message(message: str, secrets: Sequence[str] = ()) -> str:
    """Scrub API keys and bearer tokens from any error string before logging or display."""
    cleaned = str(message or "").strip()
    for secret in secrets:
        s = (secret or "").strip()
        if s and len(s) >= 6 and s in cleaned:
            cleaned = cleaned.replace(s, "[REDACTED]")
    # Generic token patterns (Google AIza..., Groq gsk_..., OpenAI sk-...)
    cleaned = re.sub(r"\bAIza[0-9A-Za-z\-_]{12,}\b", "[REDACTED]", cleaned)
    cleaned = re.sub(r"\bgsk_[0-9A-Za-z\-_]{12,}\b", "[REDACTED]", cleaned)
    cleaned = re.sub(r"\bsk-[0-9A-Za-z\-_]{12,}\b", "[REDACTED]", cleaned)
    cleaned = re.sub(r"(Bearer\s+)[A-Za-z0-9\-\._~\+\/]+=*", r"\1[REDACTED]", cleaned, flags=re.I)
    return cleaned


def _extract_status_code(exc: Exception) -> Optional[int]:
    for attr in ("status_code", "code", "http_status"):
        val = getattr(exc, attr, None)
        if isinstance(val, int) and 100 <= val <= 599:
            return val
    resp = getattr(exc, "response", None)
    if resp is not None:
        sc = getattr(resp, "status_code", None)
        if isinstance(sc, int) and 100 <= sc <= 599:
            return sc
    msg = str(exc)
    m = re.search(r"\b(400|401|403|404|408|422|429|500|502|503|504)\b", msg)
    if m:
        return int(m.group(1))
    return None


def classify_provider_error(exc: Exception, status_code: Optional[int] = None) -> tuple[LLMErrorCategory, Optional[int]]:
    """Classify an SDK or HTTP exception into a normalized LLMErrorCategory."""
    code = status_code if status_code is not None else _extract_status_code(exc)
    msg = str(exc).lower()
    exc_name = type(exc).__name__.lower()

    # Local timeout / network exceptions
    if "timeout" in exc_name or isinstance(exc, TimeoutError) or code == 408 or "timed out" in msg or "deadline exceeded" in msg:
        return LLMErrorCategory.TIMEOUT, code
    if (
        isinstance(exc, (ConnectionError, OSError))
        or "connection" in exc_name
        or "apiconnectionerror" in exc_name
        or "connecterror" in exc_name
        or "name or service not known" in msg
        or "failed to establish a new connection" in msg
        or "network" in msg
    ):
        return LLMErrorCategory.NETWORK_ERROR, code

    # Quota exhaustion vs transient rate limit
    if any(
        tok in msg
        for tok in (
            "resource_exhausted",
            "insufficient_quota",
            "quota exceeded",
            "exceeded your current quota",
            "billing",
            "credits exhausted",
            "daily limit",
            "tokens per day",
        )
    ):
        return LLMErrorCategory.QUOTA_EXHAUSTED, code or 429

    if code == 429 or "rate limit" in msg or "ratelimit" in exc_name or "too many requests" in msg or "rpm" in msg:
        return LLMErrorCategory.RATE_LIMIT, code or 429

    # Auth errors
    if code in (401, 403) or any(
        tok in msg
        for tok in (
            "invalid api key",
            "api_key_invalid",
            "api key not valid",
            "unauthorized",
            "authentication",
            "permission denied",
            "forbidden",
            "invalid_api_key",
        )
    ):
        return LLMErrorCategory.AUTH_ERROR, code

    # Invalid / deprecated model
    if code == 404 or any(
        tok in msg
        for tok in (
            "model_not_found",
            "model not found",
            "does not exist",
            "is not found for api version",
            "decommissioned",
            "unsupported model",
        )
    ):
        return LLMErrorCategory.INVALID_MODEL, code

    # Server errors (5xx)
    if code in (500, 502, 503, 504) or any(
        tok in msg
        for tok in ("internal server error", "service unavailable", "bad gateway", "overloaded", "server error")
    ):
        return LLMErrorCategory.SERVER_ERROR, code

    # Bad user request / invalid input (do NOT failover unnecessarily)
    if code in (400, 422) or any(
        tok in msg for tok in ("bad request", "invalid argument", "invalid_request", "context length", "prompt cannot be empty")
    ):
        return LLMErrorCategory.INVALID_INPUT, code

    return LLMErrorCategory.UNKNOWN, code


def build_error_response(
    provider: str,
    model: str,
    category: LLMErrorCategory,
    message: str,
    latency_ms: int = 0,
    status_code: Optional[int] = None,
) -> LLMResponse:
    """Create a standardized failed LLMResponse with retry/failover flags set from category."""
    return LLMResponse(
        success=False,
        text="",
        provider=provider,
        model=model,
        latency_ms=latency_ms,
        error=message,
        error_category=category,
        status_code=status_code,
        is_retryable=category in RETRYABLE_CATEGORIES,
        should_failover=category in FAILOVER_CATEGORIES,
    )


def format_short_error(category: LLMErrorCategory, status_code: Optional[int] = None) -> str:
    """Return a concise, human-readable status message for monitoring logs."""
    labels = {
        LLMErrorCategory.RATE_LIMIT: "Rate limit reached (HTTP 429)",
        LLMErrorCategory.QUOTA_EXHAUSTED: "Quota exhausted",
        LLMErrorCategory.AUTH_ERROR: "Authentication failed (invalid or unauthorized API key)",
        LLMErrorCategory.INVALID_MODEL: "Invalid or unavailable model",
        LLMErrorCategory.SERVER_ERROR: f"Server error (HTTP {status_code or '5xx'})",
        LLMErrorCategory.NETWORK_ERROR: "Network connection error",
        LLMErrorCategory.TIMEOUT: "Request timed out",
        LLMErrorCategory.INVALID_INPUT: "Invalid request input",
        LLMErrorCategory.NOT_CONFIGURED: "API key not configured",
        LLMErrorCategory.UNKNOWN: "Unexpected provider error",
    }
    return labels.get(category, "Request failed")


class BaseLLMProvider(ABC):
    """Common interface implemented by every LLM provider."""

    provider_name: str = "base"
    display_name: str = "Base Provider"
    model: str = ""

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True if credentials/config exist for this provider."""

    @abstractmethod
    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 2048,
        json_mode: bool = False,
    ) -> LLMResponse:
        """Execute a text generation call and return a standardized LLMResponse."""

    def test_connection(self) -> LLMResponse:
        """Run a lightweight connectivity & auth check."""
        return self.generate(
            prompt="Reply with exactly: OK",
            system_prompt="You are a health check responder.",
            temperature=0.0,
            max_tokens=128,
        )


class GeminiLLMProvider(BaseLLMProvider):
    """Google Gemini API provider powered by the official google-genai SDK."""

    provider_name = "gemini"
    display_name = "Google Gemini"

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-2.5-flash",
        timeout_seconds: int = 60,
    ) -> None:
        self.api_key = (api_key or "").strip()
        self.model = (model or "gemini-2.5-flash").strip()
        self.timeout_seconds = max(5, int(timeout_seconds))

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 2048,
        json_mode: bool = False,
    ) -> LLMResponse:
        if not self.is_configured():
            return build_error_response(
                provider=self.provider_name,
                model=self.model,
                category=LLMErrorCategory.NOT_CONFIGURED,
                message="Google Gemini API key is not configured.",
            )
        if not prompt or not str(prompt).strip():
            return build_error_response(
                provider=self.provider_name,
                model=self.model,
                category=LLMErrorCategory.INVALID_INPUT,
                message="Prompt cannot be empty.",
            )

        t0 = time.perf_counter()
        try:
            from google import genai
            from google.genai import types

            http_opts = types.HttpOptions(timeout=self.timeout_seconds * 1000)
            client = genai.Client(api_key=self.api_key, http_options=http_opts)
            config_kwargs: Dict[str, Any] = {
                "temperature": temperature,
                "max_output_tokens": max_tokens,
            }
            if system_prompt:
                config_kwargs["system_instruction"] = system_prompt
            if json_mode:
                config_kwargs["response_mime_type"] = "application/json"

            config = types.GenerateContentConfig(**config_kwargs)
            response = client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=config,
            )
            latency_ms = int((time.perf_counter() - t0) * 1000)
            text = (getattr(response, "text", None) or "").strip()
            if not text:
                return build_error_response(
                    provider=self.provider_name,
                    model=self.model,
                    category=LLMErrorCategory.SERVER_ERROR,
                    message="Google Gemini returned an empty response.",
                    latency_ms=latency_ms,
                )
            return LLMResponse(
                success=True,
                text=text,
                provider=self.provider_name,
                model=self.model,
                latency_ms=latency_ms,
            )
        except Exception as exc:
            latency_ms = int((time.perf_counter() - t0) * 1000)
            category, code = classify_provider_error(exc)
            clean_msg = sanitize_error_message(str(exc), secrets=[self.api_key])
            short = format_short_error(category, code)
            logger.warning("Gemini request failed [%s]: %s", category.value, clean_msg[:220])
            return build_error_response(
                provider=self.provider_name,
                model=self.model,
                category=category,
                message=f"Google Gemini – {short}: {clean_msg[:260]}",
                latency_ms=latency_ms,
                status_code=code,
            )


class GroqLLMProvider(BaseLLMProvider):
    """Groq API provider powered by the official groq Python SDK."""

    provider_name = "groq"
    display_name = "Groq"

    def __init__(
        self,
        api_key: str,
        model: str = "llama-3.3-70b-versatile",
        timeout_seconds: int = 60,
    ) -> None:
        self.api_key = (api_key or "").strip()
        self.model = (model or "llama-3.3-70b-versatile").strip()
        self.timeout_seconds = max(5, int(timeout_seconds))

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 2048,
        json_mode: bool = False,
    ) -> LLMResponse:
        if not self.is_configured():
            return build_error_response(
                provider=self.provider_name,
                model=self.model,
                category=LLMErrorCategory.NOT_CONFIGURED,
                message="Groq API key is not configured.",
            )
        if not prompt or not str(prompt).strip():
            return build_error_response(
                provider=self.provider_name,
                model=self.model,
                category=LLMErrorCategory.INVALID_INPUT,
                message="Prompt cannot be empty.",
            )

        t0 = time.perf_counter()
        try:
            from groq import Groq

            client = Groq(
                api_key=self.api_key,
                timeout=float(self.timeout_seconds),
                max_retries=0,  # Router owns retry/failover policy consistently
            )
            messages: List[Dict[str, str]] = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})

            req_kwargs: Dict[str, Any] = {
                "model": self.model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
            if json_mode:
                req_kwargs["response_format"] = {"type": "json_object"}

            completion = client.chat.completions.create(**req_kwargs)
            latency_ms = int((time.perf_counter() - t0) * 1000)
            choices = getattr(completion, "choices", None) or []
            text = ""
            if choices and getattr(choices[0], "message", None):
                text = (choices[0].message.content or "").strip()
            if not text:
                return build_error_response(
                    provider=self.provider_name,
                    model=self.model,
                    category=LLMErrorCategory.SERVER_ERROR,
                    message="Groq returned an empty response.",
                    latency_ms=latency_ms,
                )
            return LLMResponse(
                success=True,
                text=text,
                provider=self.provider_name,
                model=self.model,
                latency_ms=latency_ms,
            )
        except Exception as exc:
            latency_ms = int((time.perf_counter() - t0) * 1000)
            category, code = classify_provider_error(exc)
            clean_msg = sanitize_error_message(str(exc), secrets=[self.api_key])
            short = format_short_error(category, code)
            logger.warning("Groq request failed [%s]: %s", category.value, clean_msg[:220])
            return build_error_response(
                provider=self.provider_name,
                model=self.model,
                category=category,
                message=f"Groq – {short}: {clean_msg[:260]}",
                latency_ms=latency_ms,
                status_code=code,
            )


class OpenAICompatibleProvider(BaseLLMProvider):
    """Generic OpenAI-compatible HTTP provider (OpenAI, Ollama, LM Studio)."""

    provider_name = "openai_compatible"
    display_name = "OpenAI-Compatible"

    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str,
        timeout_seconds: int = 60,
    ) -> None:
        self.api_key = (api_key or "").strip()
        self.base_url = (base_url or "https://api.openai.com/v1").rstrip("/")
        self.model = (model or "gpt-4o-mini").strip()
        self.timeout_seconds = max(5, int(timeout_seconds))

    def is_configured(self) -> bool:
        return bool(self.api_key) or ("localhost" in self.base_url) or ("127.0.0.1" in self.base_url)

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 2048,
        json_mode: bool = False,
    ) -> LLMResponse:
        if not self.is_configured():
            return build_error_response(
                provider=self.provider_name,
                model=self.model,
                category=LLMErrorCategory.NOT_CONFIGURED,
                message="API key is not configured for OpenAI-compatible provider.",
            )
        if not prompt or not str(prompt).strip():
            return build_error_response(
                provider=self.provider_name,
                model=self.model,
                category=LLMErrorCategory.INVALID_INPUT,
                message="Prompt cannot be empty.",
            )

        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        messages: List[Dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        t0 = time.perf_counter()
        try:
            resp = requests.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json=payload,
                timeout=self.timeout_seconds,
            )
            resp.raise_for_status()
            data = resp.json()
            latency_ms = int((time.perf_counter() - t0) * 1000)
            text = data["choices"][0]["message"]["content"].strip()
            return LLMResponse(
                success=True,
                text=text,
                provider=self.provider_name,
                model=self.model,
                latency_ms=latency_ms,
            )
        except Exception as exc:
            latency_ms = int((time.perf_counter() - t0) * 1000)
            category, code = classify_provider_error(exc)
            clean_msg = sanitize_error_message(str(exc), secrets=[self.api_key])
            short = format_short_error(category, code)
            logger.warning("OpenAI-compatible request failed [%s]: %s", category.value, clean_msg[:220])
            return build_error_response(
                provider=self.provider_name,
                model=self.model,
                category=category,
                message=f"OpenAI-Compatible – {short}: {clean_msg[:260]}",
                latency_ms=latency_ms,
                status_code=code,
            )


class NullLLMProvider(BaseLLMProvider):
    """Disabled provider used when LLM generation is intentionally turned off."""

    provider_name = "none"
    display_name = "Disabled"
    model = ""

    def is_configured(self) -> bool:
        return False

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 2048,
        json_mode: bool = False,
    ) -> LLMResponse:
        return build_error_response(
            provider="none",
            model="",
            category=LLMErrorCategory.NOT_CONFIGURED,
            message="Cloud LLM generation is disabled. Enable Google Gemini or Groq in Settings.",
        )
