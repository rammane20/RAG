"""Unit tests for the overlapping document chunker."""

from __future__ import annotations

import pytest

from app.ingestion.chunker import chunk_pages, make_doc_id, split_text_with_overlap
from app.ingestion.validators import ExtractedPage


def test_make_doc_id_is_case_insensitive_and_stable() -> None:
    assert make_doc_id("Policy.PDF") == make_doc_id("policy.pdf")
    assert len(make_doc_id("policy.pdf")) == 16
    assert make_doc_id("a.pdf") != make_doc_id("b.pdf")


def test_split_text_short_text_returns_single_chunk() -> None:
    text = "FantaCo offers 20 paid vacation days each year."
    assert split_text_with_overlap(text, chunk_size=200, chunk_overlap=40) == [text]


def test_split_text_creates_overlap_and_prefers_sentence_boundaries() -> None:
    sentences = [
        f"Sentence number {i} explains a clear company policy rule about employee benefits."
        for i in range(1, 15)
    ]
    text = " ".join(sentences)
    chunks = split_text_with_overlap(text, chunk_size=220, chunk_overlap=60)

    assert len(chunks) > 2
    assert all(len(c) <= 220 for c in chunks)
    # Consecutive chunks should share trailing/leading overlapping characters
    for prev, curr in zip(chunks, chunks[1:]):
        overlap_tail = prev[-30:]
        assert overlap_tail in curr


def test_split_text_handles_no_whitespace_without_infinite_loop() -> None:
    text = "A" * 500
    chunks = split_text_with_overlap(text, chunk_size=120, chunk_overlap=30)
    assert len(chunks) >= 5
    assert all(len(c) <= 120 for c in chunks)


def test_split_text_rejects_invalid_params() -> None:
    with pytest.raises(ValueError, match="chunk_size"):
        split_text_with_overlap("hello", chunk_size=0, chunk_overlap=0)
    with pytest.raises(ValueError, match="chunk_overlap"):
        split_text_with_overlap("hello", chunk_size=100, chunk_overlap=100)


def test_chunk_pages_preserves_pdf_page_numbers_and_unique_chunk_ids() -> None:
    pages = [
        ExtractedPage(text="Page one content. " * 20, page=1),
        ExtractedPage(text="Page two content. " * 20, page=2),
    ]
    chunks = chunk_pages(
        pages=pages,
        filename="handbook.pdf",
        file_type="pdf",
        content_hash="hash123",
        chunk_size=180,
        chunk_overlap=40,
    )

    assert len(chunks) >= 4
    ids = [c.chunk_id for c in chunks]
    assert len(ids) == len(set(ids))
    assert [c.metadata.chunk_index for c in chunks] == list(range(len(chunks)))
    assert any(c.metadata.page == 1 for c in chunks)
    assert any(c.metadata.page == 2 for c in chunks)
    assert all(c.metadata.filename == "handbook.pdf" for c in chunks)
    assert all(c.metadata.content_hash == "hash123" for c in chunks)
    assert all("Page one" in c.text for c in chunks if c.metadata.page == 1)
    assert all("Page two" in c.text for c in chunks if c.metadata.page == 2)
