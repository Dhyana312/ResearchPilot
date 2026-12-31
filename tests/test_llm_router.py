"""Comprehensive Multi-LLM Router, Failover, Cooldown, Recovery, Settings, and Feature Integration Tests."""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from services.analysis_service import AnalysisService
from services.comparison_service import ComparisonService
from services.llm_providers import (
    BaseLLMProvider,
    LLMErrorCategory,
    LLMResponse,
    build_error_response,
    classify_provider_error,
    sanitize_error_message,
)
from services.llm_router import LLMRouter
from services.llm_service import LLMService
from services.pdf_service import upload_and_process_pdf
from services.rag_service import RAGService
from services.search_service import HybridSearchService
from services.vector_service import VectorService
from tests.test_search import DeterministicMockEmbedder


class FakeClock:
    def __init__(self, start: float = 1000.0) -> None:
        self.t = start

    def __call__(self) -> float:
        return self.t

    def advance(self, seconds: float) -> None:
        self.t += seconds


class ScriptedProvider(BaseLLMProvider):
    """Deterministic fake provider returning scripted LLMResponse objects in order."""

    def __init__(
        self,
        name: str,
        model: str,
        configured: bool = True,
        responses: Optional[List[LLMResponse]] = None,
    ) -> None:
        self.provider_name = name
        self.display_name = "Google Gemini" if name == "gemini" else "Groq"
        self.model = model
        self._configured = configured
        self._responses = list(responses or [])
        self.calls: int = 0
        self.last_json_mode: bool = False

    def is_configured(self) -> bool:
        return self._configured

    def queue(self, resp: LLMResponse) -> None:
        self._responses.append(resp)

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 2048,
        json_mode: bool = False,
    ) -> LLMResponse:
        self.calls += 1
        self.last_json_mode = json_mode
        if not self._configured:
            return build_error_response(
                self.provider_name, self.model, LLMErrorCategory.NOT_CONFIGURED, f"{self.display_name} key missing"
            )
        if not self._responses:
            return LLMResponse(
                success=True,
                text=f"Response from {self.provider_name}",
                provider=self.provider_name,
                model=self.model,
                latency_ms=42,
            )
        return self._responses.pop(0)


# 1. Gemini successful request
def test_gemini_success():
    gem = ScriptedProvider("gemini", "gemini-2.5-flash", responses=[
        LLMResponse(success=True, text="Gemini answer", provider="gemini", model="gemini-2.5-flash", latency_ms=110)
    ])
    groq = ScriptedProvider("groq", "llama-3.3-70b-versatile")
    router = LLMRouter(
        providers={"gemini": gem, "groq": groq},
        primary_provider="gemini",
        fallback_order=["groq"],
        enable_failover=True,
        max_retries=1,
        sleep_fn=lambda _: None,
    )
    resp = router.generate("Explain transformers.")
    assert resp.success is True
    assert resp.provider == "gemini"
    assert resp.text == "Gemini answer"
    assert resp.failover_used is False
    assert gem.calls == 1
    assert groq.calls == 0


# 2. Groq successful request
def test_groq_success():
    gem = ScriptedProvider("gemini", "gemini-2.5-flash", configured=False)
    groq = ScriptedProvider("groq", "llama-3.3-70b-versatile", responses=[
        LLMResponse(success=True, text="Groq answer", provider="groq", model="llama-3.3-70b-versatile", latency_ms=75)
    ])
    router = LLMRouter(
        providers={"gemini": gem, "groq": groq},
        primary_provider="groq",
        fallback_order=["gemini"],
        enable_failover=True,
        sleep_fn=lambda _: None,
    )
    resp = router.generate("Explain RAG.")
    assert resp.success is True
    assert resp.provider == "groq"
    assert resp.model == "llama-3.3-70b-versatile"
    assert groq.calls == 1


