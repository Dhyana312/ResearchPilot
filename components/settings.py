"""System Settings & Multi-LLM Telemetry UI — Linear-style clean preference panes."""

from __future__ import annotations

import html

import pandas as pd
import streamlit as st

from components.ui_helpers import render_page_header, render_stat_strip
from config.settings import get_settings, save_env_values
from database.repositories import get_dashboard_stats
from services.knowledge_graph_service import KnowledgeGraphService
from services.llm_providers import PROVIDER_DISPLAY_NAMES
from services.llm_router import get_llm_router, reset_llm_router
from services.vector_service import VectorService
from utils.helpers import mask_secret


def _availability_badge(label: str) -> str:
    low = (label or "").lower()
    if low == "available":
        return f'<span class="rp-badge rp-badge-success">● {html.escape(label)}</span>'
    if low == "ready":
        return f'<span class="rp-badge rp-badge-info">● {html.escape(label)}</span>'
    if "cooldown" in low:
        return f'<span class="rp-badge rp-badge-warn">● {html.escape(label)}</span>'
    if low == "unavailable":
        return f'<span class="rp-badge rp-badge-danger">● {html.escape(label)}</span>'
    return f'<span class="rp-badge rp-badge-neutral">○ {html.escape(label)}</span>'


def _render_provider_panel(
    role_label: str,
    provider_key: str,
    info: dict,
    masked_key: str,
    is_primary: bool,
) -> None:
    border_color = "#315BDB" if is_primary else "#55C6E8"
    role_badge_cls = "rp-badge-info" if is_primary else "rp-badge-accent"
    latency = f"{info['last_latency_ms']} ms" if info.get("last_latency_ms") is not None else "—"
    last_err = (
        f'<div style="font-size:13px; color:#B91C1C; margin-top:6px;">Last issue: {html.escape(info["last_error_summary"])}</div>'
        if info.get("last_error_summary")
        else ""
    )
    st.markdown(
        f'<div class="rp-provider-panel" style="border-top-color:{border_color}; min-height:178px;">'
        f'<div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">'
        f'<span class="rp-badge {role_badge_cls}">{html.escape(role_label)}</span>'
        f'{_availability_badge(info.get("availability", "Ready"))}'
        f"</div>"
        f'<div class="rp-row-title" style="font-size:18px; margin-bottom:6px;">'
        f'{html.escape(info.get("display_name", provider_key.title()))}'
        f"</div>"
        f'<div class="rp-row-meta"><b>Model:</b> <code>{html.escape(info.get("model") or "—")}</code></div>'
        f'<div class="rp-row-meta"><b>Configuration:</b> {html.escape(masked_key)}</div>'
        f'<div class="rp-row-meta"><b>Requests:</b> {info.get("total_requests", 0)} '
        f'({info.get("total_successes", 0)} ok / {info.get("total_failures", 0)} fail) · <b>Latency:</b> {latency}</div>'
        f"{last_err}"
        f"</div>",
        unsafe_allow_html=True,
    )


