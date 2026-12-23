"""Unit tests for embeddings helper and persistent ChromaDB vector store."""

from __future__ import annotations

import math
from pathlib import Path

from app.retrieval.embeddings import resolve_device
from app.retrieval.vector_store import ChromaVectorStore
from app.schemas import ChunkMetadata, DocumentChunk


class FakeEmbedder:
    """Fast deterministic keyword-based embedder for unit tests (no model download)."""

    VOCAB = ("vacation", "remote", "password", "security", "stipend", "laptop")

    def _encode_one(self, text: str) -> list[float]:
        lower = text.lower()
        vec = [float(lower.count(word)) for word in self.VOCAB]
        # Avoid zero vector so cosine similarity stays well-defined
        if all(v == 0.0 for v in vec):
            vec = [1e-6] * len(self.VOCAB)
        norm = math.sqrt(sum(v * v for v in vec))
        return [v / norm for v in vec]

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self._encode_one(t) for t in texts]

    def embed_query(self, query: str) -> list[float]:
        return self._encode_one(query)


def _make_chunk(
    doc_id: str,
    chunk_index: int,
    text: str,
    filename: str = "handbook.pdf",
    file_type: str = "pdf",
    page: int | None = 1,
) -> DocumentChunk:
    chunk_id = f"{doc_id}_c{chunk_index:04d}"
    return DocumentChunk(
        chunk_id=chunk_id,
        text=text,
        metadata=ChunkMetadata(
            doc_id=doc_id,
            filename=filename,
            file_type=file_type,  # type: ignore[arg-type]
            page=page,
            chunk_index=chunk_index,
            chunk_id=chunk_id,
            content_hash="hash_abc",
        ),
    )


def test_resolve_device_respects_explicit_choice() -> None:
    assert resolve_device("cpu") == "cpu"
    assert resolve_device("cuda") == "cuda"


def test_vector_store_empty_search_returns_empty(tmp_path: Path) -> None:
    store = ChromaVectorStore(tmp_path / "chroma", "test_empty", FakeEmbedder())
    assert store.count() == 0
    assert store.search("vacation policy", top_k=5) == []


def test_vector_store_persists_across_restart_and_handles_none_page(tmp_path: Path) -> None:
    chroma_dir = tmp_path / "chroma_persist"
    embedder = FakeEmbedder()

    # Session 1: write chunks (including page=None for a DOCX chunk)
    store1 = ChromaVectorStore(chroma_dir, "test_persist", embedder)
    chunks = [
        _make_chunk("doc1", 0, "Employees receive 20 vacation days annually.", page=3),
        _make_chunk(
            "doc2",
            0,
            "Reset your laptop password via the IT security portal.",
            filename="it.docx",
            file_type="docx",
            page=None,
        ),
    ]
    store1.upsert_chunks(chunks)
    assert store1.count() == 2
    del store1

    # Session 2: reopen from disk (simulates server restart)
    store2 = ChromaVectorStore(chroma_dir, "test_persist", embedder)
    assert store2.count() == 2

    all_chunks = store2.get_all_chunks()
    doc2_chunk = next(c for c in all_chunks if c.metadata.doc_id == "doc2")
    assert doc2_chunk.metadata.page is None

    hits = store2.search("vacation days", top_k=2)
    assert len(hits) == 2
    assert hits[0].chunk_id == "doc1_c0000"
    assert hits[0].vector_rank == 1
    assert hits[0].source == "vector"
    assert hits[0].metadata.page == 3
    assert hits[0].score > hits[1].score


def test_vector_store_delete_by_doc_id(tmp_path: Path) -> None:
    store = ChromaVectorStore(tmp_path / "chroma_del", "test_del", FakeEmbedder())
    store.upsert_chunks(
        [
            _make_chunk("doc1", 0, "Vacation policy details."),
            _make_chunk("doc1", 1, "More vacation stipend details."),
            _make_chunk("doc2", 0, "Laptop password security policy."),
        ]
    )
    assert store.count() == 3

    deleted = store.delete_by_doc_id("doc1")
    assert deleted == 2
    assert store.count() == 1
    assert store.get_all_chunk_ids() == {"doc2_c0000"}
    assert store.delete_by_doc_id("missing_doc") == 0