# 3 & 4. Gemini quota exhaustion -> Automatic Gemini-to-Groq switching
def test_gemini_quota_exhaustion_auto_failover_to_groq():
    gem = ScriptedProvider("gemini", "gemini-2.5-flash", responses=[
        build_error_response("gemini", "gemini-2.5-flash", LLMErrorCategory.QUOTA_EXHAUSTED, "Quota exceeded", status_code=429)
    ])
    groq = ScriptedProvider("groq", "llama-3.3-70b-versatile", responses=[
        LLMResponse(success=True, text="Groq fallback success", provider="groq", model="llama-3.3-70b-versatile", latency_ms=88)
    ])
    router = LLMRouter(
        providers={"gemini": gem, "groq": groq},
        primary_provider="gemini",
        fallback_order=["groq"],
        enable_failover=True,
        max_retries=2,
        cooldown_seconds=60,
        sleep_fn=lambda _: None,
    )
    resp = router.generate("Summarize paper.")
    assert resp.success is True
    assert resp.provider == "groq"
    assert resp.failover_used is True
    assert resp.fallback_from == "gemini"
    assert gem.calls == 1  # Quota exhaustion does not waste retries
    assert groq.calls == 1
    snap = router.get_status_snapshot()
    assert snap["active_provider"] == "groq"
    assert snap["total_failovers"] == 1
    assert any(e["event_type"] == "failover" for e in snap["recent_events"])


# 5. Both providers failing
def test_both_providers_fail():
    gem = ScriptedProvider("gemini", "gemini-2.5-flash", responses=[
        build_error_response("gemini", "gemini-2.5-flash", LLMErrorCategory.RATE_LIMIT, "429", status_code=429),
        build_error_response("gemini", "gemini-2.5-flash", LLMErrorCategory.RATE_LIMIT, "429", status_code=429),
    ])
    groq = ScriptedProvider("groq", "llama-3.3-70b-versatile", responses=[
        build_error_response("groq", "llama-3.3-70b-versatile", LLMErrorCategory.SERVER_ERROR, "503", status_code=503),
        build_error_response("groq", "llama-3.3-70b-versatile", LLMErrorCategory.SERVER_ERROR, "503", status_code=503),
    ])
    router = LLMRouter(
        providers={"gemini": gem, "groq": groq},
        primary_provider="gemini",
        fallback_order=["groq"],
        enable_failover=True,
        max_retries=1,
        sleep_fn=lambda _: None,
    )
    resp = router.generate("Compare papers.")
    assert resp.success is False
    assert "All configured LLM providers failed" in (resp.error or "")
    assert gem.calls == 2  # 1 initial + 1 transient retry
    assert groq.calls == 2


# 6. Missing API key
def test_missing_api_keys():
    gem = ScriptedProvider("gemini", "gemini-2.5-flash", configured=False)
    groq = ScriptedProvider("groq", "llama-3.3-70b-versatile", configured=False)
    router = LLMRouter(
        providers={"gemini": gem, "groq": groq},
        primary_provider="gemini",
        fallback_order=["groq"],
        enable_failover=True,
    )
    resp = router.generate("Hello")
    assert resp.success is False
    assert resp.error_category == LLMErrorCategory.NOT_CONFIGURED
    assert router.is_any_available() is False


# 7. Invalid API key & secret redaction
def test_invalid_api_key_classification_and_no_leak():
    fake_secret = "AIzaSySecretKey1234567890ABCDEF"
    fake_groq_secret = "gsk_SecretGroqToken9876543210XYZ"
    raw_err = f"401 Unauthorized: API_KEY_INVALID {fake_secret} and Bearer {fake_groq_secret}"
    sanitized = sanitize_error_message(raw_err, secrets=[fake_secret, fake_groq_secret])
    assert fake_secret not in sanitized
    assert fake_groq_secret not in sanitized
    assert "[REDACTED]" in sanitized

    cat, code = classify_provider_error(RuntimeError("401 Unauthorized: invalid api key"))
    assert cat == LLMErrorCategory.AUTH_ERROR
    assert code == 401

    gem = ScriptedProvider("gemini", "gemini-2.5-flash", responses=[
        build_error_response("gemini", "gemini-2.5-flash", LLMErrorCategory.AUTH_ERROR, "Invalid key", status_code=401)
    ])
    groq = ScriptedProvider("groq", "llama-3.3-70b-versatile", responses=[
        LLMResponse(success=True, text="Recovered via Groq", provider="groq", model="llama-3.3-70b-versatile")
    ])
    router = LLMRouter(
        providers={"gemini": gem, "groq": groq},
        primary_provider="gemini",
        fallback_order=["groq"],
        enable_failover=True,
        sleep_fn=lambda _: None,
    )
    resp = router.generate("Ping")
    assert resp.success is True
    assert resp.provider == "groq"
    assert resp.failover_used is True


