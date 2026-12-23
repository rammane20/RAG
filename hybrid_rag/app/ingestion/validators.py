"""Validation helpers for uploaded documents and extracted text."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from app.schemas import FileType

ALLOWED_EXTENSIONS: dict[str, FileType] = {
    ".pdf": "pdf",
    ".docx": "docx",
    ".txt": "txt",
}

_SAFE_NAME_RE = re.compile(r"[^\w.\- ()]+")


class DocumentValidationError(Exception):
    """Raised when an uploaded file fails validation or cannot be parsed."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


@dataclass(frozen=True)
class ExtractedPage:
    """Extracted text from one page (PDF) or an entire document (DOCX/TXT)."""

    text: str
    page: Optional[int] = None


def sanitize_filename(filename: str) -> str:
    """Strip directory components and unsafe characters from an upload filename."""
    # Handle both POSIX and Windows separators regardless of host OS
    raw_name = filename.replace("\\", "/").split("/")[-1].strip()
    cleaned = _SAFE_NAME_RE.sub("_", raw_name).strip(" .")
    return cleaned


def compute_content_hash(content: bytes) -> str:
    """Return the SHA-256 hex digest of raw file bytes."""
    return hashlib.sha256(content).hexdigest()


def validate_upload(
    filename: str,
    content: bytes,
    max_size_bytes: int,
) -> tuple[str, FileType]:
    """Validate filename extension, non-emptiness, and file size limit.

    Returns:
        (safe_filename, file_type)
    """
    safe_name = sanitize_filename(filename or "")
    if not safe_name:
        raise DocumentValidationError(
            "Filename is missing or invalid.",
            status_code=400,
        )

    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        supported = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise DocumentValidationError(
            f"Unsupported file type '{ext or '(none)'}' for '{safe_name}'. "
            f"Supported formats: {supported}.",
            status_code=415,
        )

    if len(content) == 0:
        raise DocumentValidationError(
            f"File '{safe_name}' is empty (0 bytes). Please upload a file with readable text.",
            status_code=400,
        )

    if len(content) > max_size_bytes:
        actual_mb = len(content) / (1024 * 1024)
        limit_mb = max_size_bytes / (1024 * 1024)
        raise DocumentValidationError(
            f"File '{safe_name}' is {actual_mb:.2f} MB, which exceeds the "
            f"{limit_mb:.2f} MB upload limit.",
            status_code=413,
        )

    return safe_name, ALLOWED_EXTENSIONS[ext]


def validate_extracted_text(
    pages: list[ExtractedPage],
    file_type: FileType,
    filename: str,
    min_extracted_chars: int = 50,
    min_avg_chars_per_page: int = 30,
) -> None:
    """Reject empty, whitespace-only, or likely scanned (image-only) files."""
    if not pages:
        raise DocumentValidationError(
            f"File '{filename}' contains no readable pages or text.",
            status_code=422,
        )

    total_chars = sum(len(re.sub(r"\s+", "", page.text)) for page in pages)

    if file_type == "pdf":
        page_count = len(pages)
        avg_chars = total_chars / page_count
        if total_chars == 0 or total_chars < min_extracted_chars or avg_chars < min_avg_chars_per_page:
            raise DocumentValidationError(
                f"PDF '{filename}' appears to be empty or scanned (image-only): "
                f"extracted only {total_chars} non-whitespace characters across "
                f"{page_count} page(s) ({avg_chars:.1f} chars/page). "
                "This assistant does not run OCR; please upload a text-based PDF.",
                status_code=422,
            )
    elif total_chars < min_extracted_chars:
        raise DocumentValidationError(
            f"File '{filename}' contains too little readable text "
            f"({total_chars} non-whitespace characters; minimum is {min_extracted_chars}).",
            status_code=422,
        )
