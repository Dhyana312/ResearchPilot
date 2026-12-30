"""My Sources component — Clean academic document ledger and PDF ingestion."""

from __future__ import annotations

import html
from pathlib import Path

import streamlit as st

from components.ui_helpers import (
    navigate_to,
    render_empty_state,
    render_page_header,
    render_stat_strip,
    status_badge,
)
from config.settings import get_settings
from database.repositories import (
    add_paper_to_notebook,
    delete_paper_record,
    list_notebooks,
    list_papers,
)
from services.analysis_service import AnalysisService
from services.knowledge_graph_service import KnowledgeGraphService
from services.pdf_service import retry_paper_processing, upload_and_process_pdf
from services.vector_service import VectorService
from utils.helpers import format_file_size


def render_research_library() -> None:
    settings = get_settings()
    render_page_header(
        "My Sources",
        "Manage uploaded PDF manuscripts and saved papers from OpenAlex, Crossref, Semantic Scholar, arXiv, and PubMed.",
        eyebrow="WORKSPACE SOURCE LEDGER",
    )

    all_papers_unfiltered = list_papers()
    total_cnt = len(all_papers_unfiltered)
    indexed_cnt = sum(1 for p in all_papers_unfiltered if p.is_indexed)
    analyzed_cnt = sum(1 for p in all_papers_unfiltered if p.is_analyzed)
    chunks_cnt = sum(int(p.chunk_count or 0) for p in all_papers_unfiltered)

    render_stat_strip(
        [
            ("Saved Sources", total_cnt, "Total documents"),
            ("Vector Indexed", indexed_cnt, f"{chunks_cnt:,} chunks"),
            ("15-Field Analyzed", analyzed_cnt, "Structured schema"),
            ("PDF Limit", f"{settings.max_upload_size_mb} MB", "SHA-256 deduplicated"),
        ]
    )

    # Clean Upload Panel
    with st.expander("Upload Academic Research PDFs", expanded=(total_cnt == 0), icon=":material/upload_file:"):
        st.caption(
            f"Upload multiple PDFs (up to **{settings.max_upload_size_mb} MB** each). "
            "Duplicates are detected automatically via SHA-256 hash."
        )
        uploaded_files = st.file_uploader(
            "Choose PDF file(s)",
            type=["pdf"],
            accept_multiple_files=True,
            key="library_pdf_uploader",
            label_visibility="collapsed",
        )
        uc1, uc2, uc3 = st.columns([1.4, 1.4, 2.0], vertical_alignment="center")
        with uc1:
            auto_index = st.checkbox("Auto-index in ChromaDB", value=True, key="lib_auto_index")
        with uc2:
            auto_analyze = st.checkbox("Auto-run AI/NLP Analysis", value=True, key="lib_auto_analyze")
        with uc3:
            process_btn = st.button(
                "Process Uploaded PDFs",
                icon=":material/upload:",
                type="primary",
                disabled=not uploaded_files,
                width="stretch",
                key="lib_process_uploads_btn",
            )

        if process_btn and uploaded_files:
            vec_service = VectorService()
            an_service = AnalysisService()
            kg_service = KnowledgeGraphService()
            prog = st.progress(0, text="Starting upload pipeline...")
            any_success = False

            for i, uf in enumerate(uploaded_files, start=1):
                prog.progress(
                    (i - 1) / len(uploaded_files),
                    text=f"Processing ({i}/{len(uploaded_files)}): {uf.name}",
                )
                content = uf.read()
                res = upload_and_process_pdf(uf.name, content)
                if res.is_duplicate:
                    st.warning(f"**{uf.name}**: {res.message}")
                elif not res.success:
                    st.error(f"**{uf.name}**: {res.message}")
                else:
                    any_success = True
                    detail_notes = []
                    if auto_index and res.paper_id:
                        idx_res = vec_service.index_paper_chunks(res.paper_id)
                        if idx_res["success"]:
                            detail_notes.append(f"indexed {idx_res['indexed']} chunks")
                        else:
                            detail_notes.append(f"indexing deferred ({idx_res['error']})")
                    if auto_analyze and res.paper_id:
                        an_res = an_service.analyze_paper(res.paper_id, use_llm=settings.is_llm_configured)
                        if an_res["success"]:
                            detail_notes.append(f"analyzed ({an_res['extraction_method']})")
                    suffix = f" — {', '.join(detail_notes)}" if detail_notes else ""
                    st.success(f"**{uf.name}**: {res.message}{suffix}")

            if any_success and auto_analyze:
                kg_service.rebuild_graph()
            prog.progress(1.0, text="Upload pipeline complete.")

    # Filter & Sync Bar
    fc1, fc2, fc3, fc4 = st.columns([2.2, 1.1, 1.1, 1.15], vertical_alignment="center")
    with fc1:
        q = st.text_input(
            "Filter papers",
            placeholder="Filter by title, author, DOI, domain, or filename...",
            label_visibility="collapsed",
            key="lib_filter_query",
        )
    with fc2:
        status_filter = st.selectbox(
            "Status",
            ["All", "completed", "needs_ocr", "failed", "pending"],
            label_visibility="collapsed",
            key="lib_status_filter",
        )
    domains = ["All"] + sorted({p.domain for p in all_papers_unfiltered if p.domain})
    with fc3:
        domain_filter = st.selectbox(
            "Domain",
            domains,
            label_visibility="collapsed",
            key="lib_domain_filter",
        )
    with fc4:
        if st.button("Sync Index", icon=":material/sync:", width="stretch", key="lib_sync_vectors_btn"):
            with st.spinner("Synchronizing SQLite chunks with ChromaDB..."):
                out = VectorService().reindex_all_papers()
            if out["failed"]:
                st.warning(
                    f"Indexed {out['succeeded']}/{out['total_papers']} papers ({out['total_chunks']} chunks). "
                    f"Issues: {'; '.join(out['failed'][:2])}"
                )
            else:
                st.success(f"Synchronized {out['succeeded']} paper(s) ({out['total_chunks']} vector chunks).")

    papers = list_papers(status_filter=status_filter, domain_filter=domain_filter, search_query=q)
    notebooks = list_notebooks()

    if not papers:
        render_empty_state(
            "PDF",
            "No Sources Match Your View",
            "Upload one or more academic PDFs above, save papers from Discover Research, or clear active filters.",
        )
        return

    st.caption(f"Showing **{len(papers)}** source(s)")

    # Clean Open Ledger Rows (No stacked white boxes)
    for p in papers:
        badges = status_badge(p.processing_status)
        if p.source_type == "discovered_api":
            badges += status_badge("discovered")
        if p.is_open_access:
            badges += status_badge("open_access")
        if p.is_indexed:
            badges += status_badge("indexed")
        if p.is_analyzed:
            badges += status_badge("analyzed")

        authors_disp = html.escape(p.authors_text or "Authors not detected")
        year_disp = str(p.publication_year) if p.publication_year else "n.d."
        doi_disp = html.escape(p.doi) if p.doi else "—"
        upload_disp = p.uploaded_at.strftime("%Y-%m-%d") if p.uploaded_at else "—"
        size_disp = format_file_size(p.file_size_bytes or 0)

        st.markdown(
            f'<div class="rp-feed-item">'
            f'<div style="margin-bottom:5px;">{badges}</div>'
            f'<div class="rp-feed-title">{html.escape(p.title)}</div>'
            f'<div class="rp-feed-meta">'
            f'<b>{authors_disp}</b> · {year_disp} · {html.escape(p.domain)} · DOI {doi_disp} · '
            f'{p.page_count}p · {p.word_count:,}w · {p.chunk_count} chunks · {size_disp} · {upload_disp}'
            f"</div></div>",
            unsafe_allow_html=True,
        )

        with st.container(horizontal=True, gap="medium"):
            if st.button("Analyse Paper", type="tertiary", icon=":material/biotech:", key=f"lib_an_{p.id}"):
                navigate_to("Paper Analysis", paper_id=p.id)
            if st.button("Summarise", type="tertiary", icon=":material/summarize:", key=f"lib_sum_{p.id}"):
                navigate_to("AI Summarizer", paper_id=p.id)
            if st.button("Index Vectors", type="tertiary", icon=":material/bolt:", key=f"lib_idx_{p.id}", disabled=p.chunk_count == 0):
                with st.spinner("Generating embeddings..."):
                    res = VectorService().index_paper_chunks(p.id)
                if res["success"]:
                    st.success(f"Indexed {res['indexed']} chunks.")
                    st.rerun()
                else:
                    st.error(res["error"])
            if st.button("Re-extract PDF", type="tertiary", icon=":material/refresh:", key=f"lib_retry_{p.id}"):
                with st.spinner("Re-extracting PDF..."):
                    rr = retry_paper_processing(p.id)
                if rr.success:
                    st.success(rr.message)
                    st.rerun()
                else:
                    st.warning(rr.message)

        lib_nb_col, lib_del_col, _ = st.columns([1.4, 0.9, 2.7], vertical_alignment="center")
        with lib_nb_col:
            if notebooks:
                nb_options = {nb["id"]: nb["name"] for nb in notebooks}
                sel_nb = st.selectbox(
                    "Notebook",
                    options=list(nb_options.keys()),
                    format_func=lambda nid: f"+ {nb_options[nid][:22]}",
                    index=None,
                    placeholder="Add to notebook...",
                    label_visibility="collapsed",
                    key=f"lib_nb_sel_{p.id}",
                )
                if sel_nb is not None:
                    added = add_paper_to_notebook(sel_nb, p.id)
                    st.toast(f"Added to {nb_options[sel_nb]}" if added else "Already in that notebook")
        with lib_del_col:
            if st.button("Delete Source", icon=":material/delete:", key=f"lib_del_{p.id}", width="stretch"):
                VectorService().delete_paper_vectors(p.id)
                old_path = delete_paper_record(p.id)
                if old_path and Path(old_path).exists():
                    try:
                        Path(old_path).unlink()
                    except OSError:
                        pass
                KnowledgeGraphService().rebuild_graph()
                st.success("Paper deleted.")
                st.rerun()

        if p.processing_error:
            st.error(f"Processing note: {p.processing_error}")

        with st.expander(f"Processing Log — {p.file_name}", expanded=False):
            st.code(p.processing_log or "No processing logs recorded.", language="text")