# 8. Network timeout error classification & failover
def test_network_timeout_failover():
    cat, _ = classify_provider_error(TimeoutError("Request timed out after 60s"))
    assert cat == LLMErrorCategory.TIMEOUT

    gem = ScriptedProvider("gemini", "gemini-2.5-flash", responses=[
        build_error_response("gemini", "gemini-2.5-flash", LLMErrorCategory.TIMEOUT, "timed out"),
        build_error_response("gemini", "gemini-2.5-flash", LLMErrorCategory.TIMEOUT, "timed out"),
    ])
    groq = ScriptedProvider("groq", "llama-3.3-70b-versatile", responses=[
        LLMResponse(success=True, text="Groq answered quickly", provider="groq", model="llama-3.3-70b-versatile", latency_ms=90)
    ])
    router = LLMRouter(
        providers={"gemini": gem, "groq": groq},
        primary_provider="gemini",
        fallback_order=["groq"],
        enable_failover=True,
        max_retries=1,
        sleep_fn=lambda _: None,
    )
    resp = router.generate("Analyze.")
    assert resp.success is True
    assert resp.provider == "groq"
    assert gem.calls == 2


# 9 & 10. Provider cooldown and automatic recovery
def test_provider_cooldown_and_recovery():
    clock = FakeClock(100.0)
    gem = ScriptedProvider("gemini", "gemini-2.5-flash", responses=[
        build_error_response("gemini", "gemini-2.5-flash", LLMErrorCategory.SERVER_ERROR, "503", status_code=503),
    ])
    groq = ScriptedProvider("groq", "llama-3.3-70b-versatile", responses=[
        LLMResponse(success=True, text="Groq #1", provider="groq", model="llama-3.3-70b-versatile"),
        LLMResponse(success=True, text="Groq #2", provider="groq", model="llama-3.3-70b-versatile"),
    ])
    router = LLMRouter(
        providers={"gemini": gem, "groq": groq},
        primary_provider="gemini",
        fallback_order=["groq"],
        enable_failover=True,
        max_retries=0,
        cooldown_seconds=30,
        clock=clock,
        sleep_fn=lambda _: None,
    )

    # Call 1: Gemini fails -> enters 30s cooldown -> Groq answers
    r1 = router.generate("Q1")
    assert r1.success and r1.provider == "groq"
    assert gem.calls == 1
    assert router.get_status_snapshot()["providers"]["gemini"]["in_cooldown"] is True

    # Call 2 (10s later): Gemini still in cooldown -> skipped, goes directly to Groq
    clock.advance(10.0)
    r2 = router.generate("Q2")
    assert r2.success and r2.provider == "groq"
    assert gem.calls == 1  # Still skipped!

    # Call 3 (25s later, total 35s > 30s cooldown): Gemini recovered!
    clock.advance(25.0)
    gem.queue(LLMResponse(success=True, text="Gemini back!", provider="gemini", model="gemini-2.5-flash", latency_ms=95))
    r3 = router.generate("Q3")
    assert r3.success and r3.provider == "gemini"
    assert r3.text == "Gemini back!"
    assert r3.failover_used is False
    assert gem.calls == 2
    events = router.get_recent_events(limit=10)
    assert any(e["event_type"] == "recovery" and e["provider"] == "gemini" for e in events)


# Invalid user input must NOT trigger failover
def test_invalid_input_does_not_failover():
    gem = ScriptedProvider("gemini", "gemini-2.5-flash")
    groq = ScriptedProvider("groq", "llama-3.3-70b-versatile")
    router = LLMRouter(
        providers={"gemini": gem, "groq": groq},
        primary_provider="gemini",
        fallback_order=["groq"],
        enable_failover=True,
    )
    resp = router.generate("   ")
    assert resp.success is False
    assert resp.error_category == LLMErrorCategory.INVALID_INPUT
    assert gem.calls == 0
    assert groq.calls == 0


# 11. Settings persistence (isolated temp .env, never touches real .env)
def test_settings_persistence_isolated(tmp_path: Path, monkeypatch):
    import config.settings as cfg_mod

    fake_env = tmp_path / ".env"
    fake_env.write_text("LLM_PROVIDER=gemini\nGEMINI_MODEL=gemini-2.5-flash\n", encoding="utf-8")
    monkeypatch.setattr(cfg_mod, "ENV_FILE", fake_env)

    cfg_mod.save_env_values({
        "LLM_PROVIDER": "groq",
        "ENABLE_AUTO_FAILOVER": "true",
        "LLM_FALLBACK_ORDER": "gemini",
        "GROQ_MODEL": "llama-3.3-70b-versatile",
    })
    reloaded = cfg_mod.reload_settings(load_env_file=True)
    assert reloaded.llm_provider == "groq"
    assert reloaded.enable_auto_failover is True
    assert reloaded.llm_fallback_order == "gemini"
    assert reloaded.groq_model == "llama-3.3-70b-versatile"


