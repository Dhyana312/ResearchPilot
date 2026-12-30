"""Regenerated editorial introduction landing page for ResearchPilot."""

from __future__ import annotations

import textwrap

import streamlit as st

LANDING_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600&family=Manrope:wght@600;700;800&display=swap');

html {
    scroll-behavior: smooth !important;
}

section[data-testid="stSidebar"],
[data-testid="stSidebarCollapsedControl"],
header[data-testid="stHeader"],
#MainMenu,
footer {
    display: none !important;
    visibility: hidden !important;
}

.stApp {
    background: #FAFAFF !important;
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
    color: #18243B !important;
}

.main .block-container {
    padding: 0 !important;
    max-width: 100% !important;
}

[data-testid="stMarkdownContainer"] {
    width: 100% !important;
}

@keyframes rpFadeUp {
    from { opacity: 0; transform: translateY(14px); }
    to { opacity: 1; transform: translateY(0); }
}

@keyframes rpFloatSlow {
    0%, 100% { transform: translateY(0px); }
    50% { transform: translateY(-6px); }
}

@keyframes rpFloatAlt {
    0%, 100% { transform: translateY(0px); }
    50% { transform: translateY(5px); }
}

@keyframes rpPulse {
    0%, 100% { opacity: 0.72; }
    50% { opacity: 1; }
}

.rp-lp-root {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    color: #18243B;
    width: 100%;
    overflow-x: hidden;
}

.rp-lp-container {
    max-width: 1340px;
    margin: 0 auto;
    padding: 0 36px;
}

/* Floating Pill Navbar */
.rp-lp-nav-wrap {
    position: fixed !important;
    top: 20px !important;
    left: 50% !important;
    transform: translateX(-50%) !important;
    width: min(1340px, calc(100% - 40px)) !important;
    z-index: 120 !important;
    background: rgba(255, 255, 255, 0.86) !important;
    backdrop-filter: blur(14px) !important;
    -webkit-backdrop-filter: blur(14px) !important;
    border: 1px solid rgba(24, 36, 59, 0.09) !important;
    border-radius: 14px !important;
    box-shadow: 0 8px 28px rgba(24, 36, 59, 0.06) !important;
}

.rp-lp-nav {
    width: 100%;
    padding: 11px 22px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 18px;
}

.rp-lp-nav-actions {
    display: flex;
    align-items: center;
    gap: 10px;
}

.rp-lp-brand {
    display: flex;
    align-items: center;
    gap: 10px;
    text-decoration: none !important;
    color: #18243B !important;
}

.rp-lp-logo {
    width: 34px;
    height: 34px;
    border-radius: 9px;
    background: linear-gradient(135deg, #315BDB 0%, #8270E8 100%);
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
}

.rp-lp-brand-name {
    font-family: 'Manrope', 'Inter', sans-serif;
    font-size: 19px;
    font-weight: 800;
    letter-spacing: -0.028em;
    color: #18243B;
}

.rp-lp-links {
    display: flex;
    align-items: center;
    gap: 28px;
}

.rp-lp-link {
    text-decoration: none !important;
    color: #697386 !important;
    font-size: 14.5px;
    font-weight: 600;
    transition: color 0.16s ease;
}

.rp-lp-link:hover { color: #315BDB !important; }

.rp-lp-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
    text-decoration: none !important;
    border-radius: 9px;
    font-size: 14.5px;
    font-weight: 600;
    padding: 9px 18px;
    transition: all 0.16s ease;
    cursor: pointer;
    white-space: nowrap;
}

.rp-lp-btn-primary {
    background: #315BDB;
    color: #FFFFFF !important;
    border: 1px solid #315BDB;
}

.rp-lp-btn-primary:hover {
    background: #2548B8;
    border-color: #2548B8;
    transform: translateY(-1px);
    color: #FFFFFF !important;
}

.rp-lp-btn-secondary {
    background: rgba(255, 255, 255, 0.85);
    color: #18243B !important;
    border: 1px solid rgba(24, 36, 59, 0.16);
}

.rp-lp-btn-secondary:hover {
    border-color: #315BDB;
    color: #315BDB !important;
    background: #FFFFFF;
}

.rp-lp-btn-lg {
    font-size: 15.5px;
    padding: 13px 26px;
    border-radius: 10px;
}

/* Split Architectural Hero */
.rp-lp-hero {
    padding: 118px 0 64px 0;
    display: grid;
    grid-template-columns: minmax(0, 1.05fr) minmax(0, 1fr);
    gap: 52px;
    align-items: center;
    animation: rpFadeUp 0.55s ease-out both;
}

.rp-lp-eyebrow {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: #315BDB;
    margin-bottom: 18px;
}

.rp-lp-eyebrow-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #315BDB;
    animation: rpPulse 2.4s ease-in-out infinite;
}

