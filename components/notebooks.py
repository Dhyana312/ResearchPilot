"""Spacious Notebook Studio — Large two-pane grounded workspace & citation explorer."""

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
    "Primary Blue": "#315BDB",
    "Indigo Violet": "#8270E8",
    "Cyan Teal": "#0E7490",
    "Emerald": "#047857",
    "Amber": "#B45309",
    "Ink Navy": "#18243B",
}


def render_notebooks() -> None:
    render_page_header(
        "My Notebooks",
        "Organize sources into dedicated workspaces, interrogate papers in a spacious grounded studio, and export verified academic citations.",
        eyebrow="RESEARCH NOTEBOOK STUDIO",
    )
    render_llm_notice()

    notebooks = list_notebooks()
    all_papers = list_papers()
    paper_map = {p.id: p for p in all_papers}

    tc1, tc2, tc3 = st.columns([2.8, 1.1, 1.1], vertical_alignment="center")
    with tc1:
        if notebooks:
            nb_ids = [nb["id"] for nb in notebooks]
            nb_labels = {nb["id"]: f"{nb['name']} ({nb['paper_count']} sources)" for nb in notebooks}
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
        show_create = st.button("New Notebook", icon=":material/add:", type="primary", width="stretch", key="nb_toggle_create_btn")
    with tc3:
        if selected_nb_id:
            show_edit = st.button("Edit Notebook", icon=":material/edit:", width="stretch", key="nb_toggle_edit_btn")
        else:
            show_edit = False

    if show_create:
        st.session_state["nb_show_create_panel"] = not st.session_state.get("nb_show_create_panel", False)
    if show_edit:
        st.session_state["nb_show_edit_panel"] = not st.session_state.get("nb_show_edit_panel", False)

    if st.session_state.get("nb_show_create_panel", not notebooks):
        with st.container(border=True):
            st.markdown('<div class="rp-studio-header">Create Research Notebook</div>', unsafe_allow_html=True)
            nc1, nc2 = st.columns([2.5, 1.1])
            with nc1:
                nb_name = st.text_input("Notebook title", placeholder="e.g., Generative AI in Healthcare", key="nb_new_name")
            with nc2:
                nb_color_label = st.selectbox("Accent colour", list(COLOR_CHOICES.keys()), key="nb_new_color")
            nb_desc = st.text_area(
                "Research focus / description",
                placeholder="Objectives, scope, or key questions for this notebook...",
                height=90,
                key="nb_new_desc",
            )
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
            "NB",
            "No Notebooks Yet",
            "Create a notebook above to organize uploaded PDFs and discovered papers inside a large, grounded workspace.",
        )
        return

    active_nb = next((nb for nb in notebooks if nb["id"] == selected_nb_id), notebooks[0])

    if st.session_state.get("nb_show_edit_panel", False):
        with st.container(border=True):
            st.markdown(f'<div class="rp-studio-header">Edit Notebook · {html.escape(active_nb["name"])}</div>', unsafe_allow_html=True)
            ec1, ec2 = st.columns([2.5, 1.1])
            with ec1:
                ed_name = st.text_input("Title", value=active_nb["name"], key=f"nb_ed_name_{active_nb['id']}")
            with ec2:
                ed_color = st.selectbox("Accent", list(COLOR_CHOICES.keys()), key=f"nb_ed_color_{active_nb['id']}")
            ed_desc = st.text_area("Description", value=active_nb["description"], height=90, key=f"nb_ed_desc_{active_nb['id']}")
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
                if st.button("Delete", icon=":material/delete:", key=f"nb_ed_del_{active_nb['id']}", width="stretch"):
                    delete_notebook(active_nb["id"])
                    st.session_state.pop("active_notebook_id", None)
                    st.session_state["nb_show_edit_panel"] = False
                    st.rerun()

    # SPACIOUS 2-PANE STUDIO ([1.05, 2.15] — no narrow cramped columns!)
    col_sources, col_studio = st.columns([1.05, 2.15], gap="large")

    # LEFT PANE: Sources, Synthesis Shortcuts & Insights
    selected_source_ids: list[int] = []
    with col_sources:
        st.markdown('<div class="rp-studio-header">01 · Notebook Sources &amp; Entities</div>', unsafe_allow_html=True)

        nb_papers = [paper_map[pid] for pid in active_nb["paper_ids"] if pid in paper_map]
        if nb_papers:
            st.caption(f"Checked sources ground your AI dialogue ({len(nb_papers)} total):")
            for p in nb_papers:
                src_tag = "PDF" if p.source_type == "uploaded_pdf" else "API"
                checked = st.checkbox(
                    f"[{src_tag}] {p.title[:78]} ({p.publication_year or 'n.d.'})",
                    value=True,
                    key=f"nb_src_chk_{active_nb['id']}_{p.id}",
                )
                if checked:
                    selected_source_ids.append(p.id)
                if st.button("Remove from notebook", type="tertiary", key=f"nb_rm_src_{active_nb['id']}_{p.id}"):
                    remove_paper_from_notebook(active_nb["id"], p.id)
                    st.rerun()
        else:
            st.caption("No sources yet. Attach existing sources below or discover new papers.")

        available_to_add = [p for p in all_papers if p.id not in active_nb["paper_ids"]]
        if available_to_add:
            st.space("small")
            add_pick = st.selectbox(
                "Add source from My Sources",
                options=[p.id for p in available_to_add],
                format_func=lambda pid: f"{paper_map[pid].title[:65]} ({paper_map[pid].publication_year or 'n.d.'})",
                key=f"nb_add_pick_{active_nb['id']}",
            )
            if st.button("Add to Notebook", icon=":material/add:", key=f"nb_add_go_{active_nb['id']}", width="stretch"):
                add_paper_to_notebook(active_nb["id"], add_pick)
                st.rerun()

        if st.button("Discover More Papers →", type="tertiary", key=f"nb_go_disc_{active_nb['id']}"):
            navigate_to("Discover Research", search_query=active_nb["name"])

        st.space("small")
        sel_objs = [paper_map[pid] for pid in selected_source_ids if pid in paper_map]
        algos = sorted({a for p in sel_objs if p.analysis for a in p.analysis.algorithms_used})
        datasets = sorted({d for p in sel_objs if p.analysis for d in p.analysis.datasets_used})

        st.markdown('<div class="rp-mini-label">Algorithms in Selection</div>', unsafe_allow_html=True)
        if algos:
            st.markdown(render_chips(algos[:12], "rp-badge-accent"), unsafe_allow_html=True)
        else:
            st.caption(NOT_STATED)

        st.markdown('<div class="rp-mini-label">Datasets in Selection</div>', unsafe_allow_html=True)
        if datasets:
            st.markdown(render_chips(datasets[:12], "rp-badge-warn"), unsafe_allow_html=True)
        else:
            st.caption(NOT_STATED)

        st.space("small")
        if st.button(
            "Compare Selected",
            icon=":material/compare_arrows:",
            width="stretch",
            disabled=len(selected_source_ids) < 2,
            key=f"nb_ins_cmp_{active_nb['id']}",
        ):
            st.session_state["cmp_prefill_ids"] = list(selected_source_ids)
            navigate_to("Paper Comparison")
        if st.button(
            "Draft Literature Review",
            icon=":material/menu_book:",
            width="stretch",
            disabled=not selected_source_ids,
            key=f"nb_ins_lit_{active_nb['id']}",
        ):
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

    # RIGHT PANE: Wide Grounded Research Studio & Inline Citations
    history_key = f"nb_chat_history_{active_nb['id']}"
    if history_key not in st.session_state:
        st.session_state[history_key] = []

    with col_studio:
        st.markdown(
            f'<div class="rp-studio-header">02 · Grounded Studio — {html.escape(active_nb["name"])}</div>',
            unsafe_allow_html=True,
        )
        if active_nb["description"]:
            st.caption(active_nb["description"])

        question = st.text_area(
            "Ask a question grounded in your checked sources",
            placeholder="e.g., Compare methodologies, datasets, and reported limitations across these papers...",
            height=115,
            key=f"nb_q_input_{active_nb['id']}",
        )
        qb1, qb2, _ = st.columns([1.8, 0.9, 1.5], vertical_alignment="center")
        with qb1:
            ask_btn = st.button(
                f"Ask Studio ({len(selected_source_ids)} source(s))",
                icon=":material/psychology:",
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
                "Check sources on the left and ask any research question. Answers stay anchored to verified pages with expandable source citations."
            )
        else:
            for t_idx, turn in enumerate(chat_turns):
                st.markdown(
                    f'<div class="rp-reading-pane">'
                    f'<div class="rp-reading-kicker">Query · {html.escape(turn.get("method", ""))}</div>'
                    f'<div style="font-family:var(--rp-font-display); font-size:21px; font-weight:700; color:var(--rp-text); margin-bottom:6px;">'
                    f'{html.escape(turn.get("question", ""))}</div></div>',
                    unsafe_allow_html=True,
                )
                st.markdown(turn.get("answer", ""))
                for w in turn.get("warnings", []):
                    st.caption(f"Note: {w}")
                cits = turn.get("citations") or []
                if cits:
                    with st.expander(f"Verified Citations ({len(cits)})", expanded=(t_idx == 0), icon=":material/format_quote:"):
                        for cit in cits:
                            url_link = f' · <a href="{html.escape(cit["external_url"])}" target="_blank">Original ↗</a>' if cit.get("external_url") else ""
                            st.markdown(
                                f'<div class="rp-open-row">'
                                f'<div class="rp-row-title" style="font-size:17px;">[Source {cit["source_number"]}] {html.escape(cit["paper_title"])} (p. {cit["page_number"]})</div>'
                                f'<div class="rp-excerpt">{html.escape(cit["excerpt"][:240])}</div>'
                                f'<div class="rp-row-meta">Section {html.escape(cit["section_name"])} · Score {cit["score"]:.3f}{url_link}</div>'
                                f"</div>",
                                unsafe_allow_html=True,
                            )
                st.markdown('<div style="border-bottom:1px solid var(--rp-hairline); margin:16px 0;"></div>', unsafe_allow_html=True)
