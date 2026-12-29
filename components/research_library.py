"""Research Library component: multi-PDF upload, metadata table, status, retry, logs, and indexing."""

from __future__ import annotations

import html
from pathlib import Path

import streamlit as st

from components.ui_helpers import (
    navigate_to,
    render_empty_state,
    render_page_header,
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
        "Manage all uploaded research PDFs and globally discovered papers saved from OpenAlex, Crossref, Semantic Scholar, arXiv, and PubMed.",
        eyebrow="WORKSPACE",
    )

    # Upload Panel
    with st.expander("📤  Upload Academic Research PDFs", expanded=True):
        st.caption(
            f"Supports multiple PDF uploads up to **{settings.max_upload_size_mb} MB** each. "
            "Duplicate files are automatically detected via SHA-256 content hash."
        )
        uploaded_files = st.file_uploader(
            "Choose PDF file(s)",
            type=["pdf"],
            accept_multiple_files=True,
            key="library_pdf_uploader",
            label_visibility="collapsed",
        )
        uc1, uc2, uc3 = st.columns([1.4, 1.4, 2.0])
        with uc1:
            auto_index = st.checkbox("Auto-index in ChromaDB", value=True, key="lib_auto_index")
        with uc2:
            auto_analyze = st.checkbox("Auto-run AI/NLP Analysis", value=True, key="lib_auto_analyze")
        with uc3:
            process_btn = st.button(
                "Process Uploaded PDFs",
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

    # Filter Bar
    fc1, fc2, fc3, fc4 = st.columns([2.2, 1.1, 1.1, 1.1])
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
    all_papers_unfiltered = list_papers()
    domains = ["All"] + sorted({p.domain for p in all_papers_unfiltered if p.domain})
    with fc3:
        domain_filter = st.selectbox(
            "Domain",
            domains,
            label_visibility="collapsed",
            key="lib_domain_filter",
        )
    with fc4:
        if st.button("🔄 Sync Vector Index", width="stretch", key="lib_sync_vectors_btn"):
            with st.spinner("Synchronizing SQLite chunks with ChromaDB..."):
                out = VectorService().reindex_all_papers()
            if out["failed"]:
                st.warning(
                    f"Indexed {out['succeeded']}/{out['total_papers']} papers ({out['total_chunks']} chunks). "
                    f"Issues: {'; '.join(out['failed'][:2])}"
                )
            else:
                st.success(
                    f"Synchronized {out['succeeded']} paper(s) ({out['total_chunks']} vector chunks)."
                )

    papers = list_papers(status_filter=status_filter, domain_filter=domain_filter, search_query=q)
    notebooks = list_notebooks()

    if not papers:
        render_empty_state(
            "📄",
            "No Papers Match Your View",
            "Upload one or more academic PDFs above or clear your active search filters.",
        )
        return

    st.caption(f"Showing **{len(papers)}** paper(s)")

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

        authors_disp = html.escape(p.authors_text or "Not detected")
        year_disp = str(p.publication_year) if p.publication_year else "n.d."
        doi_disp = html.escape(p.doi) if p.doi else "—"
        upload_disp = p.uploaded_at.strftime("%Y-%m-%d %H:%M") if p.uploaded_at else "—"
        size_disp = format_file_size(p.file_size_bytes or 0)

        st.markdown(
            f"""
            <div class="rp-card">
                <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:12px;">
                    <div>
                        <div class="rp-card-title">{html.escape(p.title)}</div>
                        <div class="rp-card-meta">
                            <b>Authors:</b> {authors_disp} &nbsp;|&nbsp;
                            <b>Year:</b> {year_disp} &nbsp;|&nbsp;
                            <b>DOI:</b> {doi_disp}
                        </div>
                        <div class="rp-card-meta" style="margin-bottom:6px;">
                            <b>Domain:</b> {html.escape(p.domain)} &nbsp;|&nbsp;
                            <b>Pages:</b> {p.page_count} &nbsp;|&nbsp;
                            <b>Words:</b> {p.word_count:,} &nbsp;|&nbsp;
                            <b>Chunks:</b> {p.chunk_count} &nbsp;|&nbsp;
                            <b>Size:</b> {size_disp} &nbsp;|&nbsp;
                            <b>Uploaded:</b> {upload_disp}
                        </div>
                        <div>{badges}</div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        a1, a2, a3, a4, a5, a6 = st.columns([1.0, 1.0, 1.0, 1.15, 1.0, 0.75])
        with a1:
            if st.button("🔬 Analyze", key=f"lib_an_{p.id}", width="stretch"):
                navigate_to("Paper Analysis", paper_id=p.id)
        with a2:
            if st.button("📝 Summary", key=f"lib_sum_{p.id}", width="stretch"):
                navigate_to("AI Summarizer", paper_id=p.id)
        with a3:
            if st.button("⚡ Index", key=f"lib_idx_{p.id}", width="stretch", disabled=p.chunk_count == 0):
                with st.spinner("Generating embeddings..."):
                    res = VectorService().index_paper_chunks(p.id)
                if res["success"]:
                    st.success(f"Indexed {res['indexed']} chunks.")
                    st.rerun()
                else:
                    st.error(res["error"])
        with a4:
            if st.button("🔁 Retry Extract", key=f"lib_retry_{p.id}", width="stretch"):
                with st.spinner("Re-extracting PDF..."):
                    rr = retry_paper_processing(p.id)
                if rr.success:
                    st.success(rr.message)
                    st.rerun()
                else:
                    st.warning(rr.message)
        with a5:
            if notebooks:
                nb_options = {nb["id"]: nb["name"] for nb in notebooks}
                sel_nb = st.selectbox(
                    "Notebook",
                    options=list(nb_options.keys()),
                    format_func=lambda nid: f"+ {nb_options[nid][:16]}",
                    index=None,
                    placeholder="Add to...",
                    label_visibility="collapsed",
                    key=f"lib_nb_sel_{p.id}",
                )
                if sel_nb is not None:
                    added = add_paper_to_notebook(sel_nb, p.id)
                    if added:
                        st.toast(f"Added to {nb_options[sel_nb]}")
                    else:
                        st.toast("Already in that notebook")
            else:
                st.caption("No notebooks")
        with a6:
            if st.button("🗑️", key=f"lib_del_{p.id}", help="Delete paper", width="stretch"):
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