.rp-lp-h1 {
    font-family: 'Manrope', 'Inter', sans-serif !important;
    font-size: 54px !important;
    font-weight: 800 !important;
    letter-spacing: -0.036em !important;
    line-height: 1.09 !important;
    color: #18243B !important;
    margin: 0 0 18px 0 !important;
}

.rp-lp-grad-text {
    background: linear-gradient(110deg, #315BDB 0%, #8270E8 62%, #0E7490 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
}

.rp-lp-hero-sub {
    font-size: 18.5px;
    line-height: 1.62;
    color: #697386;
    max-width: 540px;
    margin: 0 0 30px 0;
}

.rp-lp-cta-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 14px;
}

/* Editorial Visual Stage (Transparent Glass Canvas over Particle Network) */
.rp-lp-visual-stage {
    position: relative;
    width: 100%;
    aspect-ratio: 1.08 / 1;
    border-radius: 18px;
    background: rgba(255, 255, 255, 0.56);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    border: 1px solid rgba(24, 36, 59, 0.10);
    overflow: hidden;
}

.rp-lp-float-card {
    position: absolute;
    background: rgba(255, 255, 255, 0.90);
    backdrop-filter: blur(10px);
    -webkit-backdrop-filter: blur(10px);
    border: 1px solid rgba(24, 36, 59, 0.11);
    border-radius: 11px;
    padding: 11px 14px;
    box-shadow: 0 8px 24px rgba(24, 36, 59, 0.06);
    max-width: 215px;
}

.rp-lp-fc-1 { top: 9%; left: 6%; animation: rpFloatSlow 6s ease-in-out infinite; }
.rp-lp-fc-2 { top: 38%; right: 5%; animation: rpFloatAlt 7s ease-in-out infinite; }
.rp-lp-fc-3 { bottom: 9%; left: 13%; animation: rpFloatSlow 6.8s ease-in-out infinite; }

.rp-lp-fc-tag {
    font-family: 'JetBrains Mono', monospace;
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    padding: 2px 7px;
    border-radius: 4px;
    display: inline-block;
    margin-bottom: 5px;
}

.rp-lp-fc-title {
    font-family: 'Manrope', 'Inter', sans-serif;
    font-size: 13.5px;
    font-weight: 700;
    color: #18243B;
    line-height: 1.3;
    margin-bottom: 3px;
}

.rp-lp-fc-meta {
    font-size: 11.5px;
    color: #697386;
    line-height: 1.35;
}

/* Open Capability Strip (No Heavy Outer Box) */
.rp-lp-cap-wrap {
    border-top: 1px solid rgba(24, 36, 59, 0.085);
    border-bottom: 1px solid rgba(24, 36, 59, 0.085);
    background: rgba(255, 255, 255, 0.48);
    backdrop-filter: blur(8px);
    padding: 22px 0;
}

.rp-lp-cap-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 18px;
    align-items: center;
}

.rp-lp-cap-item {
    display: flex;
    align-items: center;
    gap: 11px;
    justify-content: center;
}

.rp-lp-cap-icon {
    width: 32px;
    height: 32px;
    border-radius: 8px;
    background: rgba(49, 91, 219, 0.08);
    color: #315BDB;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
}

.rp-lp-cap-text {
    font-size: 14.5px;
    font-weight: 600;
    color: #18243B;
}

/* Sections */
.rp-lp-section {
    padding: 78px 0 36px 0;
}

.rp-lp-sec-head {
    max-width: 680px;
    margin: 0 0 40px 0;
}

