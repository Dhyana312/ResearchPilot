"""Centralized Multi-LLM Router with retries, automatic failover, cooldown/recovery, and safe monitoring."""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Deque, Dict, List, Optional

from config.settings import get_settings
from services.llm_providers import (
    COOLDOWN_CATEGORIES,
    PROVIDER_DISPLAY_NAMES,
    BaseLLMProvider,
    GeminiLLMProvider,
    GroqLLMProvider,
    LLMErrorCategory,
    LLMResponse,
    OpenAICompatibleProvider,
    build_error_response,
    format_short_error,
)

logger = logging.getLogger("researchpilot.llm.router")


@dataclass
class ProviderHealth:
    """Mutable runtime health, cooldown, and telemetry state for one provider."""

    provider_name: str
    display_name: str
    model: str = ""
    configured: bool = False
    consecutive_failures: int = 0
    cooldown_until: float = 0.0
    total_requests: int = 0
    total_successes: int = 0
    total_failures: int = 0
    last_latency_ms: Optional[int] = None
    last_status: str = "Untested"
    last_error_summary: str = ""
    last_checked_at: Optional[str] = None

    def is_in_cooldown(self, now: float) -> bool:
        return self.cooldown_until > now

    def cooldown_remaining_seconds(self, now: float) -> int:
        if self.cooldown_until <= now:
            return 0
        return int(round(self.cooldown_until - now))

    def availability_label(self, now: float) -> str:
        if not self.configured:
            return "Not Configured"
        if self.is_in_cooldown(now):
            return f"Cooldown ({self.cooldown_remaining_seconds(now)}s)"
        if self.last_status == "Available":
            return "Available"
        if self.last_status == "Unavailable":
            return "Unavailable"
        return "Ready"


@dataclass
class ProviderActivityEvent:
    """Non-sensitive monitoring record (never stores API keys or prompt/research content)."""

    timestamp: str
    provider: str
    display_name: str
    model: str
    event_type: str  # success | error | failover | cooldown | recovery | connection_test
    message: str
    latency_ms: Optional[int] = None
    error_category: Optional[str] = None


def _now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().strftime("%H:%M:%S")


