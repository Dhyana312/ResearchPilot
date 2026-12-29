"""NLP extraction, structured analysis, summarization, comparison, literature review, KG, and export tests."""

from __future__ import annotations

from database.repositories import get_dashboard_stats
from services.analysis_service import SUMMARY_FORMATS, AnalysisService
from services.comparison_service import ComparisonService
from services.knowledge_graph_service import KnowledgeGraphService
from services.literature_service import LiteratureReviewService
from services.nlp_service import extract_algorithms, extract_datasets
from services.pdf_service import upload_and_process_pdf
from utils.exporters import export_report_to_docx, export_report_to_pdf


def test_nlp_extraction_analysis_summaries_comparison_literature_kg(
    isolated_env, medical_pdf_bytes, fraud_pdf_bytes
):
    r1 = upload_and_process_pdf("medical.pdf", medical_pdf_bytes)
    r2 = upload_and_process_pdf("fraud.pdf", fraud_pdf_bytes)
    assert r1.success and r2.success

    # Direct NLP extraction checks
    algs = extract_algorithms("We combined ResNet, Vision Transformer, and XGBoost.")
    assert "ResNet" in algs and "Vision Transformer (ViT)" in algs and "XGBoost" in algs
    dss = extract_datasets("Evaluated on ChestX-ray14 and IEEE-CIS datasets.")
    assert "ChestX-ray14" in dss and "IEEE-CIS" in dss

    # 15-field structured analysis
    an_svc = AnalysisService()
    a1 = an_svc.analyze_paper(r1.paper_id, use_llm=False)
    a2 = an_svc.analyze_paper(r2.paper_id, use_llm=False)
    assert a1["success"] and a2["success"]
    assert "Vision Transformer (ViT)" in a1["analysis"]["algorithms_used"]
    assert "ChestX-ray14" in a1["analysis"]["datasets_used"]
    assert "XGBoost" in a2["analysis"]["algorithms_used"]

    # All 6 summary formats
    for fmt in SUMMARY_FORMATS:
        sres = an_svc.generate_summary(r1.paper_id, summary_format=fmt, use_llm=False)
        assert sres["success"] is True
        assert len(sres["summary"]) > 20

    # Multi-paper comparison
    cmp_res = ComparisonService(analysis_service=an_svc).compare_papers(
        [r1.paper_id, r2.paper_id], title="Medical vs Fraud ML", use_llm=False
    )
    assert cmp_res["success"] is True
    assert len(cmp_res["comparison_table"]) == 10
    assert len(cmp_res["differences"]) >= 1

    # Literature review grounded strictly in selected papers
    lit_res = LiteratureReviewService(analysis_service=an_svc).generate_review(
        [r1.paper_id, r2.paper_id],
        topic="Applied Machine Learning",
        use_llm=False,
    )
    assert lit_res["success"] is True
    assert len(lit_res["references"]) == 2
    assert "## 9. References" in lit_res["content_markdown"]
    assert "10.1234/rp.2025.001" in lit_res["content_markdown"]

    # Knowledge Graph creation & PyVis HTML rendering
    kg = KnowledgeGraphService()
    stats_kg = kg.rebuild_graph()
    assert stats_kg["nodes"] >= 5
    assert stats_kg["edges"] >= 5
    G = kg.load_networkx_graph()
    html_out = kg.render_pyvis_html(G)
    assert "<html" in html_out.lower() or "vis-network" in html_out.lower()

    # Dashboard live counters reflect persisted data
    dash = get_dashboard_stats()
    assert dash["total_papers"] == 2
    assert dash["analyzed_papers"] == 2
    assert dash["total_comparisons"] == 1
    assert dash["total_reviews"] == 1

    # DOCX & PDF exporters produce valid binary documents
    docx_bytes = export_report_to_docx("Test Report", "Subtitle", lit_res["sections"])
    pdf_bytes = export_report_to_pdf("Test Report", "Subtitle", lit_res["sections"])
    assert docx_bytes[:2] == b"PK"  # ZIP/DOCX magic
    assert pdf_bytes[:4] == b"%PDF"
