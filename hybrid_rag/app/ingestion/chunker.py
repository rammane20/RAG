"""Boundary-aware overlapping text chunker with page-accurate metadata."""

from __future__ import annotations

import hashlib

from app.ingestion.validators import ExtractedPage
from app.logging_config import get_logger
from app.schemas import ChunkMetadata, DocumentChunk, FileType

logger = get_logger("ingestion.chunker")


def make_doc_id(filename: str) -> str:
    """Create a deterministic document ID from the normalized filename."""
    normalized = filename.strip().lower().encode("utf-8")
    return hashlib.sha256(normalized).hexdigest()[:16]


def _find_split_end(text: str, start: int, max_end: int) -> int:
    """Prefer splitting on paragraph, sentence, or space past the halfway mark."""
    if max_end >= len(text):
        return len(text)

    min_end = start + (max_end - start) // 2
    window = text[start:max_end]

    for sep in ("\n\n", ". ", "? ", "! ", "\n", " "):
        idx = window.rfind(sep)
        candidate = start + idx + (len(sep.rstrip()) if sep in (". ", "? ", "! ") else 0)
        if candidate > min_end:
            return candidate

    return max_end


def split_text_with_overlap(
    text: str,
    chunk_size: int = 800,
    chunk_overlap: int = 150,
) -> list[str]:
    """Split a single text block into overlapping, boundary-aware chunks."""
    if chunk_size <= 0:
        raise ValueError(f"chunk_size must be positive, got {chunk_size}.")
    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError(
            f"chunk_overlap ({chunk_overlap}) must be >= 0 and < chunk_size ({chunk_size})."
        )

    cleaned = text.strip()
    if not cleaned:
        return []

    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    text_len = len(cleaned)

    while start < text_len:
        max_end = min(start + chunk_size, text_len)
        end = _find_split_end(cleaned, start, max_end)

        chunk_text = cleaned[start:end].strip()
        if chunk_text:
            chunks.append(chunk_text)

        if end >= text_len:
            break

        # Guarantee strict forward progress so overlapping can never loop forever
        next_start = max(end - chunk_overlap, start + 1)
        start = next_start

    return chunks


def chunk_pages(
    pages: list[ExtractedPage],
    filename: str,
    file_type: FileType,
    content_hash: str,
    chunk_size: int = 800,
    chunk_overlap: int = 150,
    doc_id: str | None = None,
) -> list[DocumentChunk]:
    """Chunk extracted pages individually so PDF page metadata stays accurate."""
    resolved_doc_id = doc_id or make_doc_id(filename)
    all_chunks: list[DocumentChunk] = []
    chunk_index = 0

    for page in pages:
        page_chunks = split_text_with_overlap(
            text=page.text,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )
        for text in page_chunks:
            chunk_id = f"{resolved_doc_id}_c{chunk_index:04d}"
            metadata = ChunkMetadata(
                doc_id=resolved_doc_id,
                filename=filename,
                file_type=file_type,
                page=page.page,
                chunk_index=chunk_index,
                chunk_id=chunk_id,
                content_hash=content_hash,
            )
            all_chunks.append(DocumentChunk(chunk_id=chunk_id, text=text, metadata=metadata))
            chunk_index += 1

    logger.info(
        "Chunked '%s' (doc_id=%s): %d page(s) -> %d chunk(s) (size=%d, overlap=%d)",
        filename,
        resolved_doc_id,
        len(pages),
        len(all_chunks),
        chunk_size,
        chunk_overlap,
    )
    return all_chunks
