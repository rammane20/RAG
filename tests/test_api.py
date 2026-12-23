"""FastAPI endpoint tests covering upload, list, delete, ask, and error paths."""

from __future__ import annotations

import io
from pathlib import Path

from fastapi.testclient import TestClient
from pypdf import PdfWriter

from app.config import Settings
from app.llm.mock_provider import MockLLMProvider
from app.main import AppContainer, create_app
from app.rag_service import RAGService
from app.retrieval.bm25_store import BM25Store
from app.retrieval.hybrid_store import HybridStore
from app.retrieval.vector_store import ChromaVectorStore
from app.schemas import NOT_FOUND_MESSAGE
from tests.test_vector_store import FakeEmbedder


def _make_test_client(tmp_path: Path, max_file_size_mb: float = 0.01) -> TestClient:
    settings = Settings(
        _env_file=None,
        chroma_persist_dir=str(tmp_path / "chroma"),
        bm25_index_path=str(tmp_path / "bm25" / "index.json"),
        manifest_path=str(tmp_path / "manifest.json"),
        upload_dir=str(tmp_path / "uploads"),
        max_file_size_mb=max_file_size_mb,
        min_extracted_chars=20,
        min_avg_chars_per_page=10,
        min_relevance_score=0.01,
        llm_provider="mock",
    )
    vec = ChromaVectorStore(settings.chroma_dir, "api_test", FakeEmbedder())
    bm25 = BM25Store(settings.bm25_file)
    store = HybridStore(vec, bm25, settings.manifest_file, settings.uploads_dir)
    llm = MockLLMProvider()
    rag = RAGService(store, llm, settings)
    app = create_app(AppContainer(settings=settings, store=store, llm_provider=llm, rag_service=rag))
    return TestClient(app)


def _blank_pdf() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def test_health_and_empty_documents_list(tmp_path: Path) -> None:
    with _make_test_client(tmp_path) as client:
        health = client.get("/health")
        assert health.status_code == 200
        data = health.json()
        assert data["status"] == "ok"
        assert data["total_documents"] == 0
        assert data["chroma_bm25_in_sync"] is True

        listing = client.get("/documents")
        assert listing.status_code == 200
        assert listing.json() == {"total_documents": 0, "total_chunks": 0, "documents": []}


def test_upload_validation_rejects_bad_files(tmp_path: Path) -> None:
    with _make_test_client(tmp_path, max_file_size_mb=0.001) as client:
        # Unsupported file type
        r1 = client.post("/upload", files={"file": ("app.exe", b"binary", "application/octet-stream")})
        assert r1.status_code == 415
        assert "Supported formats" in r1.json()["detail"]

        # Empty file
        r2 = client.post("/upload", files={"file": ("empty.txt", b"", "text/plain")})
        assert r2.status_code == 400
        assert "empty" in r2.json()["detail"].lower()

        # Oversized file (> ~1 KB limit)
        r3 = client.post("/upload", files={"file": ("big.txt", b"a" * 2048, "text/plain")})
        assert r3.status_code == 413
        assert "exceeds" in r3.json()["detail"].lower()

    with _make_test_client(tmp_path, max_file_size_mb=1.0) as client:
        # Scanned blank PDF
        r4 = client.post("/upload", files={"file": ("scan.pdf", _blank_pdf(), "application/pdf")})
        assert r4.status_code == 422
        assert "scanned" in r4.json()["detail"].lower()


def test_upload_dedup_replace_ask_and_delete_flow(tmp_path: Path) -> None:
    with _make_test_client(tmp_path, max_file_size_mb=1.0) as client:
        content_v1 = b"Full-time employees receive 20 paid vacation days per calendar year."
        up1 = client.post("/upload", files={"file": ("hr_policy.txt", content_v1, "text/plain")})
        assert up1.status_code == 201
        assert up1.json()["status"] == "indexed"
        doc_id = up1.json()["document"]["doc_id"]

        # Duplicate upload is skipped (200, no extra chunks)
        dup = client.post("/upload", files={"file": ("hr_policy.txt", content_v1, "text/plain")})
        assert dup.status_code == 200
        assert dup.json()["status"] == "duplicate_skipped"
        assert client.get("/documents").json()["total_chunks"] == 1

        # Ask answerable question (hybrid mode)
        ask_ok = client.post(
            "/ask",
            json={"question": "How many vacation days do employees receive?", "mode": "hybrid"},
        )
        assert ask_ok.status_code == 200
        body = ask_ok.json()
        assert body["found"] is True
        assert "20 paid vacation days" in body["answer"]
        assert len(body["citations"]) == 1
        assert body["citations"][0]["filename"] == "hr_policy.txt"
        assert body["latency_ms"] >= 0.0

        # Ask unanswerable question
        ask_miss = client.post(
            "/ask",
            json={"question": "What is the office Wi-Fi password?", "mode": "hybrid"},
        )
        assert ask_miss.status_code == 200
        assert ask_miss.json()["found"] is False
        assert ask_miss.json()["answer"] == NOT_FOUND_MESSAGE
        assert ask_miss.json()["citations"] == []

        # Replace same filename with updated content
        content_v2 = b"Full-time employees receive 25 paid vacation days plus a remote stipend."
        rep = client.post("/upload", files={"file": ("hr_policy.txt", content_v2, "text/plain")})
        assert rep.status_code == 200
        assert rep.json()["status"] == "replaced"
        ask_v2 = client.post(
            "/ask",
            json={"question": "How many vacation days do employees receive?", "mode": "bm25"},
        )
        assert "25 paid vacation days" in ask_v2.json()["answer"]

        # Delete document & confirm 404 on repeat delete
        deleted = client.delete(f"/documents/{doc_id}")
        assert deleted.status_code == 200
        assert deleted.json()["deleted_chunks"] == 1
        assert client.get("/documents").json()["total_documents"] == 0

        missing = client.delete(f"/documents/{doc_id}")
        assert missing.status_code == 404
