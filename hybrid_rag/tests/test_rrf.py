"""Unit tests for Reciprocal Rank Fusion and unified retrieval."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from app.retrieval.bm25_store import BM25Store
from app.retrieval.hybrid_store import HybridStore
from app.retrieval.rrf import reciprocal_rank_fusion, retrieve
from app.retrieval.vector_store import ChromaVectorStore
from app.schemas import ChunkMetadata, DocumentChunk, DocumentRecord, RetrievedChunk
from tests.test_vector_store import FakeEmbedder


def _hit(chunk_id: str, source: str, score: float, rank: int) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id,
        text=f"Text for {chunk_id}",
        metadata=ChunkMetadata(
            doc_id="doc1",
            filename="handbook.pdf",
            file_type="pdf",
            page=1,
            chunk_index=0,
            chunk_id=chunk_id,
            content_hash="hash1",
        ),
        score=score,
        source=source,  # type: ignore[arg-type]
        bm25_rank=rank if source == "bm25" else None,
        vector_rank=rank if source == "vector" else None,
    )


def test_rrf_boosts_chunks_found_by_both_retrievers() -> None:
    k = 60
    bm25_hits = [
        _hit("only_bm25", "bm25", 12.5, 1),
        _hit("both_agree", "bm25", 9.0, 2),
    ]
    vector_hits = [
        _hit("only_vec", "vector", 0.92, 1),
        _hit("both_agree", "vector", 0.89, 2),
    ]

    fused = reciprocal_rank_fusion(bm25_hits, vector_hits, k=k, top_k=5)
    assert [h.chunk_id for h in fused] == ["both_agree", "only_bm25", "only_vec"]

    top = fused[0]
    assert top.source == "hybrid"
    assert top.bm25_rank == 2
    assert top.vector_rank == 2
    assert top.score == pytest.approx(2.0 / (k + 2))
    assert fused[1].score == pytest.approx(1.0 / (k + 1))


def test_rrf_handles_empty_dedup_topk_and_invalid_k() -> None:
    assert reciprocal_rank_fusion([], [], k=60, top_k=5) == []

    dup_bm25 = [_hit("c1", "bm25", 5.0, 1), _hit("c1", "bm25", 4.0, 2), _hit("c2", "bm25", 3.0, 3)]
    fused = reciprocal_rank_fusion(dup_bm25, [], k=60, top_k=1)
    assert len(fused) == 1
    assert fused[0].chunk_id == "c1"
    assert fused[0].bm25_rank == 1

    with pytest.raises(ValueError, match="k must be >= 1"):
        reciprocal_rank_fusion([], [], k=0, top_k=5)


def test_retrieve_supports_bm25_vector_and_hybrid_modes(tmp_path: Path) -> None:
    vec = ChromaVectorStore(tmp_path / "chroma", "rrf_test", FakeEmbedder())
    bm25 = BM25Store(tmp_path / "bm25" / "index.json")
    store = HybridStore(vec, bm25, tmp_path / "manifest.json")

    chunks = [
        DocumentChunk(
            chunk_id="doc1_c0000",
            text="Vacation policy gives 20 paid vacation days per year.",
            metadata=ChunkMetadata(
                doc_id="doc1",
                filename="hr.pdf",
                file_type="pdf",
                page=1,
                chunk_index=0,
                chunk_id="doc1_c0000",
                content_hash="h1",
            ),
        ),
        DocumentChunk(
            chunk_id="doc1_c0001",
            text="Reset your laptop password inside the IT security portal.",
            metadata=ChunkMetadata(
                doc_id="doc1",
                filename="hr.pdf",
                file_type="pdf",
                page=2,
                chunk_index=1,
                chunk_id="doc1_c0001",
                content_hash="h1",
            ),
        ),
    ]
    rec = DocumentRecord(
        doc_id="doc1",
        filename="hr.pdf",
        file_type="pdf",
        size_bytes=120,
        chunk_count=2,
        content_hash="h1",
        uploaded_at=datetime.now(timezone.utc).isoformat(),
    )
    store.index_document(rec, chunks)

    bm25_res = retrieve(store, "vacation days", mode="bm25", top_k_final=2)
    vec_res = retrieve(store, "vacation days", mode="vector", top_k_final=2)
    hyb_res = retrieve(store, "vacation days", mode="hybrid", top_k_final=2)

    assert bm25_res[0].chunk_id == "doc1_c0000" and bm25_res[0].source == "bm25"
    assert vec_res[0].chunk_id == "doc1_c0000" and vec_res[0].source == "vector"
    assert hyb_res[0].chunk_id == "doc1_c0000" and hyb_res[0].source == "hybrid"
    assert hyb_res[0].bm25_rank == 1 and hyb_res[0].vector_rank == 1
