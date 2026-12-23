"""Text extractors for PDF, DOCX, and TXT uploads."""

from __future__ import annotations

import io
import re
from zipfile import BadZipFile

from docx import Document as DocxDocument
from docx.opc.exceptions import PackageNotFoundError
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.ingestion.validators import (
    DocumentValidationError,
    ExtractedPage,
    validate_extracted_text,
)
from app.logging_config import get_logger
from app.schemas import FileType

logger = get_logger("ingestion.parsers")

_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")
_MULTI_SPACE_RE = re.compile(r"[ \t\r\f\v]+")


def _normalize_text(raw: str) -> str:
    """Clean excessive whitespace while keeping paragraph breaks."""
    lines = [_MULTI_SPACE_RE.sub(" ", line).strip() for line in raw.replace("\r\n", "\n").split("\n")]
    joined = "\n".join(lines)
    return _MULTI_NEWLINE_RE.sub("\n\n", joined).strip()


def _parse_pdf(filename: str, content: bytes) -> list[ExtractedPage]:
    try:
        reader = PdfReader(io.BytesIO(content))
    except PdfReadError as exc:
        logger.warning("Corrupted PDF '%s': %s", filename, exc)
        raise DocumentValidationError(
            f"PDF '{filename}' could not be read (file may be corrupted or invalid).",
            status_code=422,
        ) from exc
    except Exception as exc:
        logger.exception("Unexpected error opening PDF '%s'", filename)
        raise DocumentValidationError(
            f"PDF '{filename}' could not be parsed: {exc}",
            status_code=422,
        ) from exc

    if reader.is_encrypted:
        raise DocumentValidationError(
            f"PDF '{filename}' is password-protected. Please remove the password and re-upload.",
            status_code=422,
        )

    pages: list[ExtractedPage] = []
    for page_num, page in enumerate(reader.pages, start=1):
        try:
            text = _normalize_text(page.extract_text() or "")
        except Exception as exc:
            logger.warning("Failed extracting page %d of '%s': %s", page_num, filename, exc)
            text = ""
        pages.append(ExtractedPage(text=text, page=page_num))

    return pages


def _parse_docx(filename: str, content: bytes) -> list[ExtractedPage]:
    try:
        doc = DocxDocument(io.BytesIO(content))
    except (PackageNotFoundError, BadZipFile, ValueError) as exc:
        logger.warning("Invalid DOCX '%s': %s", filename, exc)
        raise DocumentValidationError(
            f"DOCX '{filename}' could not be read (file may be corrupted or not a valid .docx).",
            status_code=422,
        ) from exc
    except Exception as exc:
        logger.exception("Unexpected error opening DOCX '%s'", filename)
        raise DocumentValidationError(
            f"DOCX '{filename}' could not be parsed: {exc}",
            status_code=422,
        ) from exc

    blocks: list[str] = []
    for paragraph in doc.paragraphs:
        cleaned = _normalize_text(paragraph.text)
        if cleaned:
            blocks.append(cleaned)

    # Also extract table cells, since policy/HR docs frequently use tables
    for table in doc.tables:
        for row in table.rows:
            cells = [_normalize_text(cell.text) for cell in row.cells]
            non_empty = [c for c in cells if c]
            if non_empty:
                blocks.append(" | ".join(non_empty))

    combined = "\n\n".join(blocks)
    return [ExtractedPage(text=combined, page=None)]


def _parse_txt(filename: str, content: bytes) -> list[ExtractedPage]:
    if b"\x00" in content:
        raise DocumentValidationError(
            f"TXT file '{filename}' appears to contain binary data, not plain text.",
            status_code=422,
        )

    try:
        decoded = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        logger.warning("UTF-8 decode failed for TXT '%s': %s", filename, exc)
        raise DocumentValidationError(
            f"TXT file '{filename}' is not valid UTF-8 text. Please save it as UTF-8 and re-upload.",
            status_code=422,
        ) from exc

    return [ExtractedPage(text=_normalize_text(decoded), page=None)]


def parse_document(
    filename: str,
    content: bytes,
    file_type: FileType,
    min_extracted_chars: int = 50,
    min_avg_chars_per_page: int = 30,
) -> list[ExtractedPage]:
    """Parse PDF, DOCX, or TXT bytes and reject empty/scanned documents."""
    logger.info("Parsing %s document '%s' (%d bytes)", file_type.upper(), filename, len(content))

    if file_type == "pdf":
        pages = _parse_pdf(filename, content)
    elif file_type == "docx":
        pages = _parse_docx(filename, content)
    elif file_type == "txt":
        pages = _parse_txt(filename, content)
    else:
        raise DocumentValidationError(
            f"Unsupported file type '{file_type}'.",
            status_code=415,
        )

    validate_extracted_text(
        pages=pages,
        file_type=file_type,
        filename=filename,
        min_extracted_chars=min_extracted_chars,
        min_avg_chars_per_page=min_avg_chars_per_page,
    )

    non_empty_pages = [p for p in pages if p.text]
    logger.info(
        "Parsed '%s': %d total page(s), %d with text",
        filename,
        len(pages),
        len(non_empty_pages),
    )
    return non_empty_pages