class LLMRouter:
    """Routes LLM calls across primary & backup providers with automatic failover and cooldown."""

    def __init__(
        self,
        providers: Optional[Dict[str, BaseLLMProvider]] = None,
        primary_provider: Optional[str] = None,
        fallback_order: Optional[List[str]] = None,
        enable_failover: Optional[bool] = None,
        max_retries: Optional[int] = None,
        cooldown_seconds: Optional[int] = None,
        clock: Callable[[], float] = time.monotonic,
        sleep_fn: Callable[[float], None] = time.sleep,
        max_events: int = 80,
    ) -> None:
        self._lock = threading.RLock()
        self._custom_providers = providers is not None
        self._providers: Dict[str, BaseLLMProvider] = providers or {}
        self._primary_override = primary_provider
        self._fallback_override = fallback_order
        self._failover_override = enable_failover
        self._max_retries_override = max_retries
        self._cooldown_override = cooldown_seconds
        self._clock = clock
        self._sleep = sleep_fn

        self._health: Dict[str, ProviderHealth] = {}
        self._events: Deque[ProviderActivityEvent] = deque(maxlen=max_events)
        self._last_successful_provider: Optional[str] = None
        self._last_successful_model: Optional[str] = None
        self._last_active_provider: Optional[str] = None
        self._last_failover_summary: Optional[str] = None
        self._total_failovers: int = 0

        self._sync_config_locked()

    def _sync_config_locked(self) -> None:
        """Refresh provider instances from Settings when using live config (preserving health state)."""
        settings = get_settings()
        if not self._custom_providers:
            self._providers = {
                "gemini": GeminiLLMProvider(
                    api_key=settings.gemini_api_key,
                    model=settings.gemini_model,
                    timeout_seconds=settings.llm_timeout_seconds,
                ),
                "groq": GroqLLMProvider(
                    api_key=settings.groq_api_key,
                    model=settings.groq_model,
                    timeout_seconds=settings.llm_timeout_seconds,
                ),
                "openai_compatible": OpenAICompatibleProvider(
                    api_key=settings.openai_api_key,
                    base_url=settings.openai_base_url,
                    model=settings.openai_model,
                    timeout_seconds=settings.llm_timeout_seconds,
                ),
            }

        for name, prov in self._providers.items():
            h = self._health.get(name)
            if h is None:
                h = ProviderHealth(
                    provider_name=name,
                    display_name=PROVIDER_DISPLAY_NAMES.get(name, name.title()),
                    model=getattr(prov, "model", ""),
                    configured=prov.is_configured(),
                )
                self._health[name] = h
            else:
                h.model = getattr(prov, "model", "")
                h.configured = prov.is_configured()

    @property
    def primary_provider_name(self) -> str:
        with self._lock:
            if self._primary_override is not None:
                return self._primary_override.lower().strip()
            return (get_settings().llm_provider or "gemini").lower().strip()

    @property
    def enable_auto_failover(self) -> bool:
        with self._lock:
            if self._failover_override is not None:
                return bool(self._failover_override)
            return bool(get_settings().enable_auto_failover)

    @property
    def fallback_order(self) -> List[str]:
        with self._lock:
            primary = self.primary_provider_name
            if self._fallback_override is not None:
                raw_list = [x.lower().strip() for x in self._fallback_override]
            else:
                raw_list = get_settings().fallback_provider_list
            return [p for p in raw_list if p and p != primary and p in self._providers]

    @property
    def max_retries(self) -> int:
        with self._lock:
            if self._max_retries_override is not None:
                return max(0, int(self._max_retries_override))
            return max(0, int(get_settings().llm_max_retries))

    @property
    def cooldown_seconds(self) -> int:
        with self._lock:
            if self._cooldown_override is not None:
                return max(1, int(self._cooldown_override))
            return max(5, int(get_settings().llm_cooldown_seconds))

    def get_execution_order(self) -> List[str]:
        """Return ordered provider names respecting primary, failover flag, and fallback list."""
        with self._lock:
            self._sync_config_locked()
            primary = self.primary_provider_name
            if primary == "none":
                return []
            order: List[str] = []
            if primary in self._providers:
                order.append(primary)
            if self.enable_auto_failover:
                for fb in self.fallback_order:
                    if fb not in order:
                        order.append(fb)
            return order

    def is_any_available(self) -> bool:
        """Return True if at least one provider in the active routing chain is configured."""
        with self._lock:
            self._sync_config_locked()
            return any(
                self._providers[name].is_configured()
                for name in self.get_execution_order()
                if name in self._providers
            )

    def _record_event_locked(
        self,
        provider: str,
        model: str,
        event_type: str,
        message: str,
        latency_ms: Optional[int] = None,
        error_category: Optional[str] = None,
    ) -> None:
        ev = ProviderActivityEvent(
            timestamp=_now_iso(),
            provider=provider,
            display_name=PROVIDER_DISPLAY_NAMES.get(provider, provider.title()),
            model=model,
            event_type=event_type,
            message=message,
            latency_ms=latency_ms,
            error_category=error_category,
        )
        self._events.appendleft(ev)
        logger.info("LLM event [%s] %s (%s): %s", event_type, ev.display_name, model or "-", message)

    def _record_success_locked(
        self,
        name: str,
        model: str,
        latency_ms: int,
        was_recovering: bool = False,
        event_type: str = "success",
    ) -> None:
        h = self._health[name]
        h.total_requests += 1
        h.total_successes += 1
        h.consecutive_failures = 0
        h.cooldown_until = 0.0
        h.last_latency_ms = latency_ms
        h.last_status = "Available"
        h.last_error_summary = ""
        h.last_checked_at = _now_iso()

        self._last_successful_provider = name
        self._last_successful_model = model
        self._last_active_provider = name

        disp = PROVIDER_DISPLAY_NAMES.get(name, name.title())
        if was_recovering:
            self._record_event_locked(
                name, model, "recovery", f"{disp} – Recovered and responding normally", latency_ms=latency_ms
            )
        else:
            label = "Connection test passed" if event_type == "connection_test" else "Successfully generated response"
            self._record_event_locked(name, model, event_type, f"{disp} – {label}", latency_ms=latency_ms)

    def _record_failure_locked(
        self,
        name: str,
        model: str,
        resp: LLMResponse,
        trigger_cooldown: bool = True,
    ) -> None:
        now = self._clock()
        h = self._health[name]
        h.total_requests += 1
        h.total_failures += 1
        h.consecutive_failures += 1
        h.last_latency_ms = resp.latency_ms
        h.last_status = "Unavailable"
        short = format_short_error(resp.error_category, resp.status_code)
        h.last_error_summary = short
        h.last_checked_at = _now_iso()

        disp = PROVIDER_DISPLAY_NAMES.get(name, name.title())
        self._record_event_locked(
            name,
            model,
            "error",
            f"{disp} – {short}",
            latency_ms=resp.latency_ms,
            error_category=resp.error_category.value,
        )

        if trigger_cooldown and resp.error_category in COOLDOWN_CATEGORIES:
            # Quota/auth errors cool down longer; transient errors use configured cooldown
            cd = self.cooldown_seconds
            if resp.error_category in (LLMErrorCategory.QUOTA_EXHAUSTED, LLMErrorCategory.AUTH_ERROR, LLMErrorCategory.INVALID_MODEL):
                cd = max(cd, cd * 2)
            h.cooldown_until = now + cd
            self._record_event_locked(
                name,
                model,
                "cooldown",
                f"{disp} – Placed in cooldown for {cd}s ({short})",
                error_category=resp.error_category.value,
            )

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 2048,
        json_mode: bool = False,
    ) -> LLMResponse:
        """Execute generation through primary provider with retry, cooldown, and automatic failover."""
        if not prompt or not str(prompt).strip():
            return build_error_response(
                provider="none",
                model="",
                category=LLMErrorCategory.INVALID_INPUT,
                message="Invalid input: prompt cannot be empty.",
            )

        with self._lock:
            self._sync_config_locked()
            order = self.get_execution_order()
            max_retries = self.max_retries
            now = self._clock()

            if not order:
                return build_error_response(
                    provider="none",
                    model="",
                    category=LLMErrorCategory.NOT_CONFIGURED,
                    message="Cloud LLM generation is disabled. Enable Google Gemini or Groq in Settings.",
                )

            configured_order = [p for p in order if self._providers[p].is_configured()]
            if not configured_order:
                return build_error_response(
                    provider=order[0],
                    model=getattr(self._providers[order[0]], "model", ""),
                    category=LLMErrorCategory.NOT_CONFIGURED,
                    message="No LLM API key is configured. Add GEMINI_API_KEY or GROQ_API_KEY in .env or Settings.",
                )

            # Separate ready vs currently-in-cooldown providers.
            # If ALL configured providers are in cooldown, still allow trying the ordered list
            # so the user isn't permanently locked out when testing recovery or after outages.
            ready_order = [p for p in configured_order if not self._health[p].is_in_cooldown(now)]
            skipped_cooldown = [p for p in configured_order if self._health[p].is_in_cooldown(now)]
            candidates = ready_order if ready_order else configured_order

        attempts: List[Dict[str, Any]] = []
        primary_name = configured_order[0]
        errors_collected: List[str] = []

        if skipped_cooldown and ready_order:
            for sc_name in skipped_cooldown:
                rem = self._health[sc_name].cooldown_remaining_seconds(now)
                errors_collected.append(
                    f"{PROVIDER_DISPLAY_NAMES.get(sc_name, sc_name)} skipped (in cooldown for {rem}s)"
                )

        for idx, pname in enumerate(candidates):
            provider = self._providers[pname]
            model_name = getattr(provider, "model", "")
            with self._lock:
                was_recovering = self._health[pname].consecutive_failures > 0

            # If we moved away from primary, record a failover event once
            if idx > 0 or (pname != primary_name and skipped_cooldown):
                prev_name = candidates[idx - 1] if idx > 0 else primary_name
                with self._lock:
                    self._total_failovers += 1
                    summary = (
                        f"Switched from {PROVIDER_DISPLAY_NAMES.get(prev_name, prev_name)} "
                        f"to {PROVIDER_DISPLAY_NAMES.get(pname, pname)}"
                    )
                    self._last_failover_summary = summary
                    self._record_event_locked(pname, model_name, "failover", summary)

            # Attempt primary/backup with bounded retry ONLY for transient errors
            last_resp: Optional[LLMResponse] = None
            for attempt_num in range(max_retries + 1):
                resp = provider.generate(
                    prompt=prompt,
                    system_prompt=system_prompt,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    json_mode=json_mode,
                )
                attempts.append(
                    {
                        "provider": pname,
                        "model": model_name,
                        "attempt": attempt_num + 1,
                        "success": resp.success,
                        "latency_ms": resp.latency_ms,
                        "error_category": resp.error_category.value,
                    }
                )
                last_resp = resp

                if resp.success:
                    with self._lock:
                        self._record_success_locked(pname, model_name, resp.latency_ms, was_recovering=was_recovering)
                    resp.attempts = attempts
                    resp.failover_used = pname != primary_name
                    resp.fallback_from = primary_name if pname != primary_name else None
                    return resp

                # Do NOT retry or failover on invalid user input!
                if resp.error_category == LLMErrorCategory.INVALID_INPUT:
                    with self._lock:
                        self._record_event_locked(
                            pname,
                            model_name,
                            "error",
                            f"{PROVIDER_DISPLAY_NAMES.get(pname, pname)} – Invalid request input (failover skipped)",
                            latency_ms=resp.latency_ms,
                            error_category=resp.error_category.value,
                        )
                    resp.attempts = attempts
                    return resp

                # Retry transient errors with short exponential backoff
                if resp.is_retryable and attempt_num < max_retries:
                    delay = min(1.5, 0.4 * (2 ** attempt_num))
                    self._sleep(delay)
                    continue
                break

            if last_resp is not None:
                with self._lock:
                    self._record_failure_locked(pname, model_name, last_resp, trigger_cooldown=True)
                errors_collected.append(last_resp.error or f"{pname} failed")
                if not self.enable_auto_failover or not last_resp.should_failover:
                    last_resp.attempts = attempts
                    return last_resp

        combined_msg = (
            "All configured LLM providers failed to respond.\n"
            + "\n".join(f"• {e}" for e in errors_collected)
            + "\nResearchPilot has kept local NLP & retrieval features available."
        )
        return LLMResponse(
            success=False,
            text="",
            provider=candidates[-1] if candidates else "none",
            model=getattr(self._providers[candidates[-1]], "model", "") if candidates else "",
            error=combined_msg,
            error_category=LLMErrorCategory.UNKNOWN,
            attempts=attempts,
            failover_used=len(candidates) > 1,
        )

    def test_provider(self, provider_name: str) -> LLMResponse:
        """Directly test connectivity for a single named provider and update its health state."""
        pname = (provider_name or "").lower().strip()
        with self._lock:
            self._sync_config_locked()
            provider = self._providers.get(pname)
            if not provider:
                return build_error_response(
                    pname, "", LLMErrorCategory.NOT_CONFIGURED, f"Unknown provider: {provider_name}"
                )
            model_name = getattr(provider, "model", "")
            was_recovering = self._health[pname].consecutive_failures > 0

        resp = provider.test_connection()
        with self._lock:
            if resp.success:
                self._record_success_locked(
                    pname, model_name, resp.latency_ms, was_recovering=was_recovering, event_type="connection_test"
                )
            else:
                # Don't impose a long cooldown on explicit manual ping failures for not_configured
                self._record_failure_locked(
                    pname,
                    model_name,
                    resp,
                    trigger_cooldown=resp.error_category != LLMErrorCategory.NOT_CONFIGURED,
                )
        return resp

    def test_all_providers(self) -> Dict[str, LLMResponse]:
        """Run connection tests against Gemini and Groq (and OpenAI-compatible if configured)."""
        results: Dict[str, LLMResponse] = {}
        for name in ("gemini", "groq"):
            results[name] = self.test_provider(name)
        return results

    def reset_cooldowns(self) -> None:
        with self._lock:
            for h in self._health.values():
                h.cooldown_until = 0.0
                if h.last_status == "Unavailable":
                    h.last_status = "Ready"

    def clear_events(self) -> None:
        with self._lock:
            self._events.clear()

    def get_recent_events(self, limit: int = 25) -> List[Dict[str, Any]]:
        with self._lock:
            return [
                {
                    "timestamp": e.timestamp,
                    "provider": e.provider,
                    "display_name": e.display_name,
                    "model": e.model,
                    "event_type": e.event_type,
                    "message": e.message,
                    "latency_ms": e.latency_ms,
                    "error_category": e.error_category,
                }
                for e in list(self._events)[:limit]
            ]

    def get_status_snapshot(self) -> Dict[str, Any]:
        """Return a safe, UI-ready snapshot of provider health, failover config, and active telemetry."""
        with self._lock:
            self._sync_config_locked()
            now = self._clock()
            providers_info: Dict[str, Dict[str, Any]] = {}
            for name, h in self._health.items():
                providers_info[name] = {
                    "provider_name": h.provider_name,
                    "display_name": h.display_name,
                    "model": h.model,
                    "configured": h.configured,
                    "availability": h.availability_label(now),
                    "in_cooldown": h.is_in_cooldown(now),
                    "cooldown_remaining": h.cooldown_remaining_seconds(now),
                    "consecutive_failures": h.consecutive_failures,
                    "total_requests": h.total_requests,
                    "total_successes": h.total_successes,
                    "total_failures": h.total_failures,
                    "last_latency_ms": h.last_latency_ms,
                    "last_status": h.last_status,
                    "last_error_summary": h.last_error_summary,
                    "last_checked_at": h.last_checked_at,
                }

            active_name = self._last_active_provider or self.primary_provider_name
            return {
                "primary_provider": self.primary_provider_name,
                "fallback_order": self.fallback_order,
                "enable_auto_failover": self.enable_auto_failover,
                "execution_order": self.get_execution_order(),
                "active_provider": active_name,
                "active_provider_display": PROVIDER_DISPLAY_NAMES.get(active_name, active_name.title()),
                "last_successful_provider": self._last_successful_provider,
                "last_successful_provider_display": (
                    PROVIDER_DISPLAY_NAMES.get(self._last_successful_provider, self._last_successful_provider)
                    if self._last_successful_provider
                    else "None yet"
                ),
                "last_successful_model": self._last_successful_model or "",
                "last_failover_summary": self._last_failover_summary,
                "total_failovers": self._total_failovers,
                "providers": providers_info,
                "recent_events": self.get_recent_events(limit=20),
            }


_router_singleton: Optional[LLMRouter] = None
_router_lock = threading.Lock()


def get_llm_router() -> LLMRouter:
    """Return the process-wide centralized LLMRouter singleton."""
    global _router_singleton
    with _router_lock:
        if _router_singleton is None:
            _router_singleton = LLMRouter()
        return _router_singleton


def reset_llm_router() -> LLMRouter:
    """Reset the singleton router (used after major config changes or in isolated tests)."""
    global _router_singleton
    with _router_lock:
        _router_singleton = LLMRouter()
        return _router_singleton
