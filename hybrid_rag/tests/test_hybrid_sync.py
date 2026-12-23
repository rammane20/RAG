"""Tests for BM25 persistence and ChromaDB/BM25 synchronization."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from app.retrieval.bm25_store import BM25Store, tokenize
from app.retrieval.hybrid_store import HybridStore
from app.retrieval.vector_store import ChromaVectorStore
from app.schemas import ChunkMetadata, DocumentChunk, DocumentRecord
from tests.test_vector_store import FakeEmbedder


def _make_record_and_chunks(
    doc_id: str,
    filename: str,
    content_hash: str,
    texts: list[str],
    file_type: str = "pdf",
) -> tuple[DocumentRecord, list[DocumentChunk]]:
    chunks = [
        DocumentChunk(
            chunk_id=f"{doc_id}_c{idx:04d}",
            text=text,
            metadata=ChunkMetadata(
                doc_id=doc_id,
                filename=filename,
                file_type=file_type,  # type: ignore[arg-type]
                page=idx + 1 if file_type == "pdf" else None,
                chunk_index=idx,
                chunk_id=f"{doc_id}_c{idx:04d}",
                content_hash=content_hash,
            ),
        )
        for idx, text in enumerate(texts)
    ]
    record = DocumentRecord(
        doc_id=doc_id,
        filename=filename,
        file_type=file_type,  # type: ignore[arg-type]
        size_bytes=sum(len(t.encode("utf-8")) for t in texts),
        chunk_count=len(chunks),
        content_hash=content_hash,
        uploaded_at=datetime.now(timezone.utc).isoformat(),
    )
    return record, chunks


def _build_hybrid_store(base_dir: Path) -> HybridStore:
    vec = ChromaVectorStore(base_dir / "chroma_db", "hybrid_test", FakeEmbedder())
    bm25 = BM25Store(base_dir / "bm25_index" / "index.json")
    return HybridStore(
        vector_store=vec,
        bm25_store=bm25,
        manifest_path=base_dir / "manifest.json",
        uploads_dir=base_dir / "uploads",
    )


def test_tokenize_handles_punctuation_and_case() -> None:
    assert tokenize("Error ERR-404: CloudSync's VPN!") == [
        "error",
        "err",
        "404",
        "cloudsync",
        "s",
        "vpn",
    ]


def test_bm25_filters_zero_scores_and_persists(tmp_path: Path) -> None:
    index_path = tmp_path / "bm25" / "index.json"
    store1 = BM25Store(index_path)
    _, chunks = _make_record_and_chunks(
        "doc1",
        "hr.pdf",
        "hash1",
        [
            "Employees receive 20 vacation days per year.",
            "Reset your laptop password at the IT security portal.",
        ],
    )
    store1.upsert_chunks(chunks)
    assert store1.count() == 2

    # Unrelated query yields zero-score hits -> filtered out cleanly
    assert store1.search("quantum banana rocket", top_k=5) == []

    # Reload from JSON snapshot (no pickle)
    store2 = BM25Store(index_path)
    hits = store2.search("ERR vacation days", top_k=2)
    assert len(hits) == 1
    assert hits[0].chunk_id == "doc1_c0000"
    assert hits[0].bm25_rank == 1
    assert hits[0].source == "bm25"


def test_hybrid_store_dedup_replace_delete_and_restart(tmp_path: Path) -> None:
    store = _build_hybrid_store(tmp_path)

    rec1, chunks1 = _make_record_and_chunks(
        "doc_hr",
        "hr.pdf",
        "hash_v1",
        ["Employees receive 20 vacation days annually."],
    )
    status, saved = store.index_document(rec1, chunks1, raw_bytes=b"v1-bytes")
    assert status == "indexed"
    assert saved.chunk_count == 1
    assert store.is_in_sync()

    # Re-upload exact same file -> skipped (no duplicates)
    status, _ = store.index_document(rec1, chunks1, raw_bytes=b"v1-bytes")
    assert status == "duplicate_skipped"
    assert store.total_chunks() == 1

    # Re-upload identical content under a different filename -> also skipped
    rec_copy, chunks_copy = _make_record_and_chunks(
        "doc_hr_copy",
        "hr_copy.pdf",
        "hash_v1",
        ["Employees receive 20 vacation days annually."],
    )
    status, returned = store.index_document(rec_copy, chunks_copy, raw_bytes=b"v1-bytes")
    assert status == "duplicate_skipped"
    assert returned.doc_id == "doc_hr"
    assert store.total_chunks() == 1

    # Re-upload same filename with updated content -> replaces cleanly in BOTH stores
    rec2, chunks2 = _make_record_and_chunks(
        "doc_hr",
        "hr.pdf",
        "hash_v2",
        ["Employees receive 25 vacation days annually plus remote stipend."],
    )
    status, _ = store.index_document(rec2, chunks2, raw_bytes=b"v2-bytes")
    assert status == "replaced"
    assert store.total_chunks() == 1
    assert store.is_in_sync()
    assert "25 vacation days" in store.search_bm25("vacation", top_k=1)[0].text
    assert "25 vacation days" in store.search_vector("stipend", top_k=1)[0].text

    # Simulate restart by creating a brand-new HybridStore on the same paths
    del store
    restarted = _build_hybrid_store(tmp_path)
    assert restarted.is_in_sync()
    assert len(restarted.list_documents()) == 1
    assert restarted.total_chunks() == 1

    # Delete removes from ChromaDB, BM25, manifest, and uploads dir
    deleted = restarted.delete_document("doc_hr")
    assert deleted is not None
    assert deleted[1] == 1
    assert restarted.total_chunks() == 0
    assert restarted.list_documents() == []
    assert restarted.is_in_sync()
    assert not (tmp_path / "uploads" / "doc_hr.pdf").exists()


def test_hybrid_store_auto_repairs_missing_or_corrupted_bm25(tmp_path: Path) -> None:
    store = _build_hybrid_store(tmp_path)
    rec, chunks = _make_record_and_chunks(
        "doc_it",
        "it.pdf",
        "hash_it",
        ["Use strong password security on your company laptop."],
    )
    store.index_document(rec, chunks)
    del store

    # Corrupt BM25 JSON snapshot on disk
    bm25_file = tmp_path / "bm25_index" / "index.json"
    bm25_file.write_text("{corrupted-json", encoding="utf-8")

    # Restart -> automatically repairs BM25 from ChromaDB
    repaired = _build_hybrid_store(tmp_path)
    assert repaired.is_in_sync()
    hits = repaired.search_bm25("password laptop", top_k=3)
    assert len(hits) == 1
    assert hits[0].chunk_id == "doc_it_c0000"
