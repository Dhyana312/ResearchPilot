"""NotebookLM-inspired 3-column Research Notebooks studio (Sources | Grounded Chat | Insights & Citations)."""

from __future__ import annotations

import html

import streamlit as st

from components.ui_helpers import (
    navigate_to,
    render_chips,
    render_empty_state,
    render_llm_notice,
    render_page_header,
)
from database.repositories import (
    add_paper_to_notebook,
    create_notebook,
    delete_notebook,
    list_notebooks,
    list_papers,
    remove_paper_from_notebook,
    update_notebook,
)
from services.citation_service import format_apa_citation, format_bibtex_citation, format_ieee_citation
from services.rag_service import RAGService
from utils.helpers import NOT_STATED

COLOR_CHOICES = {
    "Royal Blue": "#2E52A8",
    "Indigo Violet": "#6355D8",
    "Cyan Teal": "#0E9DB3",
    "Emerald": "#059669",
    "Amber": "#D97706",
    "Slate Navy": "#334155",
}


def render_notebooks() -> None:
    render_page_header(
        "My Notebooks",
        "A dedicated three-panel research studio: curate sources on the left, ask grounded AI questions in the center, and review insights & verified citations on the right.",
        eyebrow="WORKSPACE",
    )
    render_llm_notice()

    notebooks = list_notebooks()
    all_papers = list_papers()
    paper_map = {p.id: p for p in all_papers}

    # Top Notebook Selector & Create Bar
    tc1, tc2, tc3 = st.columns([2.6, 1.1, 1.1])
    with tc1:
        if notebooks:
            nb_ids = [nb["id"] for nb in notebooks]
            nb_labels = {nb["id"]: f"📓 {nb['name']} ({nb['paper_count']} sources)" for nb in notebooks}
            active_id = st.session_state.get("active_notebook_id")
            default_idx = nb_ids.index(active_id) if active_id in nb_ids else 0
            selected_nb_id = st.selectbox(
                "Active notebook",
                options=nb_ids,
                index=default_idx,
                format_func=lambda nid: nb_labels[nid],
                label_visibility="collapsed",
                key="nb_studio_selector",
            )
            st.session_state["active_notebook_id"] = selected_nb_id
        else:
            selected_nb_id = None
            st.caption("Create your first research notebook to start organizing sources.")
    with tc2:
        show_create = st.button("➕ New Notebook", type="primary", width="stretch", key="nb_toggle_create_btn")
    with tc3:
        if selected_nb_id:
            show_edit = st.button("✏️ Edit Notebook", width="stretch", key="nb_toggle_edit_btn")
        else:
            show_edit = False

    if show_create:
        st.session_state["nb_show_create_panel"] = not st.session_state.get("nb_show_create_panel", False)
    if show_edit:
        st.session_state["nb_show_edit_panel"] = not st.session_state.get("nb_show_edit_panel", False)

    if st.session_state.get("nb_show_create_panel", not notebooks):
        with st.container(border=True):
            st.markdown('<div class="rp-studio-header">Create New Research Notebook</div>', unsafe_allow_html=True)
            nc1, nc2 = st.columns([2.4, 1.1])
            with nc1:
                nb_name = st.text_input("Notebook title", placeholder="e.g., Generative AI in Healthcare", key="nb_new_name")
            with nc2:
                nb_color_label = st.selectbox("Accent colour", list(COLOR_CHOICES.keys()), key="nb_new_color")
            nb_desc = st.text_area("Research focus / description", placeholder="Objectives, scope, or key questions for this notebook...", height=75, key="nb_new_desc")
            cb1, cb2, _ = st.columns([1.2, 1.0, 2.8])
            with cb1:
                if st.button("Create Notebook", type="primary", key="nb_create_submit", width="stretch"):
                    if not nb_name.strip():
                        st.warning("Please enter a notebook title.")
                    else:
                        created = create_notebook(nb_name.strip(), nb_desc.strip(), COLOR_CHOICES[nb_color_label])
                        st.session_state["active_notebook_id"] = created.id
                        st.session_state["nb_show_create_panel"] = False
                        st.rerun()
            with cb2:
                if st.button("Cancel", key="nb_create_cancel", width="stretch"):
                    st.session_state["nb_show_create_panel"] = False
                    st.rerun()

    if not notebooks or selected_nb_id is None:
        render_empty_state(
            "📓",
            "No Notebooks Yet",
            "Create a notebook above to bring together uploaded PDFs and globally discovered papers in a single grounded workspace.",
        )
        return

    active_nb = next((nb for nb in notebooks if nb["id"] == selected_nb_id), notebooks[0])

    # Optional Edit Panel
    if st.session_state.get("nb_show_edit_panel", False):
        with st.container(border=True):
            st.markdown(f'<div class="rp-studio-header">Edit Notebook: {html.escape(active_nb["name"])}</div>', unsafe_allow_html=True)
            ec1, ec2 = st.columns([2.4, 1.1])
            with ec1:
                ed_name = st.text_input("Title", value=active_nb["name"], key=f"nb_ed_name_{active_nb['id']}")
            with ec2:
                ed_color = st.selectbox("Accent", list(COLOR_CHOICES.keys()), key=f"nb_ed_color_{active_nb['id']}")
            ed_desc = st.text_area("Description", value=active_nb["description"], height=75, key=f"nb_ed_desc_{active_nb['id']}")
            eb1, eb2, eb3 = st.columns([1.2, 1.1, 1.0])
            with eb1:
                if st.button("Save Changes", type="primary", key=f"nb_ed_save_{active_nb['id']}", width="stretch"):
                    update_notebook(active_nb["id"], ed_name, ed_desc, COLOR_CHOICES[ed_color])
                    st.session_state["nb_show_edit_panel"] = False
                    st.rerun()
            with eb2:
                if st.button("Cancel", key=f"nb_ed_cancel_{active_nb['id']}", width="stretch"):
                    st.session_state["nb_show_edit_panel"] = False
                    st.rerun()
            with eb3:
                if st.button("🗑️ Delete", key=f"nb_ed_del_{active_nb['id']}", width="stretch"):
                    delete_notebook(active_nb["id"])
                    st.session_state.pop("active_notebook_id", None)
                    st.session_state["nb_show_edit_panel"] = False
                    st.rerun()

    # ------------------------------------------------------------------
    # NOTEBOOKLM 3-COLUMN STUDIO LAYOUT
    # ------------------------------------------------------------------
    col_sources, col_chat, col_insights = st.columns([1.15, 2.0, 1.25], gap="medium")

    # LEFT: Source Library & Source Selection
    selected_source_ids: list[int] = []
    with col_sources:
        with st.container(border=True):
            st.markdown('<div class="rp-studio-header">📚 Sources</div>', unsafe_allow_html=True)

            nb_papers = [paper_map[pid] for pid in active_nb["paper_ids"] if pid in paper_map]
            if nb_papers:
                st.caption(f"Select sources to ground your AI conversation ({len(nb_papers)} total):")
                for p in nb_papers:
                    src_tag = "PDF" if p.source_type == "uploaded_pdf" else "API"
                    checked = st.checkbox(
                        f"[{src_tag}] {p.title[:48]} ({p.publication_year or 'n.d.'})",
                        value=True,
                        key=f"nb_src_chk_{active_nb['id']}_{p.id}",
                    )
                    if checked:
                        selected_source_ids.append(p.id)
                    if st.button("Remove", key=f"nb_rm_src_{active_nb['id']}_{p.id}"):
                        remove_paper_from_notebook(active_nb["id"], p.id)
                        st.rerun()
            else:
                st.caption("No sources yet. Add uploaded/saved papers below or search online.")

            st.markdown("---")
            available_to_add = [p for p in all_papers if p.id not in active_nb["paper_ids"]]
            if available_to_add:
                add_pick = st.selectbox(
                    "Add source from My Sources",
                    options=[p.id for p in available_to_add],
                    format_func=lambda pid: f"{paper_map[pid].title[:45]} ({paper_map[pid].publication_year or 'n.d.'})",
                    key=f"nb_add_pick_{active_nb['id']}",
                )
                if st.button("➕ Add to Notebook", key=f"nb_add_go_{active_nb['id']}", width="stretch"):
                    add_paper_to_notebook(active_nb["id"], add_pick)
                    st.rerun()

            if st.button("🌐 Discover More Papers", key=f"nb_go_disc_{active_nb['id']}", width="stretch"):
                navigate_to("Discover Research", search_query=active_nb["name"])

    # CENTER: Grounded AI Research Conversation
    history_key = f"nb_chat_history_{active_nb['id']}"
    if history_key not in st.session_state:
        st.session_state[history_key] = []

    with col_chat:
        with st.container(border=True):
            st.markdown(
                f'<div class="rp-studio-header">💬 Research Studio — {html.escape(active_nb["name"])}</div>',
                unsafe_allow_html=True,
            )
            if active_nb["description"]:
                st.caption(active_nb["description"])

            question = st.text_area(
                "Ask a question about your selected sources",
                placeholder="e.g., Compare methodologies, datasets, and limitations across the selected papers...",
                height=86,
                key=f"nb_q_input_{active_nb['id']}",
            )
            qb1, qb2 = st.columns([2.2, 1.0])
            with qb1:
                ask_btn = st.button(
                    f"Ask ({len(selected_source_ids)} source(s))",
                    type="primary",
                    width="stretch",
                    disabled=not selected_source_ids,
                    key=f"nb_ask_btn_{active_nb['id']}",
                )
            with qb2:
                if st.button("Clear", width="stretch", key=f"nb_clear_chat_{active_nb['id']}"):
                    st.session_state[history_key] = []
                    st.rerun()

            if ask_btn and question.strip():
                with st.spinner("Retrieving evidence & synthesizing grounded response..."):
                    res = RAGService().ask(
                        question=question.strip(),
                        paper_ids=selected_source_ids,
                        top_k=6,
                    )
                st.session_state[history_key].insert(0, res)
                st.rerun()

            chat_turns = st.session_state.get(history_key, [])
            if not chat_turns:
                st.info(
                    "Select sources on the left and ask any research question. Answers are strictly grounded in your selected sources with verified citations and page numbers."
                )
            else:
                for turn in chat_turns:
                    st.markdown(
                        f"""
                        <div style="background:#F5F7FD; border-left:4px solid #2E52A8; border-radius:10px; padding:12px 15px; margin:12px 0 8px 0;">
                            <div style="font-size:12px; font-weight:700; color:#2E52A8; text-transform:uppercase;">
                                Question • {html.escape(turn.get('method', ''))}
                            </div>
                            <div style="font-size:16px; font-weight:700; color:#132038; margin-top:3px;">
                                {html.escape(turn.get('question', ''))}
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                    st.markdown(turn.get("answer", ""))
                    for w in turn.get("warnings", []):
                        st.caption(f"ℹ️ {w}")
                    st.markdown("---")

    # RIGHT: Research Insights, Verified Citations & Quick Synthesis
    with col_insights:
        with st.container(border=True):
            st.markdown('<div class="rp-studio-header">✨ Insights & Citations</div>', unsafe_allow_html=True)

            latest_turns = st.session_state.get(history_key, [])
            if latest_turns and latest_turns[0].get("citations"):
                st.markdown("**Latest Grounded Citations**")
                for cit in latest_turns[0]["citations"][:5]:
                    url_link = (
                        f" · [Original]({cit['external_url']})"
                        if cit.get("external_url")
                        else ""
                    )
                    st.markdown(
                        f"**[Source {cit['source_number']}]** {cit['paper_title'][:50]} *(p. {cit['page_number']})*{url_link}  \n"
                        f"<span style='font-size:13px; color:#556680;'>{html.escape(cit['excerpt'][:160])}</span>",
                        unsafe_allow_html=True,
                    )
                st.markdown("---")

            # Aggregate algorithms & datasets from selected sources
            sel_objs = [paper_map[pid] for pid in selected_source_ids if pid in paper_map]
            algos = sorted({a for p in sel_objs if p.analysis for a in p.analysis.algorithms_used})
            datasets = sorted({d for p in sel_objs if p.analysis for d in p.analysis.datasets_used})

            st.markdown("**Extracted Algorithms**")
            if algos:
                st.markdown(render_chips(algos[:10], "rp-badge-accent"), unsafe_allow_html=True)
            else:
                st.caption(NOT_STATED)

            st.markdown("**Extracted Datasets**")
            if datasets:
                st.markdown(render_chips(datasets[:10], "rp-badge-warn"), unsafe_allow_html=True)
            else:
                st.caption(NOT_STATED)

            st.markdown("---")
            if st.button("⚖️ Compare Selected", width="stretch", disabled=len(selected_source_ids) < 2, key=f"nb_ins_cmp_{active_nb['id']}"):
                st.session_state["cmp_prefill_ids"] = list(selected_source_ids)
                navigate_to("Paper Comparison")
            if st.button("📖 Literature Review", width="stretch", disabled=not selected_source_ids, key=f"nb_ins_lit_{active_nb['id']}"):
                navigate_to("Literature Review")

            if sel_objs:
                with st.expander("Export Citations (APA / IEEE / BibTeX)", expanded=False):
                    for idx, p in enumerate(sel_objs, start=1):
                        p_dict = {
                            "title": p.title,
                            "authors_text": p.authors_text,
                            "publication_year": p.publication_year,
                            "journal_or_venue": p.journal_or_venue,
                            "doi": p.doi or "",
                            "external_url": p.external_url or "",
                        }
                        st.markdown(format_ieee_citation(p_dict, idx))
                        st.caption(format_apa_citation(p_dict))
                        st.code(format_bibtex_citation(p_dict), language="bibtex")
