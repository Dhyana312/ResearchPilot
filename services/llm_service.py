"""High-level LLMService façade delegating all requests to the centralized LLMRouter."""

from __future__ import annotations

from typing import Optional

from services.llm_providers import (
    BaseLLMProvider,
    GeminiLLMProvider,
    GroqLLMProvider,
    LLMErrorCategory,
    LLMResponse,
    NullLLMProvider,
    OpenAICompatibleProvider,
)
from services.llm_router import LLMRouter, get_llm_router, reset_llm_router


def get_llm_provider() -> BaseLLMProvider:
    """Return the currently configured primary provider instance (for diagnostics/backwards compat)."""
    router = get_llm_router()
    primary = router.primary_provider_name
    snapshot = router._providers.get(primary)
    return snapshot if snapshot is not None else NullLLMProvider()


class LLMService:
    """Unified façade consumed by all ResearchPilot AI services (Analysis, Summarizer, RAG, Comparison, Literature)."""

    def __init__(
        self,
        router: Optional[LLMRouter] = None,
        provider: Optional[BaseLLMProvider] = None,
    ) -> None:
        if router is not None:
            self.router = router
        elif provider is not None:
            # Wrap an explicitly injected provider in a single-provider router (useful for tests)
            self.router = LLMRouter(
                providers={provider.provider_name: provider},
                primary_provider=provider.provider_name,
                fallback_order=[],
                enable_failover=False,
                max_retries=0,
            )
        else:
            self.router = get_llm_router()
        self.last_response: Optional[LLMResponse] = None

    @property
    def is_available(self) -> bool:
        return self.router.is_any_available()

    @property
    def provider_name(self) -> str:
        snap = self.router.get_status_snapshot()
        return snap.get("active_provider") or self.router.primary_provider_name

    @property
    def active_provider(self) -> str:
        return self.provider_name

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 2048,
        json_mode: bool = False,
    ) -> LLMResponse:
        resp = self.router.generate(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=json_mode,
        )
        self.last_response = resp
        return resp


__all__ = [
    "BaseLLMProvider",
    "GeminiLLMProvider",
    "GroqLLMProvider",
    "LLMErrorCategory",
    "LLMResponse",
    "LLMRouter",
    "LLMService",
    "NullLLMProvider",
    "OpenAICompatibleProvider",
    "get_llm_provider",
    "get_llm_router",
    "reset_llm_router",
]
