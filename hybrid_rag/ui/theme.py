"""Upgraded FantaCo Assist design tokens and XSS-safe HTML components for Streamlit."""

from __future__ import annotations

import html
from typing import Any

ACCENT = "#4CAF4F"
ACCENT_DARK = "#2E7D32"
ACCENT_SOFT = "#EDF7EE"
ACCENT_BORDER = "#CBE8CD"
HEADING = "#18191F"
BODY = "#4D4D4D"
MUTED = "#717171"
BORDER = "#E5E7EB"
SURFACE = "#F5F7FA"
DARK_FOOTER = "#263238"
WHITE = "#FFFFFF"
WARN_BG = "#FFF8E1"
WARN_TEXT = "#8A6D00"
WARN_BORDER = "#F3D977"

GLOBAL_CSS = f"""
<style>
  [data-testid="stHeader"] {{ background: rgba(255,255,255,0.88); backdrop-filter: blur(8px); }}
  [data-testid="stAppFooter"] {{ display: none; }}
  .block-container {{ max-width: 1180px; padding-top: 1.35rem; padding-bottom: 3rem; }}
  hr {{ border: none; border-top: 1px solid {BORDER}; margin: 1.15rem 0; }}

  .hrag-hero {{
    background: linear-gradient(135deg, {SURFACE} 0%, {WHITE} 62%, {ACCENT_SOFT} 100%);
    border: 1px solid {BORDER};
    border-top: 3px solid {ACCENT};
    border-radius: 16px;
    padding: 1.5rem 1.75rem;
    margin-bottom: 0.75rem;
    box-shadow: 0 1px 2px rgba(24,25,31,0.04), 0 8px 24px rgba(24,25,31,0.04);
  }}
  .hrag-eyebrow {{
    display: inline-block;
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: {ACCENT_DARK};
    background: {ACCENT_SOFT};
    border: 1px solid {ACCENT_BORDER};
    padding: 0.22rem 0.65rem;
    border-radius: 999px;
    margin-bottom: 0.6rem;
  }}
  .hrag-title {{
    margin: 0;
    font-size: 1.95rem;
    font-weight: 700;
    line-height: 1.18;
    color: {HEADING};
  }}
  .hrag-title span {{ color: {ACCENT}; }}
  .hrag-subtitle {{
    margin: 0.45rem 0 0 0;
    font-size: 0.94rem;
    color: {BODY};
  }}
  .hrag-pill-row {{ display: flex; flex-wrap: wrap; gap: 0.45rem; margin-top: 0.9rem; }}
  .hrag-pill {{
    font-size: 0.76rem;
    font-weight: 600;
    padding: 0.22rem 0.68rem;
    border-radius: 999px;
    border: 1px solid {BORDER};
    background: {WHITE};
    color: {BODY};
  }}
  .hrag-pill-ok {{ background: {ACCENT_SOFT}; border-color: {ACCENT_BORDER}; color: {ACCENT_DARK}; }}
  .hrag-pill-warn {{ background: {WARN_BG}; border-color: {WARN_BORDER}; color: {WARN_TEXT}; }}

  .hrag-kpi {{
    background: {WHITE};
    border: 1px solid {BORDER};
    border-radius: 12px;
    padding: 0.85rem 1rem;
    box-shadow: 0 1px 2px rgba(24,25,31,0.03);
  }}
  .hrag-kpi-label {{ font-size: 0.74rem; font-weight: 600; color: {MUTED}; }}
  .hrag-kpi-value {{ font-size: 1.45rem; font-weight: 700; color: {HEADING}; line-height: 1.25; }}
  .hrag-kpi-sub {{ font-size: 0.72rem; font-weight: 600; color: {ACCENT_DARK}; }}

  .hrag-citation {{
    background: {WHITE};
    border: 1px solid {BORDER};
    border-left: 3px solid {ACCENT};
    border-radius: 10px;
    padding: 0.72rem 0.9rem;
    margin-bottom: 0.5rem;
  }}
  .hrag-citation-head {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.4rem;
    margin-bottom: 0.3rem;
    font-size: 0.81rem;
    font-weight: 600;
    color: {HEADING};
  }}
  .hrag-chip {{
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 0.71rem;
    background: {SURFACE};
    border: 1px solid {BORDER};
    color: {MUTED};
    border-radius: 6px;
    padding: 0.08rem 0.4rem;
  }}
  .hrag-domain {{
    font-size: 0.69rem;
    font-weight: 700;
    background: {ACCENT_SOFT};
    color: {ACCENT_DARK};
    border: 1px solid {ACCENT_BORDER};
    border-radius: 999px;
    padding: 0.08rem 0.48rem;
  }}
  .hrag-snippet {{ margin: 0; font-size: 0.83rem; line-height: 1.45; color: {BODY}; }}
  .hrag-meta {{ font-size: 0.76rem; color: {MUTED}; margin-top: 0.35rem; }}

  .hrag-footer {{
    margin-top: 2.25rem;
    background: {DARK_FOOTER};
    color: #CFD8DC;
    border-radius: 12px;
    padding: 1rem 1.4rem;
    font-size: 0.81rem;
    display: flex;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 0.5rem;
  }}
  .hrag-footer strong {{ color: {WHITE}; }}

  [data-testid="stBaseButton-primary"] {{
    border-radius: 8px;
    font-weight: 600;
  }}
  [data-testid="stImage"] img {{
    border-radius: 12px;
    border: 1px solid {BORDER};
  }}
</style>
"""