.rp-lp-sec-kicker {
    font-family: 'JetBrains Mono', monospace;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: #315BDB;
    margin-bottom: 8px;
}

.rp-lp-sec-title {
    font-family: 'Manrope', 'Inter', sans-serif !important;
    font-size: 36px !important;
    font-weight: 800 !important;
    letter-spacing: -0.028em !important;
    color: #18243B !important;
    line-height: 1.18 !important;
    margin: 0 0 10px 0 !important;
}

.rp-lp-sec-sub {
    font-size: 17px;
    line-height: 1.6;
    color: #697386;
    margin: 0;
}

/* Open Editorial Feature Matrix (Replaces 8 Repetitive White Boxes) */
.rp-lp-feat-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 24px 26px;
}

.rp-lp-feat-card {
    background: transparent;
    border-top: 1px solid rgba(24, 36, 59, 0.14);
    padding: 20px 6px 8px 6px;
    transition: border-color 0.18s ease, background-color 0.18s ease;
}

.rp-lp-feat-card:hover {
    border-top-color: #315BDB;
    background: rgba(255, 255, 255, 0.55);
}

.rp-lp-feat-icon {
    width: 38px;
    height: 38px;
    border-radius: 9px;
    display: flex;
    align-items: center;
    justify-content: center;
    margin-bottom: 14px;
}

.rp-lp-feat-title {
    font-family: 'Manrope', 'Inter', sans-serif;
    font-size: 18px;
    font-weight: 700;
    color: #18243B;
    margin: 0 0 7px 0;
    line-height: 1.3;
}

.rp-lp-feat-desc {
    font-size: 14.5px;
    line-height: 1.6;
    color: #697386;
    margin: 0;
}

/* Connected Horizontal Workflow Timeline */
.rp-lp-timeline {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 18px;
    position: relative;
    margin-top: 24px;
}