# 12 & 13. RAG working with Gemini primary and Groq failover (preserving citations)
def test_rag_with_gemini_and_groq_failover(isolated_env, medical_pdf_bytes):
    res = upload_and_process_pdf("medical_rag.pdf", medical_pdf_bytes)
    assert res.success

    mock_emb = DeterministicMockEmbedder()
    vec_svc = VectorService(
        persist_dir=str(isolated_env["vector_dir"]),
        embedding_service=mock_emb,  # type: ignore[arg-type]
        collection_name="test_llm_rag",
    )
    vec_svc.index_paper_chunks(res.paper_id)
    search_svc = HybridSearchService(vector_service=vec_svc, embedding_service=mock_emb)  # type: ignore[arg-type]

    # Gemini primary
    gem = ScriptedProvider("gemini", "gemini-2.5-flash", responses=[
        LLMResponse(success=True, text="ChestX-ray14 achieved 94.2% accuracy [Source 1].", provider="gemini", model="gemini-2.5-flash", latency_ms=120)
    ])
    groq = ScriptedProvider("groq", "llama-3.3-70b-versatile")
    rag_gem = RAGService(
        search_service=search_svc,
        llm_service=LLMService(router=LLMRouter(providers={"gemini": gem, "groq": groq}, primary_provider="gemini", fallback_order=["groq"], enable_failover=True, sleep_fn=lambda _: None)),
    )
    out1 = rag_gem.ask("What accuracy was achieved?", paper_ids=[res.paper_id])
    assert out1["success"] and out1["provider_used"] == "gemini"
    assert "[Source 1]" in out1["answer"]
    assert len(out1["citations"]) >= 1

    # Groq failover
    gem_down = ScriptedProvider("gemini", "gemini-2.5-flash", responses=[
        build_error_response("gemini", "gemini-2.5-flash", LLMErrorCategory.QUOTA_EXHAUSTED, "quota", status_code=429)
    ])
    groq_ok = ScriptedProvider("groq", "llama-3.3-70b-versatile", responses=[
        LLMResponse(success=True, text="According to [Source 1], AUC-ROC was 0.968.", provider="groq", model="llama-3.3-70b-versatile", latency_ms=80)
    ])
    rag_groq = RAGService(
        search_service=search_svc,
        llm_service=LLMService(router=LLMRouter(providers={"gemini": gem_down, "groq": groq_ok}, primary_provider="gemini", fallback_order=["groq"], enable_failover=True, sleep_fn=lambda _: None)),
    )
    out2 = rag_groq.ask("What AUC-ROC was reported?", paper_ids=[res.paper_id])
    assert out2["success"] and out2["provider_used"] == "groq"
    assert out2["failover_used"] is True
    assert "[Source 1]" in out2["answer"]
    assert len(out2["citations"]) >= 1


