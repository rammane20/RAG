"""Tests for Vercel entrypoint settings and `/api` routing wrapper."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from api.index import build_vercel_settings, create_vercel_app
from app.config import PROJECT_ROOT, Settings
from app.llm.mock_provider import MockLLMProvider
from app.main import AppContainer
from app.rag_service import RAGService
from app.retrieval.bm25_store import BM25Store
from app.retrieval.hybrid_store import HybridStore
from app.retrieval.vector_store import ChromaVectorStore
from tests.test_vector_store import FakeEmbedder


def test_build_vercel_settings_uses_tmp_and_caps_upload_size(monkeypatch) -> None:
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("MAX_FILE_SIZE_MB", "25")
    settings = build_vercel_settings()
    assert settings.max_file_size_mb == 4.0
    assert "tmp" in str(settings.chroma_dir).lower()
    assert "tmp" in str(settings.bm25_file).lower()


def test_vercel_app_serves_health_with_injected_container(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        chroma_persist_dir=str(tmp_path / "chroma"),
        bm25_index_path=str(tmp_path / "bm25" / "index.json"),
        manifest_path=str(tmp_path / "manifest.json"),
        upload_dir=str(tmp_path / "uploads"),
        max_file_size_mb=4.0,
    )
    vec = ChromaVectorStore(settings.chroma_dir, "vc_test", FakeEmbedder())
    bm25 = BM25Store(settings.bm25_file)
    store = HybridStore(vec, bm25, settings.manifest_file, settings.uploads_dir)
    llm = MockLLMProvider()
    rag = RAGService(store, llm, settings)

    vercel_app = create_vercel_app(AppContainer(settings, store, llm, rag))

    with TestClient(vercel_app) as client:
        resp = client.get("/api/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"


def test_vercel_json_and_web_assets_exist() -> None:
    vercel_cfg = json.loads((PROJECT_ROOT / "vercel.json").read_text(encoding="utf-8"))
    assert vercel_cfg["outputDirectory"] == "web"
    assert any(r["destination"] == "/api/index.py" for r in vercel_cfg["rewrites"])

    assert (PROJECT_ROOT / "web" / "index.html").exists()
    assert (PROJECT_ROOT / "web" / "styles.css").exists()
    assert (PROJECT_ROOT / "web" / "app.js").exists()
    assert (PROJECT_ROOT / "web" / "assets" / "rag-architecture.png").exists()
    assert (PROJECT_ROOT / "web" / "assets" / "rag-ui-1.png").exists()
    assert (PROJECT_ROOT / "web" / "assets" / "rag-ui-2.png").exists()
    assert (PROJECT_ROOT / "web" / "assets" / "hero-hybrid-rag.jpg").exists()
    assert (PROJECT_ROOT / "web" / "assets" / "security-guardrail.jpg").exists()
    assert (PROJECT_ROOT / "web" / "assets" / "eval-analytics.jpg").exists()
    assert (PROJECT_ROOT / "web" / "assets" / "hybrid-rag-architecture.svg").exists()
    assert (PROJECT_ROOT / "web" / "data" / "eval_report.json").exists()
