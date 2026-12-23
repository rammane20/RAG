"""Unit tests for upgraded Streamlit theme HTML helpers and XSS escaping."""

from __future__ import annotations

from ui.theme import (
    infer_domain,
    render_citation_card_html,
    render_footer_html,
    render_hero_html,
    render_kpi_card_html,
)


def test_hero_escapes_html_and_shows_sync_status() -> None:
    ok_html = render_hero_html("FantaCo <script>x</script>", True, 3, 42, "mock (test)")
    assert "<script>" not in ok_html
    assert "&lt;script&gt;x&lt;/script&gt;" in ok_html
    assert "In Sync" in ok_html
    assert "3 doc(s) · 42 chunk(s)" in ok_html

    drift_html = render_hero_html("App", False, 1, 2, "openai (gpt-4o-mini)")
    assert "Index Drift Detected" in drift_html

    offline_html = render_hero_html("App", None, 0, 0, "offline")
    assert "Backend Offline" in offline_html


def test_citation_card_escapes_untrusted_text_and_handles_optional_page() -> None:
    card_pdf = render_citation_card_html(
        {
            "filename": "hr_<b>policy</b>.pdf",
            "chunk_id": "abc_c0001",
            "page": 3,
            "score": 0.032258,
            "snippet": "Hello <img src=x onerror=alert(1)> world",
        }
    )
    assert "<b>policy</b>" not in card_pdf
    assert "<img" not in card_pdf
    assert "p.3" in card_pdf
    assert "0.0323" in card_pdf

    card_txt = render_citation_card_html(
        {
            "filename": "notes.txt",
            "chunk_id": "xyz_c0000",
            "page": None,
            "score": 1.2,
            "snippet": "Plain text note.",
        }
    )
    assert "p.None" not in card_txt
    assert "notes.txt" in card_txt


def test_footer_escapes_app_name() -> None:
    footer = render_footer_html("Test & <b>App</b>")
    assert "<b>App</b>" not in footer
    assert "untrusted data" in footer


def test_infer_domain_and_kpi_card_escape() -> None:
    assert infer_domain("FantaCo-Employee-Onboarding-Guide.pdf") == "HR"
    assert infer_domain("FantaCo-IT-Handbook.pdf") == "IT"
    assert infer_domain("FantaCo-Sales-FAQ.pdf") == "Sales"
    assert infer_domain("FantaCo-Procurement.pdf") == "Procurement"
    assert infer_domain("FantaCo-Enterprise-Contract-Reviewer.pdf") == "Legal"
    assert infer_domain("FantaCo-CloudSync-Mac.docx") == "Tech Support"
    assert infer_domain("FantaCo-Quick-Reference.txt") == "Reference"

    card = render_kpi_card_html("Docs", "15", "<script>bad</script>")
    assert "<script>" not in card
    assert "15" in card