# 14 & 15. Summarization, structured JSON analysis, and comparison with both providers
def test_summarization_analysis_and_comparison_both_providers(isolated_env, medical_pdf_bytes, fraud_pdf_bytes):
    r1 = upload_and_process_pdf("med_cmp.pdf", medical_pdf_bytes)
    r2 = upload_and_process_pdf("frd_cmp.pdf", fraud_pdf_bytes)
    assert r1.success and r2.success

    # Summarization with Gemini
    gem_sum = ScriptedProvider("gemini", "gemini-2.5-flash", responses=[
        LLMResponse(success=True, text="Gemini short summary.", provider="gemini", model="gemini-2.5-flash", latency_ms=100)
    ])
    an_gem = AnalysisService(llm_service=LLMService(router=LLMRouter(providers={"gemini": gem_sum}, primary_provider="gemini", enable_failover=False)))
    s1 = an_gem.generate_summary(r1.paper_id, "short", use_llm=True)
    assert s1["success"] and s1["provider_used"] == "gemini" and "Gemini short summary" in s1["summary"]

    # Summarization + structured JSON analysis with Groq failover
    json_payload = '{"research_title":"Med ViT","authors":"Alice Smith","publication_year":"2025","research_domain":"Medical AI","research_objectives":"Classify X-rays","problem_statement":"Imbalance","research_methodology":"Hybrid CNN-ViT","algorithms_used":["Vision Transformer (ViT)"],"datasets_used":["ChestX-ray14"],"experimental_setup":"Adam lr=1e-4","main_findings":"94.2% acc","results_and_metrics":"Accuracy 94.2%","research_contributions":"Attention fusion","limitations":"Compute cost","future_directions":"Federated learning","keywords":["ViT","Medical"]}'
    gem_fail = ScriptedProvider("gemini", "gemini-2.5-flash", responses=[
        build_error_response("gemini", "gemini-2.5-flash", LLMErrorCategory.QUOTA_EXHAUSTED, "quota", status_code=429),
        build_error_response("gemini", "gemini-2.5-flash", LLMErrorCategory.QUOTA_EXHAUSTED, "quota", status_code=429),
    ])
    groq_fb = ScriptedProvider("groq", "llama-3.3-70b-versatile", responses=[
        LLMResponse(success=True, text="Groq technical summary.", provider="groq", model="llama-3.3-70b-versatile", latency_ms=70),
        LLMResponse(success=True, text=json_payload, provider="groq", model="llama-3.3-70b-versatile", latency_ms=65),
    ])
    router_fb = LLMRouter(providers={"gemini": gem_fail, "groq": groq_fb}, primary_provider="gemini", fallback_order=["groq"], enable_failover=True, max_retries=0, sleep_fn=lambda _: None)
    an_fb = AnalysisService(llm_service=LLMService(router=router_fb))

    s2 = an_fb.generate_summary(r1.paper_id, "technical", use_llm=True)
    assert s2["success"] and s2["provider_used"] == "groq" and s2["failover_used"] is True

    a_out = an_fb.analyze_paper(r1.paper_id, use_llm=True)
    assert a_out["success"] and a_out["extraction_method"] == "hybrid_llm"
    assert groq_fb.last_json_mode is True

    # Paper comparison with Gemini
    gem_cmp = ScriptedProvider("gemini", "gemini-2.5-flash", responses=[
        LLMResponse(success=True, text="Gemini comparative insights.", provider="gemini", model="gemini-2.5-flash")
    ])
    c_gem = ComparisonService(
        analysis_service=an_gem,
        llm_service=LLMService(router=LLMRouter(providers={"gemini": gem_cmp}, primary_provider="gemini", enable_failover=False)),
    ).compare_papers([r1.paper_id, r2.paper_id], use_llm=True)
    assert c_gem["success"] and c_gem["provider_used"] == "gemini" and "Gemini comparative insights" in c_gem["ai_insights"]

    # Paper comparison with Groq
    groq_cmp = ScriptedProvider("groq", "llama-3.3-70b-versatile", responses=[
        LLMResponse(success=True, text="Groq comparative insights.", provider="groq", model="llama-3.3-70b-versatile")
    ])
    c_groq = ComparisonService(
        analysis_service=an_gem,
        llm_service=LLMService(router=LLMRouter(providers={"groq": groq_cmp}, primary_provider="groq", enable_failover=False)),
    ).compare_papers([r1.paper_id, r2.paper_id], use_llm=True)
    assert c_groq["success"] and c_groq["provider_used"] == "groq" and "Groq comparative insights" in c_groq["ai_insights"]


def test_streamlit_secrets_sync_for_llm_and_oauth(monkeypatch):
    import streamlit as st
    from config import settings as cfg_mod

    for k in ("GEMINI_API_KEY", "GROQ_API_KEY", "GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REDIRECT_URI"):
        monkeypatch.delenv(k, raising=False)

    class _FakeSecrets:
        def to_dict(self):
            return {
                "GEMINI_API_KEY": "dummy-gemini-key",
                "llm": {"groq_api_key": "dummy-groq-key"},
                "google_oauth": {
                    "client_id": "dummy-cid",
                    "client_secret": "dummy-csec",
                    "redirect_uri": "https://example.streamlit.app",
                },
            }

    monkeypatch.setattr(st, "secrets", _FakeSecrets(), raising=False)
    monkeypatch.setattr(cfg_mod, "ENV_FILE", cfg_mod.BASE_DIR / ".nonexistent_env_for_test")
    s = cfg_mod.reload_settings(load_env_file=True)
    assert s.gemini_api_key == "dummy-gemini-key"
    assert s.groq_api_key == "dummy-groq-key"
    assert s.google_client_id == "dummy-cid"
    assert s.google_client_secret == "dummy-csec"
    assert s.google_redirect_uri == "https://example.streamlit.app"
    assert s.is_llm_configured is True
