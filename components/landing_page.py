"""Premium SaaS introduction landing page for ResearchPilot."""

from __future__ import annotations

import textwrap

import streamlit as st

# Flush-left CSS scoped specifically for the full-bleed landing page view
LANDING_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Manrope:wght@600;700;800&display=swap');

html {
    scroll-behavior: smooth !important;
}

/* Hide sidebar and default Streamlit chrome ONLY on the landing page */
section[data-testid="stSidebar"],
[data-testid="stSidebarCollapsedControl"],
header[data-testid="stHeader"],
#MainMenu,
footer {
    display: none !important;
    visibility: hidden !important;
}

.stApp {
    background:
        radial-gradient(ellipse 60% 42% at 82% 8%, rgba(99, 85, 216, 0.10), transparent 65%),
        radial-gradient(ellipse 52% 38% at 14% 14%, rgba(46, 82, 168, 0.08), transparent 62%),
        radial-gradient(ellipse 46% 36% at 50% 94%, rgba(14, 157, 179, 0.07), transparent 60%),
        linear-gradient(180deg, #FFFFFF 0%, #FAF9F6 46%, #F6F8FC 100%) !important;
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
    color: #132038 !important;
}

.main .block-container {
    padding: 0 !important;
    max-width: 100% !important;
}

[data-testid="stMarkdownContainer"] {
    width: 100% !important;
}

/* Subtle keyframes (tasteful, restrained SaaS motion) */
@keyframes rpFadeUp {
    from { opacity: 0; transform: translateY(16px); }
    to { opacity: 1; transform: translateY(0); }
}

@keyframes rpFloatSlow {
    0%, 100% { transform: translateY(0px); }
    50% { transform: translateY(-7px); }
}

@keyframes rpFloatAlt {
    0%, 100% { transform: translateY(0px); }
    50% { transform: translateY(6px); }
}

@keyframes rpPulse {
    0%, 100% { opacity: 0.72; }
    50% { opacity: 1; }
}

.rp-lp-root {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    color: #132038;
    width: 100%;
    overflow-x: hidden;
}

.rp-lp-container {
    max-width: 1220px;
    margin: 0 auto;
    padding: 0 32px;
}

/* 1. FLOATING FIXED GLASSMORPHIC NAVBAR (88% white, subtle blur) */
.rp-lp-nav-wrap {
    position: fixed !important;
    top: 20px !important;
    left: 50% !important;
    transform: translateX(-50%) !important;
    width: min(1220px, calc(100% - 40px)) !important;
    z-index: 120 !important;
    background: rgba(255, 255, 255, 0.88) !important;
    backdrop-filter: blur(14px) !important;
    -webkit-backdrop-filter: blur(14px) !important;
    border: 1px solid rgba(255, 255, 255, 0.72) !important;
    border-radius: 16px !important;
    box-shadow: 0 10px 32px rgba(70, 90, 160, 0.08), 0 1px 4px rgba(19, 32, 56, 0.04) !important;
}

.rp-lp-nav {
    width: 100%;
    padding: 12px 24px;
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
    gap: 11px;
    text-decoration: none !important;
    color: #132038 !important;
}

.rp-lp-logo {
    width: 38px;
    height: 38px;
    border-radius: 11px;
    background: linear-gradient(135deg, #2E52A8 0%, #6355D8 62%, #0E9DB3 100%);
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 6px 16px rgba(46, 82, 168, 0.25);
    flex-shrink: 0;
}

.rp-lp-brand-name {
    font-family: 'Manrope', 'Inter', sans-serif;
    font-size: 20px;
    font-weight: 800;
    letter-spacing: -0.028em;
    color: #132038;
}

.rp-lp-links {
    display: flex;
    align-items: center;
    gap: 30px;
}

.rp-lp-link {
    text-decoration: none !important;
    color: #465772 !important;
    font-size: 15px;
    font-weight: 600;
    transition: color 0.16s ease;
}

.rp-lp-link:hover {
    color: #2E52A8 !important;
}

.rp-lp-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
    text-decoration: none !important;
    border-radius: 11px;
    font-size: 15px;
    font-weight: 600;
    padding: 11px 22px;
    transition: all 0.2s ease;
    cursor: pointer;
    white-space: nowrap;
}

.rp-lp-btn-primary {
    background: linear-gradient(135deg, #2E52A8 0%, #5856D6 100%);
    color: #FFFFFF !important;
    border: 1px solid rgba(46, 82, 168, 0.2);
    box-shadow: 0 8px 22px rgba(46, 82, 168, 0.25);
}

.rp-lp-btn-primary:hover {
    transform: translateY(-2px);
    box-shadow: 0 12px 28px rgba(46, 82, 168, 0.34);
    color: #FFFFFF !important;
}

.rp-lp-btn-secondary {
    background: #FFFFFF;
    color: #1E3153 !important;
    border: 1px solid #D3DCEF;
    box-shadow: 0 2px 8px rgba(19, 32, 56, 0.04);
}

.rp-lp-btn-secondary:hover {
    border-color: #9EB2DF;
    color: #2E52A8 !important;
    background: #F7F9FE;
    transform: translateY(-2px);
}

.rp-lp-btn-lg {
    font-size: 16px;
    padding: 14px 28px;
    border-radius: 13px;
}

/* 2. HERO SECTION */
.rp-lp-hero {
    padding: 122px 0 64px 0;
    display: grid;
    grid-template-columns: minmax(0, 1.08fr) minmax(0, 1fr);
    gap: 48px;
    align-items: center;
    animation: rpFadeUp 0.65s ease-out both;
}

.rp-lp-eyebrow {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-size: 12.5px;
    font-weight: 700;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: #2E52A8;
    background: linear-gradient(90deg, rgba(46, 82, 168, 0.08), rgba(99, 85, 216, 0.09));
    border: 1px solid rgba(99, 85, 216, 0.16);
    border-radius: 999px;
    padding: 7px 14px;
    margin-bottom: 22px;
}

.rp-lp-eyebrow-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: linear-gradient(135deg, #2E52A8, #0E9DB3);
    animation: rpPulse 2.4s ease-in-out infinite;
}

.rp-lp-h1 {
    font-family: 'Manrope', 'Inter', sans-serif !important;
    font-size: 56px !important;
    font-weight: 800 !important;
    letter-spacing: -0.036em !important;
    line-height: 1.09 !important;
    color: #0F1D36 !important;
    margin: 0 0 20px 0 !important;
}

.rp-lp-grad-text {
    background: linear-gradient(110deg, #2E52A8 0%, #6355D8 52%, #0E9DB3 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
}

.rp-lp-hero-sub {
    font-size: 19px;
    line-height: 1.62;
    color: #4D5E78;
    max-width: 560px;
    margin: 0 0 32px 0;
}

.rp-lp-cta-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 14px;
}

/* Hero Illustration Stage */
.rp-lp-visual-stage {
    position: relative;
    width: 100%;
    aspect-ratio: 1.06 / 1;
    border-radius: 26px;
    background: linear-gradient(145deg, rgba(255,255,255,0.92) 0%, rgba(241,244,254,0.88) 55%, rgba(232,246,250,0.84) 100%);
    border: 1px solid rgba(212, 222, 242, 0.85);
    box-shadow: 0 24px 60px rgba(46, 82, 168, 0.12), inset 0 1px 0 rgba(255,255,255,0.9);
    overflow: hidden;
}

.rp-lp-float-card {
    position: absolute;
    background: rgba(255, 255, 255, 0.92);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    border: 1px solid rgba(214, 224, 244, 0.95);
    border-radius: 14px;
    padding: 12px 15px;
    box-shadow: 0 14px 32px rgba(19, 32, 56, 0.09);
    max-width: 215px;
}

.rp-lp-fc-1 { top: 9%; left: 6%; animation: rpFloatSlow 6s ease-in-out infinite; }
.rp-lp-fc-2 { top: 38%; right: 5%; animation: rpFloatAlt 7s ease-in-out infinite; }
.rp-lp-fc-3 { bottom: 9%; left: 14%; animation: rpFloatSlow 6.8s ease-in-out infinite; }

.rp-lp-fc-tag {
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.07em;
    text-transform: uppercase;
    padding: 2px 8px;
    border-radius: 999px;
    display: inline-block;
    margin-bottom: 6px;
}

.rp-lp-fc-title {
    font-family: 'Manrope', 'Inter', sans-serif;
    font-size: 13px;
    font-weight: 700;
    color: #132038;
    line-height: 1.3;
    margin-bottom: 4px;
}

.rp-lp-fc-meta {
    font-size: 11px;
    color: #63738D;
    line-height: 1.35;
}

/* 3. TRUST / CAPABILITY STRIP — Translucent Glass */
.rp-lp-cap-wrap {
    border-top: 1px solid rgba(255, 255, 255, 0.7);
    border-bottom: 1px solid rgba(218, 228, 246, 0.75);
    background: rgba(255, 255, 255, 0.76);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    padding: 26px 0;
}

.rp-lp-cap-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 20px;
    align-items: center;
}

.rp-lp-cap-item {
    display: flex;
    align-items: center;
    gap: 12px;
    justify-content: center;
}

.rp-lp-cap-icon {
    width: 36px;
    height: 36px;
    border-radius: 10px;
    background: linear-gradient(135deg, #EEF2FD, #F1EFFE);
    color: #2E52A8;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
}

.rp-lp-cap-text {
    font-size: 14.5px;
    font-weight: 600;
    color: #253651;
}

/* SECTION SHELL */
.rp-lp-section {
    padding: 82px 0 40px 0;
}

.rp-lp-sec-head {
    text-align: center;
    max-width: 700px;
    margin: 0 auto 48px auto;
}

.rp-lp-sec-kicker {
    font-size: 12.5px;
    font-weight: 700;
    letter-spacing: 0.09em;
    text-transform: uppercase;
    color: #6355D8;
    margin-bottom: 10px;
}

.rp-lp-sec-title {
    font-family: 'Manrope', 'Inter', sans-serif !important;
    font-size: 38px !important;
    font-weight: 800 !important;
    letter-spacing: -0.028em !important;
    color: #132038 !important;
    line-height: 1.18 !important;
    margin: 0 0 12px 0 !important;
}

.rp-lp-sec-sub {
    font-size: 17.5px;
    line-height: 1.58;
    color: #556680;
    margin: 0;
}

/* 4. FEATURES GRID (8 cards) */
.rp-lp-feat-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 20px;
}

.rp-lp-feat-card {
    background: rgba(255, 255, 255, 0.80);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    border: 1px solid rgba(255, 255, 255, 0.68);
    border-radius: 18px;
    padding: 26px 24px;
    box-shadow: 0 10px 30px rgba(70, 90, 160, 0.07);
    transition: transform 0.22s ease, background 0.22s ease, box-shadow 0.22s ease, border-color 0.22s ease;
    position: relative;
    overflow: hidden;
}

.rp-lp-feat-card:hover {
    transform: translateY(-5px);
    background: rgba(255, 255, 255, 0.93);
    border-color: rgba(185, 200, 238, 0.92);
    box-shadow: 0 18px 40px rgba(49, 91, 219, 0.13);
}

.rp-lp-feat-icon {
    width: 46px;
    height: 46px;
    border-radius: 13px;
    display: flex;
    align-items: center;
    justify-content: center;
    margin-bottom: 18px;
}

.rp-lp-feat-title {
    font-family: 'Manrope', 'Inter', sans-serif;
    font-size: 18.5px;
    font-weight: 700;
    color: #132038;
    margin: 0 0 8px 0;
    line-height: 1.3;
}

.rp-lp-feat-desc {
    font-size: 14.5px;
    line-height: 1.6;
    color: #556680;
    margin: 0;
}

/* 5. HOW IT WORKS TIMELINE */
.rp-lp-timeline {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 16px;
    position: relative;
    margin-top: 24px;
}

.rp-lp-timeline::before {
    content: "";
    position: absolute;
    top: 26px;
    left: 10%;
    right: 10%;
    height: 2px;
    background: linear-gradient(90deg, #2E52A8 0%, #6355D8 50%, #0E9DB3 100%);
    opacity: 0.28;
    z-index: 0;
}

.rp-lp-step {
    position: relative;
    z-index: 1;
    text-align: center;
    padding: 0 8px;
}

.rp-lp-step-num {
    width: 52px;
    height: 52px;
    border-radius: 50%;
    margin: 0 auto 16px auto;
    background: #FFFFFF;
    border: 2px solid #D1DCF5;
    box-shadow: 0 8px 20px rgba(46, 82, 168, 0.12);
    display: flex;
    align-items: center;
    justify-content: center;
    font-family: 'Manrope', 'Inter', sans-serif;
    font-size: 17px;
    font-weight: 800;
    color: #2E52A8;
}

.rp-lp-step-title {
    font-family: 'Manrope', 'Inter', sans-serif;
    font-size: 16.5px;
    font-weight: 700;
    color: #132038;
    margin-bottom: 6px;
}

.rp-lp-step-desc {
    font-size: 14px;
    line-height: 1.5;
    color: #5F6F87;
}

/* ABOUT BAND — Translucent Glass */
.rp-lp-about-box {
    margin-top: 56px;
    background: rgba(255, 255, 255, 0.80);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    border: 1px solid rgba(255, 255, 255, 0.68);
    border-radius: 22px;
    padding: 38px 42px;
    box-shadow: 0 12px 36px rgba(70, 90, 160, 0.07);
    display: grid;
    grid-template-columns: 1.2fr 1fr;
    gap: 36px;
    align-items: center;
}

.rp-lp-about-title {
    font-family: 'Manrope', 'Inter', sans-serif;
    font-size: 26px;
    font-weight: 800;
    color: #132038;
    margin: 0 0 12px 0;
    letter-spacing: -0.02em;
}

.rp-lp-about-text {
    font-size: 16px;
    line-height: 1.66;
    color: #4A5B75;
    margin: 0;
}

.rp-lp-about-pills {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
}

.rp-lp-about-pill {
    background: #F7F9FE;
    border: 1px solid #E4EBF7;
    border-radius: 13px;
    padding: 14px 16px;
}

.rp-lp-about-pill-t {
    font-size: 14.5px;
    font-weight: 700;
    color: #132038;
    margin-bottom: 2px;
}

.rp-lp-about-pill-d {
    font-size: 13px;
    color: #5F6F87;
    line-height: 1.4;
}

/* 6. FINAL CTA — Translucent Glass */
.rp-lp-cta-box {
    margin: 72px 0 64px 0;
    border-radius: 28px;
    padding: 64px 40px;
    text-align: center;
    background:
        radial-gradient(circle at 20% 20%, rgba(130, 112, 232, 0.14), transparent 46%),
        radial-gradient(circle at 82% 78%, rgba(85, 198, 232, 0.14), transparent 46%),
        rgba(255, 255, 255, 0.78);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    border: 1px solid rgba(255, 255, 255, 0.70);
    box-shadow: 0 18px 48px rgba(70, 90, 160, 0.09);
}

.rp-lp-cta-h {
    font-family: 'Manrope', 'Inter', sans-serif !important;
    font-size: 40px !important;
    font-weight: 800 !important;
    letter-spacing: -0.03em !important;
    color: #132038 !important;
    margin: 0 0 14px 0 !important;
    line-height: 1.16 !important;
}

.rp-lp-cta-sub {
    font-size: 18.5px;
    color: #4D5E78;
    max-width: 580px;
    margin: 0 auto 30px auto;
    line-height: 1.58;
}

/* 7. FOOTER — Frosted Glass */
.rp-lp-footer {
    border-top: 1px solid rgba(220, 228, 245, 0.85);
    background: rgba(255, 255, 255, 0.86);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    padding: 44px 0 36px 0;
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
    color: #5F6F87;
    max-width: 400px;
    line-height: 1.58;
    margin: 12px 0 0 0;
}

.rp-lp-footer-links {
    display: flex;
    flex-wrap: wrap;
    gap: 26px;
    align-items: center;
    padding-top: 6px;
}

.rp-lp-footer-bottom {
    max-width: 1220px;
    margin: 28px auto 0 auto;
    padding: 20px 32px 0 32px;
    border-top: 1px solid #EEF2F7;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 12px;
    font-size: 13.5px;
    color: #6B7B93;
}

/* RESPONSIVE */
@media (max-width: 1080px) {
    .rp-lp-hero { grid-template-columns: 1fr; padding: 48px 0 40px 0; gap: 36px; }
    .rp-lp-h1 { font-size: 44px !important; }
    .rp-lp-feat-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .rp-lp-timeline { grid-template-columns: repeat(3, minmax(0, 1fr)); row-gap: 28px; }
    .rp-lp-timeline::before { display: none; }
    .rp-lp-about-box { grid-template-columns: 1fr; }
    .rp-lp-cap-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}

@media (max-width: 680px) {
    .rp-lp-nav { padding: 14px 18px; }
    .rp-lp-links { display: none; }
    .rp-lp-container { padding: 0 18px; }
    .rp-lp-h1 { font-size: 36px !important; }
    .rp-lp-sec-title { font-size: 30px !important; }
    .rp-lp-cta-h { font-size: 30px !important; }
    .rp-lp-feat-grid { grid-template-columns: 1fr; }
    .rp-lp-timeline { grid-template-columns: 1fr; }
    .rp-lp-cap-grid { grid-template-columns: 1fr; }
    .rp-lp-about-pills { grid-template-columns: 1fr; }
    .rp-lp-float-card { max-width: 155px; padding: 9px 11px; }
}
</style>
"""


def _svg_icon(path_d: str, color: str = "#2E52A8", size: int = 22) -> str:
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">'
        f"{path_d}</svg>"
    )


def _brand_logo_svg() -> str:
    return (
        '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" '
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
            "linear-gradient(135deg,#EEF2FD,#E0E7FF)",
            "#2E52A8",
            '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
        ),
        (
            "Intelligent Paper Analysis",
            "Extract structured objectives, methodologies, algorithms, datasets, metrics, contributions, and limitations.",
            "linear-gradient(135deg,#F2EFFD,#EAE5FF)",
            "#6355D8",
            '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><path d="M9 13h6M9 17h4"/>',
        ),
        (
            "AI Summarization",
            "Generate concise, detailed, technical, methodology, findings, and limitations summaries with DOCX/PDF export.",
            "linear-gradient(135deg,#E7F7FA,#DDF3F8)",
            "#0E9DB3",
            '<path d="M12 3l1.9 4.6L18.5 9.5l-4.6 1.9L12 16l-1.9-4.6L5.5 9.5l4.6-1.9L12 3z"/><path d="M19 15l.8 2 .8.8-2 .8-.8 2-.8-2-2-.8 2-.8.8-2z"/>',
        ),
        (
            "Semantic & Hybrid Search",
            "Combine BM25 keyword precision, ChromaDB vector similarity, rank fusion, and cross-encoder reranking.",
            "linear-gradient(135deg,#EEF2FD,#E6F2FA)",
            "#2E52A8",
            '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3"/><path d="M8 11h6M11 8v6"/>',
        ),
        (
            "Research Assistant",
            "Ask evidence-based questions across notebooks or selected papers with inline citations and page numbers.",
            "linear-gradient(135deg,#F2EFFD,#E7F1FE)",
            "#6355D8",
            '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/><path d="M8 9h8M8 13h5"/>',
        ),
        (
            "Paper Comparison",
            "Compare multiple studies side-by-side across methods, datasets, evaluation metrics, and trade-offs.",
            "linear-gradient(135deg,#ECFDF5,#E0F5EE)",
            "#047857",
            '<path d="M3 6h18M7 6v14M17 6v14M3 12h4M17 12h4M10 16h4"/>',
        ),
        (
            "Literature Review Generation",
            "Synthesize structured academic reviews grounded strictly in your selected papers with verified references.",
            "linear-gradient(135deg,#FFF7ED,#FEF0DC)",
            "#B45309",
            '<path d="M2 6a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2v14a2 2 0 0 0-2-2H4a2 2 0 0 1-2-2V6z"/><path d="M22 6a2 2 0 0 0-2-2h-6a2 2 0 0 0-2 2v14a2 2 0 0 1 2-2h6a2 2 0 0 0 2-2V6z"/>',
        ),
        (
            "Interactive Knowledge Graphs",
            "Visualize connections linking papers, authors, algorithms, datasets, methodologies, and research domains.",
            "linear-gradient(135deg,#E7F7FA,#EFEAFE)",
            "#0E9DB3",
            '<circle cx="12" cy="5" r="2.5"/><circle cx="5" cy="18" r="2.5"/><circle cx="19" cy="18" r="2.5"/><path d="M10.7 7.1 6.3 15.8M13.3 7.1l4.4 8.7M7.5 18h9"/>',
        ),
    ]

    feature_cards_html = "\n".join(
        f'<div class="rp-lp-feat-card">'
        f'<div class="rp-lp-feat-icon" style="background:{bg};">{_svg_icon(svg_d, col, 22)}</div>'
        f'<h3 class="rp-lp-feat-title">{title}</h3>'
        f'<p class="rp-lp-feat-desc">{desc}</p>'
        f'</div>'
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
        f'<div class="rp-lp-cap-icon">{_svg_icon(svg_d, "#2E52A8", 18)}</div>'
        f'<span class="rp-lp-cap-text">{label}</span>'
        f'</div>'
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
        f'</div>'
        for num, title, desc in steps
    )

    # Flush-left HTML so Markdown never treats indented blocks as <pre><code>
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
<stop offset="0%" stop-color="#2E52A8" stop-opacity="0.45"/>
<stop offset="100%" stop-color="#6355D8" stop-opacity="0.45"/>
</linearGradient>
<linearGradient id="rpEdgeB" x1="0%" y1="100%" x2="100%" y2="0%">
<stop offset="0%" stop-color="#6355D8" stop-opacity="0.42"/>
<stop offset="100%" stop-color="#0E9DB3" stop-opacity="0.5"/>
</linearGradient>
<radialGradient id="rpHalo" cx="50%" cy="50%" r="50%">
<stop offset="0%" stop-color="#6355D8" stop-opacity="0.22"/>
<stop offset="55%" stop-color="#2E52A8" stop-opacity="0.09"/>
<stop offset="100%" stop-color="#2E52A8" stop-opacity="0"/>
</radialGradient>
</defs>
<circle cx="280" cy="260" r="210" fill="url(#rpHalo)"/>
<circle cx="280" cy="260" r="145" fill="none" stroke="#CBD6EE" stroke-width="1" stroke-dasharray="4 6"/>
<circle cx="280" cy="260" r="215" fill="none" stroke="#DCE4F4" stroke-width="1"/>
<path d="M125 125 Q 210 175 280 250" stroke="url(#rpEdgeA)" stroke-width="2.2" fill="none"/>
<path d="M430 235 Q 355 245 280 250" stroke="url(#rpEdgeB)" stroke-width="2.2" fill="none"/>
<path d="M185 405 Q 235 335 280 250" stroke="url(#rpEdgeA)" stroke-width="2.2" fill="none"/>
<path d="M125 125 Q 290 85 400 120" stroke="#9FB2DF" stroke-width="1.4" stroke-dasharray="5 5" fill="none"/>
<path d="M400 120 Q 430 180 430 235" stroke="#8BD2DE" stroke-width="1.6" fill="none"/>
<path d="M430 235 Q 410 355 375 395" stroke="#B6AEEB" stroke-width="1.6" fill="none"/>
<path d="M185 405 Q 280 440 375 395" stroke="#9FB2DF" stroke-width="1.4" stroke-dasharray="5 5" fill="none"/>
<path d="M98 280 Q 190 270 280 250" stroke="#A6B7DF" stroke-width="1.5" fill="none"/>
<circle cx="280" cy="250" r="34" fill="#FFFFFF" stroke="#2E52A8" stroke-width="2.4"/>
<circle cx="280" cy="250" r="24" fill="#EEF2FD"/>
<circle cx="280" cy="250" r="8" fill="#2E52A8"/>
<circle cx="400" cy="120" r="11" fill="#6355D8" fill-opacity="0.9"/>
<circle cx="400" cy="120" r="18" fill="#6355D8" fill-opacity="0.14"/>
<circle cx="98" cy="280" r="10" fill="#0E9DB3" fill-opacity="0.9"/>
<circle cx="98" cy="280" r="17" fill="#0E9DB3" fill-opacity="0.14"/>
<circle cx="375" cy="395" r="11" fill="#2E52A8" fill-opacity="0.88"/>
<circle cx="375" cy="395" r="18" fill="#2E52A8" fill-opacity="0.14"/>
<circle cx="195" cy="195" r="5" fill="#6355D8"/>
<circle cx="345" cy="310" r="5" fill="#0E9DB3"/>
<circle cx="240" cy="340" r="4.5" fill="#2E52A8"/>
<circle cx="340" cy="175" r="4.5" fill="#6355D8"/>
</svg>

<div class="rp-lp-float-card rp-lp-fc-1">
<span class="rp-lp-fc-tag" style="background:#EEF2FD;color:#2E52A8;">Paper Analysis</span>
<div class="rp-lp-fc-title">Transformer Architectures</div>
<div class="rp-lp-fc-meta">Methodology &bull; Metrics &bull; Gaps</div>
</div>

<div class="rp-lp-float-card rp-lp-fc-2">
<span class="rp-lp-fc-tag" style="background:#F2EFFD;color:#6355D8;">RAG Citation</span>
<div class="rp-lp-fc-title">Source-Grounded Insight</div>
<div class="rp-lp-fc-meta">[Source 1] &bull; Verified excerpt</div>
</div>

<div class="rp-lp-float-card rp-lp-fc-3">
<span class="rp-lp-fc-tag" style="background:#E7F7FA;color:#0E7490;">Knowledge Graph</span>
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