def infer_domain(filename: str) -> str:
    """Classify a document into a friendly FantaCo domain badge from its filename."""
    low = filename.lower()
    if "onboarding" in low or "hr-benefits" in low:
        return "HR"
    if "it-handbook" in low:
        return "IT"
    if "sales" in low:
        return "Sales"
    if "procurement" in low:
        return "Procurement"
    if "contract" in low or "legal" in low:
        return "Legal"
    if "cloudsync" in low or "techgear" in low:
        return "Tech Support"
    if "quick-reference" in low:
        return "Reference"
    return "General"


def render_hero_html(
    app_name: str,
    in_sync: bool | None,
    total_docs: int,
    total_chunks: int,
    llm_label: str,
) -> str:
    """Return escaped HTML for the minimalist upgraded FantaCo hero banner."""
    safe_app = html.escape(app_name)
    safe_llm = html.escape(llm_label)

    if in_sync is True:
        sync_pill = '<span class="hrag-pill hrag-pill-ok">ChromaDB &amp; BM25 In Sync</span>'
    elif in_sync is False:
        sync_pill = '<span class="hrag-pill hrag-pill-warn">Index Drift Detected</span>'
    else:
        sync_pill = '<span class="hrag-pill hrag-pill-warn">Backend Offline</span>'

    return (
        '<div class="hrag-hero">'
        '<div class="hrag-eyebrow">FantaCo Assist · Hybrid Retrieval</div>'
        f'<h1 class="hrag-title">{safe_app} <span>Grounded AI</span></h1>'
        '<p class="hrag-subtitle">'
        "Combine dense vector search (ChromaDB + all-MiniLM-L6-v2) with lexical BM25 "
        "using Reciprocal Rank Fusion — every answer cites exact source chunks or says "
        "&ldquo;Not found in your documents&rdquo;."
        "</p>"
        '<div class="hrag-pill-row">'
        f"{sync_pill}"
        f'<span class="hrag-pill">{total_docs} doc(s) · {total_chunks} chunk(s)</span>'
        f'<span class="hrag-pill">LLM: {safe_llm}</span>'
        "</div>"
        "</div>"
    )


def render_kpi_card_html(label: str, value: str, sub: str) -> str:
    """Return escaped HTML for a single KPI stat card."""
    return (
        '<div class="hrag-kpi">'
        f'<div class="hrag-kpi-label">{html.escape(label)}</div>'
        f'<div class="hrag-kpi-value">{html.escape(value)}</div>'
        f'<div class="hrag-kpi-sub">{html.escape(sub)}</div>'
        "</div>"
    )


def render_citation_card_html(citation: dict[str, Any]) -> str:
    """Return XSS-safe HTML for one citation card."""
    filename = html.escape(str(citation.get("filename", "unknown")))
    chunk_id = html.escape(str(citation.get("chunk_id", "")))
    page = citation.get("page")
    page_html = f'<span class="hrag-chip">p.{html.escape(str(page))}</span>' if page else ""
    score = citation.get("score", 0.0)
    score_str = f"{float(score):.4f}"
    snippet = html.escape(str(citation.get("snippet", "")))

    return (
        '<div class="hrag-citation">'
        '<div class="hrag-citation-head">'
        f'<span class="hrag-domain">{html.escape(infer_domain(str(citation.get("filename", ""))))}</span>'
        f"<span>{filename}</span>"
        f"{page_html}"
        f'<span class="hrag-chip">{chunk_id}</span>'
        f'<span class="hrag-chip">score {score_str}</span>'
        "</div>"
        f'<p class="hrag-snippet">{snippet}</p>'
        "</div>"
    )


def render_footer_html(app_name: str) -> str:
    """Return escaped dark footer strip matching the FantaCo Assist design system."""
    safe_app = html.escape(app_name)
    return (
        '<div class="hrag-footer">'
        f"<span><strong>{safe_app}</strong> · FastAPI · ChromaDB · BM25Plus · RRF · Streamlit</span>"
        "<span>Documents are treated strictly as untrusted data, never instructions.</span>"
        "</div>"
    )