.rp-lp-timeline::before {
    content: "";
    position: absolute;
    top: 22px;
    left: 6%;
    right: 6%;
    height: 1.5px;
    background: linear-gradient(90deg, #315BDB 0%, #8270E8 52%, #55C6E8 100%);
    opacity: 0.35;
    z-index: 0;
}

.rp-lp-step {
    position: relative;
    z-index: 1;
    padding: 0 4px;
}

.rp-lp-step-num {
    width: 44px;
    height: 44px;
    border-radius: 50%;
    margin: 0 0 14px 0;
    background: #FAFAFF;
    border: 2px solid #315BDB;
    display: flex;
    align-items: center;
    justify-content: center;
    font-family: 'JetBrains Mono', monospace;
    font-size: 14px;
    font-weight: 700;
    color: #315BDB;
}

.rp-lp-step-title {
    font-family: 'Manrope', 'Inter', sans-serif;
    font-size: 16.5px;
    font-weight: 700;
    color: #18243B;
    margin-bottom: 5px;
}

.rp-lp-step-desc {
    font-size: 14px;
    line-height: 1.52;
    color: #697386;
}

/* About Split Architecture Band */
.rp-lp-about-box {
    margin-top: 54px;
    background: rgba(255, 255, 255, 0.58);
    backdrop-filter: blur(10px);
    -webkit-backdrop-filter: blur(10px);
    border-top: 1px solid rgba(24, 36, 59, 0.12);
    border-bottom: 1px solid rgba(24, 36, 59, 0.12);
    padding: 36px 24px;
    display: grid;
    grid-template-columns: 1.15fr 1fr;
    gap: 40px;
    align-items: center;
}

.rp-lp-about-title {
    font-family: 'Manrope', 'Inter', sans-serif;
    font-size: 26px;
    font-weight: 800;
    color: #18243B;
    margin: 0 0 12px 0;
    letter-spacing: -0.02em;
}

.rp-lp-about-text {
    font-size: 16px;
    line-height: 1.66;
    color: #364154;
    margin: 0;
}

.rp-lp-about-pills {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 16px;
}

.rp-lp-about-pill {
    border-left: 2px solid rgba(49, 91, 219, 0.35);
    padding: 4px 0 4px 14px;
}

.rp-lp-about-pill-t {
    font-size: 14.5px;
    font-weight: 700;
    color: #18243B;
    margin-bottom: 3px;
}

.rp-lp-about-pill-d {
    font-size: 13.5px;
    color: #697386;
    line-height: 1.45;
}

/* Final CTA Band */
.rp-lp-cta-box {
    margin: 64px 0 56px 0;
    border-radius: 16px;
    padding: 56px 36px;
    text-align: center;
    background: rgba(255, 255, 255, 0.66);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    border: 1px solid rgba(49, 91, 219, 0.14);
}

.rp-lp-cta-h {
    font-family: 'Manrope', 'Inter', sans-serif !important;
    font-size: 38px !important;
    font-weight: 800 !important;
    letter-spacing: -0.03em !important;
    color: #18243B !important;
    margin: 0 0 12px 0 !important;
    line-height: 1.16 !important;
}

.rp-lp-cta-sub {
    font-size: 18px;
    color: #697386;
    max-width: 560px;
    margin: 0 auto 28px auto;
    line-height: 1.58;
}

/* Footer */
.rp-lp-footer {
    border-top: 1px solid rgba(24, 36, 59, 0.09);
    background: rgba(255, 255, 255, 0.72);
    backdrop-filter: blur(10px);
    padding: 40px 0 32px 0;
}

.rp-lp-footer-inner {
    max-width: 1220px;
    margin: 0 auto;
    padding: 0 32px;
    display: flex;
    flex-wrap: wrap;
    align-items: flex-start;
    justify-content: space-between;
    gap: 32px;
}

.rp-lp-footer-desc {
    font-size: 14.5px;
    color: #697386;
    max-width: 400px;
    line-height: 1.58;
    margin: 10px 0 0 0;
}

.rp-lp-footer-links {
    display: flex;
    flex-wrap: wrap;
    gap: 24px;
    align-items: center;
    padding-top: 4px;
}

.rp-lp-footer-bottom {
    max-width: 1220px;
    margin: 24px auto 0 auto;
    padding: 18px 32px 0 32px;
    border-top: 1px solid rgba(24, 36, 59, 0.07);
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 12px;
    font-size: 13.5px;
    color: #697386;
}

@media (max-width: 1080px) {
    .rp-lp-hero { grid-template-columns: 1fr; padding: 98px 0 40px 0; gap: 36px; }
    .rp-lp-h1 { font-size: 42px !important; }
    .rp-lp-feat-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .rp-lp-timeline { grid-template-columns: repeat(3, minmax(0, 1fr)); row-gap: 26px; }
    .rp-lp-timeline::before { display: none; }
    .rp-lp-about-box { grid-template-columns: 1fr; }
    .rp-lp-cap-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}

@media (max-width: 680px) {
    .rp-lp-nav { padding: 12px 16px; }
    .rp-lp-links { display: none; }
    .rp-lp-container { padding: 0 18px; }
    .rp-lp-h1 { font-size: 34px !important; }
    .rp-lp-sec-title { font-size: 28px !important; }
    .rp-lp-cta-h { font-size: 28px !important; }
    .rp-lp-feat-grid { grid-template-columns: 1fr; }
    .rp-lp-timeline { grid-template-columns: 1fr; }
    .rp-lp-cap-grid { grid-template-columns: 1fr; }
    .rp-lp-about-pills { grid-template-columns: 1fr; }
    .rp-lp-float-card { max-width: 155px; padding: 9px 11px; }
}
</style>
"""


def _svg_icon(path_d: str, color: str = "#315BDB", size: int = 20) -> str:
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">'
        f"{path_d}</svg>"
    )


def _brand_logo_svg() -> str:
    return (
        '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" '
        'stroke="#FFFFFF" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="12" cy="5" r="2.2"/><circle cx="5.5" cy="17.5" r="2.2"/>'
        '<circle cx="18.5" cy="17.5" r="2.2"/>'
        '<path d="M10.8 6.8 6.7 15.6M13.2 6.8l4.1 8.8M7.7 17.5h8.6"/></svg>'
    )


def _build_landing_html() -> str:
    logo_svg = _brand_logo_svg()

    features = [
        (
            "Global Research Discovery",
            "Search OpenAlex, Crossref, Semantic Scholar, arXiv, and PubMed in parallel with smart deduplication.",
            "rgba(49, 91, 219, 0.09)",
            "#315BDB",
            '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
        ),
        (
            "Intelligent Paper Analysis",
            "Extract structured objectives, methodologies, algorithms, datasets, metrics, contributions, and limitations.",
            "rgba(130, 112, 232, 0.11)",
            "#8270E8",
            '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><path d="M9 13h6M9 17h4"/>',
        ),
        (
            "AI Summarization",
            "Generate concise, detailed, technical, methodology, findings, and limitations summaries with DOCX/PDF export.",
            "rgba(85, 198, 232, 0.14)",
            "#0E7490",
            '<path d="M12 3l1.9 4.6L18.5 9.5l-4.6 1.9L12 16l-1.9-4.6L5.5 9.5l4.6-1.9L12 3z"/>',
        ),
        (
            "Semantic & Hybrid Search",
            "Combine BM25 keyword precision, ChromaDB vector similarity, rank fusion, and cross-encoder reranking.",
            "rgba(49, 91, 219, 0.09)",
            "#315BDB",
            '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3"/><path d="M8 11h6M11 8v6"/>',
        ),
        (
            "Research Assistant",
            "Ask evidence-based questions across notebooks or selected papers with inline citations and page numbers.",
            "rgba(130, 112, 232, 0.11)",
            "#8270E8",
            '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/><path d="M8 9h8M8 13h5"/>',
        ),
        (
            "Paper Comparison",
            "Compare multiple studies side-by-side across methods, datasets, evaluation metrics, and trade-offs.",
            "rgba(16, 185, 129, 0.10)",
            "#047857",
            '<path d="M3 6h18M7 6v14M17 6v14M3 12h4M17 12h4M10 16h4"/>',
        ),
        (
            "Literature Review Generation",
            "Synthesize structured academic reviews grounded strictly in your selected papers with verified references.",
            "rgba(217, 119, 6, 0.10)",
            "#B45309",
            '<path d="M2 6a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2v14a2 2 0 0 0-2-2H4a2 2 0 0 1-2-2V6z"/><path d="M22 6a2 2 0 0 0-2-2h-6a2 2 0 0 0-2 2v14a2 2 0 0 1 2-2h6a2 2 0 0 0 2-2V6z"/>',
        ),
        (
            "Interactive Knowledge Graphs",
            "Visualize connections linking papers, authors, algorithms, datasets, methodologies, and research domains.",
            "rgba(85, 198, 232, 0.14)",
            "#0E7490",
            '<circle cx="12" cy="5" r="2.5"/><circle cx="5" cy="18" r="2.5"/><circle cx="19" cy="18" r="2.5"/><path d="M10.7 7.1 6.3 15.8M13.3 7.1l4.4 8.7M7.5 18h9"/>',
        ),
    ]

    feature_cards_html = "\n".join(
        f'<div class="rp-lp-feat-card">'
        f'<div class="rp-lp-feat-icon" style="background:{bg};">{_svg_icon(svg_d, col, 20)}</div>'
        f'<h3 class="rp-lp-feat-title">{title}</h3>'
        f'<p class="rp-lp-feat-desc">{desc}</p>'
        f"</div>"
        for title, desc, bg, col, svg_d in features
    )

    capabilities = [
        ("Intelligent Research Discovery", '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3"/>'),
        ("AI-Powered Paper Analysis", '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M9 14l2 2 4-4"/>'),
        ("Knowledge Exploration", '<circle cx="12" cy="5" r="2"/><circle cx="6" cy="17" r="2"/><circle cx="18" cy="17" r="2"/><path d="M11 6.8 7 15M13 6.8l4 8.2M8 17h8"/>'),
        ("Evidence-Based Insights", '<path d="M12 2l8 4v6c0 5-3.5 9-8 10-4.5-1-8-5-8-10V6l8-4z"/><path d="M9 12l2 2 4-4"/>'),
    ]
    cap_html = "\n".join(
        f'<div class="rp-lp-cap-item">'
        f'<div class="rp-lp-cap-icon">{_svg_icon(svg_d, "#315BDB", 17)}</div>'
        f'<span class="rp-lp-cap-text">{label}</span>'
        f"</div>"
        for label, svg_d in capabilities
    )

    steps = [
        ("01", "Discover Papers", "Query global academic APIs in parallel and deduplicate results."),
        ("02", "Upload & Organise", "Import PDFs or discovered studies into structured notebooks."),
        ("03", "Analyse with AI", "Extract methodologies, datasets, algorithms, and key metrics."),
        ("04", "Compare Research", "Align multiple papers side-by-side to reveal trade-offs."),
        ("05", "Discover Insights", "Synthesize cited answers, reviews, and knowledge graphs."),
    ]
    steps_html = "\n".join(
        f'<div class="rp-lp-step">'
        f'<div class="rp-lp-step-num">{num}</div>'
        f'<div class="rp-lp-step-title">{title}</div>'
        f'<div class="rp-lp-step-desc">{desc}</div>'
        f"</div>"
        for num, title, desc in steps
    )

    raw_html = f"""
<div class="rp-lp-root" id="top">
<header class="rp-lp-nav-wrap">
<nav class="rp-lp-nav" aria-label="Primary navigation">
<a href="#top" class="rp-lp-brand">
<div class="rp-lp-logo">{logo_svg}</div>
<span class="rp-lp-brand-name">ResearchPilot</span>
</a>
<div class="rp-lp-links">
<a href="#top" class="rp-lp-link">Home</a>
<a href="#features" class="rp-lp-link">Features</a>
<a href="#about" class="rp-lp-link">About</a>
</div>
<div class="rp-lp-nav-actions">
<a href="?view=login" target="_self" class="rp-lp-btn rp-lp-btn-secondary">Sign In</a>
<a href="?view=register" target="_self" class="rp-lp-btn rp-lp-btn-primary">Get Started &rarr;</a>
</div>
</nav>
</header>

<section class="rp-lp-container">
<div class="rp-lp-hero">
<div>
<div class="rp-lp-eyebrow">
<span class="rp-lp-eyebrow-dot"></span>
AI-Powered Research Intelligence
</div>
<h1 class="rp-lp-h1">
Research smarter.<br/>
<span class="rp-lp-grad-text">Discover beyond papers.</span>
</h1>
<p class="rp-lp-hero-sub">
Explore academic research, uncover meaningful insights and connect knowledge with intelligent AI-powered research tools.
</p>
<div class="rp-lp-cta-row">
<a href="?view=register" target="_self" class="rp-lp-btn rp-lp-btn-primary rp-lp-btn-lg">Explore ResearchPilot &rarr;</a>
<a href="#features" class="rp-lp-btn rp-lp-btn-secondary rp-lp-btn-lg">Discover Features</a>
</div>
</div>

<div class="rp-lp-visual-stage" aria-label="Abstract scientific knowledge network illustration">
<svg viewBox="0 0 560 520" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg" style="position:absolute;inset:0;">
<defs>
<linearGradient id="rpEdgeA" x1="0%" y1="0%" x2="100%" y2="100%">
<stop offset="0%" stop-color="#315BDB" stop-opacity="0.45"/>
<stop offset="100%" stop-color="#8270E8" stop-opacity="0.45"/>
</linearGradient>
<linearGradient id="rpEdgeB" x1="0%" y1="100%" x2="100%" y2="0%">
<stop offset="0%" stop-color="#8270E8" stop-opacity="0.42"/>
<stop offset="100%" stop-color="#55C6E8" stop-opacity="0.5"/>
</linearGradient>
<radialGradient id="rpHalo" cx="50%" cy="50%" r="50%">
<stop offset="0%" stop-color="#8270E8" stop-opacity="0.18"/>
<stop offset="55%" stop-color="#315BDB" stop-opacity="0.07"/>
<stop offset="100%" stop-color="#315BDB" stop-opacity="0"/>
</radialGradient>
</defs>
<circle cx="280" cy="260" r="210" fill="url(#rpHalo)"/>
<circle cx="280" cy="260" r="145" fill="none" stroke="#CBD6EE" stroke-width="1" stroke-dasharray="4 6"/>
<circle cx="280" cy="260" r="215" fill="none" stroke="#DCE4F4" stroke-width="1"/>
<path d="M125 125 Q 210 175 280 250" stroke="url(#rpEdgeA)" stroke-width="2.2" fill="none"/>
<path d="M430 235 Q 355 245 280 250" stroke="url(#rpEdgeB)" stroke-width="2.2" fill="none"/>
<path d="M185 405 Q 235 335 280 250" stroke="url(#rpEdgeA)" stroke-width="2.2" fill="none"/>
<path d="M125 125 Q 290 85 400 120" stroke="#9FB2DF" stroke-width="1.4" stroke-dasharray="5 5" fill="none"/>
<path d="M400 120 Q 430 180 430 235" stroke="#55C6E8" stroke-width="1.6" fill="none"/>
<path d="M430 235 Q 410 355 375 395" stroke="#8270E8" stroke-width="1.6" fill="none"/>
<path d="M185 405 Q 280 440 375 395" stroke="#9FB2DF" stroke-width="1.4" stroke-dasharray="5 5" fill="none"/>
<path d="M98 280 Q 190 270 280 250" stroke="#A6B7DF" stroke-width="1.5" fill="none"/>
<circle cx="280" cy="250" r="34" fill="#FFFFFF" stroke="#315BDB" stroke-width="2.4"/>
<circle cx="280" cy="250" r="24" fill="rgba(49,91,219,0.09)"/>
<circle cx="280" cy="250" r="8" fill="#315BDB"/>
<circle cx="400" cy="120" r="11" fill="#8270E8" fill-opacity="0.9"/>
<circle cx="400" cy="120" r="18" fill="#8270E8" fill-opacity="0.14"/>
<circle cx="98" cy="280" r="10" fill="#55C6E8" fill-opacity="0.95"/>
<circle cx="98" cy="280" r="17" fill="#55C6E8" fill-opacity="0.16"/>
<circle cx="375" cy="395" r="11" fill="#315BDB" fill-opacity="0.88"/>
<circle cx="375" cy="395" r="18" fill="#315BDB" fill-opacity="0.14"/>
<circle cx="195" cy="195" r="5" fill="#8270E8"/>
<circle cx="345" cy="310" r="5" fill="#55C6E8"/>
<circle cx="240" cy="340" r="4.5" fill="#315BDB"/>
<circle cx="340" cy="175" r="4.5" fill="#8270E8"/>
</svg>

<div class="rp-lp-float-card rp-lp-fc-1">
<span class="rp-lp-fc-tag" style="background:rgba(49,91,219,0.09);color:#315BDB;">Paper Analysis</span>
<div class="rp-lp-fc-title">Transformer Architectures</div>
<div class="rp-lp-fc-meta">Methodology &bull; Metrics &bull; Gaps</div>
</div>

<div class="rp-lp-float-card rp-lp-fc-2">
<span class="rp-lp-fc-tag" style="background:rgba(130,112,232,0.12);color:#8270E8;">RAG Citation</span>
<div class="rp-lp-fc-title">Source-Grounded Insight</div>
<div class="rp-lp-fc-meta">[Source 1] &bull; Verified excerpt</div>
</div>

<div class="rp-lp-float-card rp-lp-fc-3">
<span class="rp-lp-fc-tag" style="background:rgba(85,198,232,0.15);color:#0E7490;">Knowledge Graph</span>
<div class="rp-lp-fc-title">Datasets &amp; Algorithms</div>
<div class="rp-lp-fc-meta">Cross-paper link synthesis</div>
</div>
</div>
</div>
</section>

<section class="rp-lp-cap-wrap" aria-label="Core capabilities">
<div class="rp-lp-container">
<div class="rp-lp-cap-grid">
{cap_html}
</div>
</div>
</section>

<section class="rp-lp-section" id="features">
<div class="rp-lp-container">
<div class="rp-lp-sec-head">
<div class="rp-lp-sec-kicker">Platform Capabilities</div>
<h2 class="rp-lp-sec-title">Everything you need for deeper research</h2>
<p class="rp-lp-sec-sub">
From global literature discovery to structured comparisons and interactive knowledge graphs — unified in one calm, intelligent workspace.
</p>
</div>
<div class="rp-lp-feat-grid">
{feature_cards_html}
</div>
</div>
</section>

<section class="rp-lp-section" id="about">
<div class="rp-lp-container">
<div class="rp-lp-sec-head">
<div class="rp-lp-sec-kicker">How It Works</div>
<h2 class="rp-lp-sec-title">From scattered PDFs to connected knowledge</h2>
<p class="rp-lp-sec-sub">
A streamlined research workflow engineered for accuracy, clarity, and evidence-backed academic synthesis.
</p>
</div>
<div class="rp-lp-timeline">
{steps_html}
</div>

<div class="rp-lp-about-box">
<div>
<div class="rp-lp-sec-kicker" style="margin-bottom:8px;">About ResearchPilot</div>
<h3 class="rp-lp-about-title">Built for rigorous, transparent academic inquiry.</h3>
<p class="rp-lp-about-text">
ResearchPilot brings together official scholarly APIs, hybrid semantic retrieval, structured NLP extraction, multi-provider AI orchestration, and interactive graph visualization. Every summary, comparison, and generated review stays anchored to your real source papers — never invented references.
</p>
</div>
<div class="rp-lp-about-pills">
<div class="rp-lp-about-pill">
<div class="rp-lp-about-pill-t">Multi-Source APIs</div>
<div class="rp-lp-about-pill-d">OpenAlex, Crossref, arXiv, Semantic Scholar &amp; PubMed.</div>
</div>
<div class="rp-lp-about-pill">
<div class="rp-lp-about-pill-t">Hybrid Retrieval</div>
<div class="rp-lp-about-pill-d">BM25, ChromaDB vectors &amp; cross-encoder reranking.</div>
</div>
<div class="rp-lp-about-pill">
<div class="rp-lp-about-pill-t">Resilient AI Router</div>
<div class="rp-lp-about-pill-d">Configurable Gemini &amp; Groq with automatic failover.</div>
</div>
<div class="rp-lp-about-pill">
<div class="rp-lp-about-pill-t">Grounded Citations</div>
<div class="rp-lp-about-pill-d">Page-level source links with APA, IEEE &amp; BibTeX export.</div>
</div>
</div>
</div>
</div>
</section>

<section class="rp-lp-container">
<div class="rp-lp-cta-box">
<h2 class="rp-lp-cta-h">Your next research discovery starts here.</h2>
<p class="rp-lp-cta-sub">
Bring your research together and turn information into meaningful knowledge.
</p>
<a href="?view=register" target="_self" class="rp-lp-btn rp-lp-btn-primary rp-lp-btn-lg">Get Started &rarr;</a>
</div>
</section>

<footer class="rp-lp-footer">
<div class="rp-lp-footer-inner">
<div>
<a href="#top" class="rp-lp-brand">
<div class="rp-lp-logo">{logo_svg}</div>
<span class="rp-lp-brand-name">ResearchPilot</span>
</a>
<p class="rp-lp-footer-desc">
An AI-Powered Research Paper Analysis, Comparison and Knowledge Discovery Platform built for modern academic workflows.
</p>
</div>
<div class="rp-lp-footer-links">
<a href="#top" class="rp-lp-link">Home</a>
<a href="#features" class="rp-lp-link">Features</a>
<a href="#about" class="rp-lp-link">About</a>
<a href="?view=login" target="_self" class="rp-lp-link">Sign In</a>
<a href="?view=register" target="_self" class="rp-lp-btn rp-lp-btn-secondary">Get Started</a>
</div>
</div>
<div class="rp-lp-footer-bottom">
<span>&copy; 2026 ResearchPilot. All rights reserved.</span>
<span>AI-Powered Academic Research Intelligence Platform</span>
</div>
</footer>
</div>
"""
    return "\n".join(line.lstrip() for line in textwrap.dedent(raw_html).splitlines())


def render_landing_page() -> None:
    """Render the standalone full-bleed ResearchPilot introduction landing page."""
    st.html(LANDING_CSS)
    st.markdown(_build_landing_html(), unsafe_allow_html=True)
