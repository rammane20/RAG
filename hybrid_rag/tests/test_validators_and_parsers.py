"""Unit tests for file validation and PDF/DOCX/TXT parsing."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from docx import Document as DocxDocument
from pypdf import PdfWriter

from app.ingestion.parsers import parse_document
from app.ingestion.validators import (
    DocumentValidationError,
    compute_content_hash,
    sanitize_filename,
    validate_upload,
)

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
SAMPLE_PDF = REPO_ROOT / "notebooks" / "it" / "FantaCo-IT-Handbook.pdf"
SAMPLE_DOCX = (
    REPO_ROOT
    / "notebooks"
    / "techsupport"
    / "FantaCo-CloudSync-Installation-and-Initial-Setup-Mac.docx"
)


def _make_docx_bytes(paragraphs: list[str], table_rows: list[list[str]] | None = None) -> bytes:
    doc = DocxDocument()
    for text in paragraphs:
        doc.add_paragraph(text)
    if table_rows:
        table = doc.add_table(rows=len(table_rows), cols=len(table_rows[0]))
        for r_idx, row in enumerate(table_rows):
            for c_idx, val in enumerate(row):
                table.rows[r_idx].cells[c_idx].text = val
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _make_blank_pdf_bytes(num_pages: int = 2) -> bytes:
    writer = PdfWriter()
    for _ in range(num_pages):
        writer.add_blank_page(width=612, height=792)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def test_sanitize_filename_removes_traversal() -> None:
    assert sanitize_filename("../../etc/passwd.txt") == "passwd.txt"
    assert sanitize_filename(r"C:\secret\folder\policy@2026.pdf") == "policy_2026.pdf"


def test_compute_content_hash_is_deterministic() -> None:
    data = b"FantaCo HR Policy"
    assert compute_content_hash(data) == compute_content_hash(data)
    assert len(compute_content_hash(data)) == 64


def test_validate_upload_rejects_unsupported_empty_and_oversized() -> None:
    with pytest.raises(DocumentValidationError) as exc:
        validate_upload("malware.exe", b"abc", max_size_bytes=1024)
    assert exc.value.status_code == 415
    assert "Supported formats" in exc.value.message

    with pytest.raises(DocumentValidationError) as exc:
        validate_upload("empty.txt", b"", max_size_bytes=1024)
    assert exc.value.status_code == 400
    assert "empty" in exc.value.message.lower()

    with pytest.raises(DocumentValidationError) as exc:
        validate_upload("big.pdf", b"x" * 2048, max_size_bytes=1024)
    assert exc.value.status_code == 413
    assert "exceeds" in exc.value.message.lower()


def test_parse_txt_valid_and_rejects_empty_or_binary() -> None:
    txt = ("Employees receive 20 paid vacation days per calendar year. " * 2).encode("utf-8-sig")
    pages = parse_document("benefits.txt", txt, "txt")
    assert len(pages) == 1
    assert pages[0].page is None
    assert "20 paid vacation days" in pages[0].text

    with pytest.raises(DocumentValidationError, match="too little readable text"):
        parse_document("blank.txt", b"   \n\t  ", "txt")

    with pytest.raises(DocumentValidationError, match="binary data"):
        parse_document("fake.txt", b"hello\x00world", "txt")


def test_parse_docx_extracts_paragraphs_and_tables() -> None:
    content = _make_docx_bytes(
        paragraphs=["FantaCo Remote Work Policy allows employees to work remotely three days."],
        table_rows=[["Benefit", "Allowance"], ["Home Office Stipend", "$500 per year"]],
    )
    pages = parse_document("remote.docx", content, "docx")
    assert len(pages) == 1
    assert pages[0].page is None
    assert "Remote Work Policy" in pages[0].text
    assert "Home Office Stipend | $500 per year" in pages[0].text


def test_parse_docx_rejects_empty_and_corrupted() -> None:
    with pytest.raises(DocumentValidationError, match="too little readable text"):
        parse_document("empty.docx", _make_docx_bytes([]), "docx")

    with pytest.raises(DocumentValidationError, match="could not be read"):
        parse_document("broken.docx", b"not a zip file", "docx")


def test_parse_pdf_rejects_scanned_blank_and_corrupted() -> None:
    blank_pdf = _make_blank_pdf_bytes(num_pages=2)
    with pytest.raises(DocumentValidationError) as exc:
        parse_document("scanned.pdf", blank_pdf, "pdf")
    assert exc.value.status_code == 422
    assert "scanned" in exc.value.message.lower()

    with pytest.raises(DocumentValidationError, match="could not be read"):
        parse_document("broken.pdf", b"%PDF-not-real", "pdf")


@pytest.mark.skipif(not SAMPLE_PDF.exists(), reason="Sample FantaCo PDF not found")
def test_parse_real_fantaco_pdf_preserves_page_numbers() -> None:
    content = SAMPLE_PDF.read_bytes()
    pages = parse_document(SAMPLE_PDF.name, content, "pdf")
    assert len(pages) >= 1
    assert all(isinstance(p.page, int) and p.page >= 1 for p in pages)
    assert len(pages[0].text) > 50


@pytest.mark.skipif(not SAMPLE_DOCX.exists(), reason="Sample FantaCo DOCX not found")
def test_parse_real_fantaco_docx() -> None:
    content = SAMPLE_DOCX.read_bytes()
    pages = parse_document(SAMPLE_DOCX.name, content, "docx")
    assert len(pages) == 1
    assert len(pages[0].text) > 100