def render_settings() -> None:
    render_page_header(
        "Settings",
        "Configure multi-LLM routing (Google Gemini & Groq), automatic failover, embedding models, user profile, and storage diagnostics.",
        eyebrow="SYSTEM PREFERENCES",
    )

    settings = get_settings()
    router = get_llm_router()
    snapshot = router.get_status_snapshot()

    tab_llm, tab_monitor, tab_account, tab_models, tab_diag = st.tabs(
        [
            ":material/smart_toy: LLM Providers & Failover",
            ":material/monitoring: Provider Activity",
            ":material/person: Account & Profile",
            ":material/memory: Embeddings & Limits",
            ":material/health_and_safety: Diagnostics",
        ]
    )

    # TAB 1: Multi-LLM Provider Panels & Routing Configuration
    with tab_llm:
        st.caption(
            "API keys load directly from `.env` or Streamlit Cloud **Secrets** and are **never displayed in plain text** or written to logs."
        )

        active_disp = snapshot["active_provider_display"]
        last_ok = snapshot["last_successful_provider_display"]
        last_ok_model = f" ({snapshot['last_successful_model']})" if snapshot["last_successful_model"] else ""
        order_str = " -> ".join(
            PROVIDER_DISPLAY_NAMES.get(p, p.title()) for p in snapshot["execution_order"]
        ) or "Disabled"

        render_stat_strip(
            [
                ("Active Provider", active_disp, "Primary runtime"),
                ("Last Successful", last_ok if len(last_ok) < 18 else last_ok[:16], last_ok_model or "Ready"),
                ("Auto Failover", "ON" if snapshot["enable_auto_failover"] else "OFF", order_str[:28]),
                ("Failover Events", snapshot["total_failovers"], "Session switches"),
            ]
        )

        providers_info = snapshot["providers"]
        primary_key = snapshot["primary_provider"]

        c_gem, c_groq = st.columns(2, gap="large")
        with c_gem:
            gem_info = providers_info.get("gemini", {})
            gem_is_primary = primary_key == "gemini"
            _render_provider_panel(
                role_label="Primary Provider" if gem_is_primary else "Backup Provider",
                provider_key="gemini",
                info=gem_info,
                masked_key=mask_secret(settings.gemini_api_key),
                is_primary=gem_is_primary,
            )
            if st.button("Test Google Gemini", icon=":material/science:", key="btn_test_gemini", width="stretch"):
                with st.spinner("Testing Google Gemini..."):
                    resp = router.test_provider("gemini")
                if resp.success:
                    st.success(f"Google Gemini connected (`{resp.model}`) — {resp.latency_ms} ms")
                else:
                    st.error(resp.error)
                st.rerun()

        with c_groq:
            groq_info = providers_info.get("groq", {})
            groq_is_primary = primary_key == "groq"
            _render_provider_panel(
                role_label="Primary Provider" if groq_is_primary else "Backup Provider",
                provider_key="groq",
                info=groq_info,
                masked_key=mask_secret(settings.groq_api_key),
                is_primary=groq_is_primary,
            )
            if st.button("Test Groq", icon=":material/science:", key="btn_test_groq", width="stretch"):
                with st.spinner("Testing Groq..."):
                    resp = router.test_provider("groq")
                if resp.success:
                    st.success(f"Groq connected (`{resp.model}`) — {resp.latency_ms} ms")
                else:
                    st.error(resp.error)
                st.rerun()

        tc1, tc2, _ = st.columns([1.4, 1.4, 2.2])
        with tc1:
            if st.button("Test All Providers", icon=":material/bolt:", type="primary", key="btn_test_all_llm", width="stretch"):
                with st.spinner("Testing Google Gemini and Groq..."):
                    res_map = router.test_all_providers()
                for pname, resp in res_map.items():
                    disp = PROVIDER_DISPLAY_NAMES.get(pname, pname)
                    if resp.success:
                        st.success(f"{disp} OK (`{resp.model}`, {resp.latency_ms} ms)")
                    else:
                        st.error(f"{disp}: {resp.error}")
        with tc2:
            if st.button("Reset Cooldowns", icon=":material/refresh:", key="btn_reset_cooldowns", width="stretch"):
                router.reset_cooldowns()
                st.success("Provider cooldown timers cleared.")
                st.rerun()

        st.markdown('<div class="rp-section-label">Routing &amp; Key Configuration</div>', unsafe_allow_html=True)

        fc1, fc2, fc3 = st.columns([1.3, 1.3, 1.0], vertical_alignment="bottom")
        primary_options = ["gemini", "groq", "openai_compatible", "none"]
        cur_primary = primary_key if primary_key in primary_options else "gemini"
        with fc1:
            new_primary = st.selectbox(
                "Primary provider",
                options=primary_options,
                index=primary_options.index(cur_primary),
                format_func=lambda p: PROVIDER_DISPLAY_NAMES.get(p, p),
                key="set_primary_provider_sel",
            )
        with fc2:
            default_fb = settings.llm_fallback_order or "groq"
            fb_options = ["groq", "gemini", "groq,openai_compatible", "gemini,openai_compatible", ""]
            if default_fb not in fb_options:
                fb_options.insert(0, default_fb)
            new_fallback = st.selectbox(
                "Fallback priority order",
                options=fb_options,
                index=fb_options.index(default_fb),
                format_func=lambda s: " -> ".join(PROVIDER_DISPLAY_NAMES.get(x.strip(), x.strip()) for x in s.split(",") if x.strip()) if s else "None",
                key="set_fallback_order_sel",
            )
        with fc3:
            new_failover = st.toggle(
                "Automatic failover",
                value=bool(settings.enable_auto_failover),
                key="set_auto_failover_toggle",
            )

        rc1, rc2, rc3 = st.columns(3)
        with rc1:
            new_timeout = st.number_input(
                "Request timeout (s)", min_value=5, max_value=300, value=int(settings.llm_timeout_seconds), key="set_llm_timeout"
            )
        with rc2:
            new_retries = st.number_input(
                "Transient retries before failover", min_value=0, max_value=4, value=int(settings.llm_max_retries), key="set_llm_retries"
            )
        with rc3:
            new_cooldown = st.number_input(
                "Cooldown duration (s)", min_value=5, max_value=1800, value=int(settings.llm_cooldown_seconds), key="set_llm_cooldown"
            )

        kc1, kc2 = st.columns(2)
        with kc1:
            gem_model = st.text_input("Gemini model", value=settings.gemini_model, key="set_gemini_model")
            gem_key_new = st.text_input(
                "Update Gemini API key (leave blank to keep existing)",
                type="password",
                placeholder="Saved in .env — leave blank to keep",
                key="set_gemini_key",
            )
        with kc2:
            groq_model = st.text_input("Groq model", value=settings.groq_model, key="set_groq_model")
            groq_key_new = st.text_input(
                "Update Groq API key (leave blank to keep existing)",
                type="password",
                placeholder="Saved in .env — leave blank to keep",
                key="set_groq_key",
            )

        if st.button("Save LLM Settings", icon=":material/save:", type="primary", key="set_save_llm_btn"):
            updates = {
                "LLM_PROVIDER": new_primary,
                "LLM_FALLBACK_ORDER": new_fallback,
                "ENABLE_AUTO_FAILOVER": "true" if new_failover else "false",
                "LLM_TIMEOUT_SECONDS": str(int(new_timeout)),
                "LLM_MAX_RETRIES": str(int(new_retries)),
                "LLM_COOLDOWN_SECONDS": str(int(new_cooldown)),
                "GEMINI_MODEL": gem_model.strip(),
                "GROQ_MODEL": groq_model.strip(),
            }
            if gem_key_new.strip():
                updates["GEMINI_API_KEY"] = gem_key_new.strip()
            if groq_key_new.strip():
                updates["GROQ_API_KEY"] = groq_key_new.strip()
            save_env_values(updates)
            reset_llm_router()
            st.success("Multi-LLM routing and failover settings saved safely to `.env`.")
            st.rerun()

    # TAB 2: Provider Activity Monitor
    with tab_monitor:
        st.caption("Live session telemetry across LLM providers. API keys and document contents are never logged.")

        render_stat_strip(
            [
                ("Active Provider", snapshot["active_provider_display"], "Configured router"),
                ("Last Model", snapshot["last_successful_model"] or "—", "Most recent run"),
                ("Failovers", snapshot["total_failovers"], "Automatic switches"),
            ]
        )

        if snapshot.get("last_failover_summary"):
            st.warning(f"Latest failover event: **{snapshot['last_failover_summary']}**")

        events = router.get_recent_events(limit=40)
        _, mc2 = st.columns([4.0, 1.0])
        with mc2:
            if st.button("Clear Activity Log", key="btn_clear_llm_events", width="stretch"):
                router.clear_events()
                st.rerun()

        if not events:
            st.info(
                "No LLM requests recorded in this session yet. Click **Test All Providers** or run any AI feature to populate telemetry."
            )
        else:
            df = pd.DataFrame(
                [
                    {
                        "Time": e["timestamp"],
                        "Provider": e["display_name"],
                        "Model": e["model"] or "—",
                        "Event": e["event_type"].replace("_", " ").title(),
                        "Latency (ms)": e["latency_ms"] if e["latency_ms"] is not None else "—",
                        "Details": e["message"],
                    }
                    for e in events
                ]
            )
            st.dataframe(df, width="stretch", hide_index=True, alt="Session activity log across configured LLM providers")

    # TAB 3: Account & Profile
    with tab_account:
        from services.auth_service import (
            claim_legacy_unowned_data,
            count_unowned_legacy_records,
            is_google_oauth_configured,
            update_user_profile,
        )

        auth_user = st.session_state.get("auth_user")
        if auth_user:
            st.markdown(
                f'<div class="rp-feed-item">'
                f'<div class="rp-feed-title">{html.escape(auth_user.get("full_name", "Researcher"))}</div>'
                f'<div class="rp-feed-meta">'
                f'<b>Email:</b> {html.escape(auth_user.get("email", ""))} · '
                f'<b>Provider:</b> {html.escape((auth_user.get("auth_provider") or "email").title())} · '
                f'<b>Joined:</b> {html.escape((auth_user.get("created_at") or "")[:10] or "—")}'
                f"</div></div>",
                unsafe_allow_html=True,
            )
            new_full_name = st.text_input("Display name", value=auth_user.get("full_name", ""), key="acc_full_name")
            if st.button("Save Profile", icon=":material/save:", type="primary", key="acc_save_profile"):
                res_up = update_user_profile(auth_user["id"], new_full_name)
                if res_up["success"]:
                    st.session_state["auth_user"] = res_up["user"]
                    st.success("Profile updated.")
                    st.rerun()
                else:
                    st.error(res_up["error"])

            legacy_cnt = count_unowned_legacy_records()
            if legacy_cnt > 0:
                st.info(
                    f"Found **{legacy_cnt}** existing research record(s) created before authentication was enabled. "
                    "Assign them safely to your private account below."
                )
                if st.button("Import Legacy Workspace Data", icon=":material/move_to_inbox:", key="acc_claim_legacy"):
                    moved = claim_legacy_unowned_data(auth_user["id"])
                    st.success(f"Imported {moved['papers']} paper(s) and {moved['notebooks']} notebook(s) into your account.")
                    st.rerun()
        else:
            st.info("Sign in to manage your profile and private workspace.")

        st.space("small")
        g_status = "Configured" if is_google_oauth_configured() else "Not configured yet (see AUTH_SETUP.md)"
        st.caption(f"**Google OAuth 2.0 Status:** {g_status}")

    # TAB 4: Embeddings & Limits
    with tab_models:
        emb_model = st.text_input("Sentence Transformer embedding model", value=settings.embedding_model, key="set_emb_model")
        rerank_model = st.text_input("Cross-Encoder reranker model", value=settings.reranker_model, key="set_rerank_model")
        enable_rr = st.checkbox("Enable Cross-Encoder reranking by default", value=settings.enable_reranker, key="set_enable_rr")
        c1, c2, c3 = st.columns(3)
        with c1:
            max_mb = st.number_input("Max PDF size (MB)", min_value=5, max_value=200, value=int(settings.max_upload_size_mb), key="set_max_mb")
        with c2:
            chunk_sz = st.number_input("Chunk size (chars)", min_value=300, max_value=3000, value=int(settings.chunk_size), step=100, key="set_chunk_sz")
        with c3:
            chunk_ov = st.number_input("Chunk overlap (chars)", min_value=0, max_value=800, value=int(settings.chunk_overlap), step=50, key="set_chunk_ov")

        if st.button("Save Model & Processing Settings", icon=":material/save:", type="primary", key="set_save_models_btn"):
            save_env_values(
                {
                    "EMBEDDING_MODEL": emb_model,
                    "RERANKER_MODEL": rerank_model,
                    "ENABLE_RERANKER": "true" if enable_rr else "false",
                    "MAX_UPLOAD_SIZE_MB": str(int(max_mb)),
                    "CHUNK_SIZE": str(int(chunk_sz)),
                    "CHUNK_OVERLAP": str(int(chunk_ov)),
                }
            )
            st.success("Model and processing settings saved.")
            st.rerun()

    # TAB 5: Diagnostics
    with tab_diag:
        stats = get_dashboard_stats()
        sync = VectorService().check_sync_status()
        render_stat_strip(
            [
                ("SQLite Papers", stats["total_papers"], "Stored manuscripts"),
                ("SQLite Chunks", sync["db_chunks"], "Parsed segments"),
                ("ChromaDB Vectors", sync["vector_count"], "Indexed embeddings"),
                ("Knowledge Graph", f"{stats['total_entities']}/{stats['total_relationships']}", "Nodes / Edges"),
            ]
        )

        st.markdown(
            f'<div class="rp-feed-item">'
            f'<div class="rp-row-title">Storage &amp; Persistence Paths</div>'
            f'<div class="rp-row-meta"><b>Database:</b> <code>{html.escape(str(settings.resolved_database_url))}</code></div>'
            f'<div class="rp-row-meta"><b>Uploads:</b> <code>{html.escape(str(settings.upload_path))}</code></div>'
            f'<div class="rp-row-meta"><b>Exports:</b> <code>{html.escape(str(settings.export_path))}</code></div>'
            f'<div class="rp-row-meta"><b>Vector Store:</b> <code>{html.escape(str(settings.vector_store_path))}</code></div>'
            f"</div>",
            unsafe_allow_html=True,
        )

        ac1, ac2, _ = st.columns([1.4, 1.4, 2.2])
        with ac1:
            if st.button("Re-index All Papers", icon=":material/sync:", width="stretch", key="diag_reindex_btn"):
                with st.spinner("Synchronizing ChromaDB..."):
                    res = VectorService().reindex_all_papers()
                st.success(f"Indexed {res['succeeded']}/{res['total_papers']} paper(s), {res['total_chunks']} vector chunks.")
                if res["failed"]:
                    st.warning("Issues: " + "; ".join(res["failed"]))
        with ac2:
            if st.button("Rebuild Knowledge Graph", icon=":material/hub:", width="stretch", key="diag_kg_btn"):
                with st.spinner("Rebuilding knowledge graph..."):
                    res = KnowledgeGraphService().rebuild_graph()
                st.success(f"Knowledge graph updated: {res['nodes']} nodes, {res['edges']} edges.")
