"""Tests for configuration validation, logging setup, and Pydantic schemas."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import PROJECT_ROOT, Settings
from app.logging_config import configure_logging, get_logger
from app.schemas import (
    NOT_FOUND_MESSAGE,
    AskRequest,
    ChunkMetadata,
    DocumentChunk,
    HealthResponse,
)


def test_default_settings_are_valid() -> None:
    settings = Settings(_env_file=None)
    assert settings.llm_provider == "mock"
    assert settings.chunk_overlap < settings.chunk_size
    assert settings.max_file_size_bytes == 10 * 1024 * 1024
    assert settings.resolve_path("data/manifest.json") == (
        PROJECT_ROOT / "data/manifest.json"
    ).resolve()


def test_settings_env_override_and_normalization(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOG_LEVEL", "debug")
    monkeypatch.setenv("LLM_PROVIDER", "OPENAI")
    monkeypatch.setenv("LLM_MODEL", "custom-model")
    monkeypatch.setenv("CHUNK_SIZE", "600")
    monkeypatch.setenv("CHUNK_OVERLAP", "100")

    settings = Settings(_env_file=None)
    assert settings.log_level == "DEBUG"
    assert settings.llm_provider == "openai"
    assert settings.llm_model == "custom-model"
    assert settings.chunk_size == 600
    assert settings.chunk_overlap == 100


def test_settings_rejects_overlap_gte_chunk_size() -> None:
    with pytest.raises(ValidationError, match="CHUNK_OVERLAP"):
        Settings(_env_file=None, chunk_size=500, chunk_overlap=500)


def test_settings_rejects_invalid_log_level() -> None:
    with pytest.raises(ValidationError, match="Invalid LOG_LEVEL"):
        Settings(_env_file=None, log_level="VERBOSE")


def test_settings_rejects_invalid_llm_provider() -> None:
    with pytest.raises(ValidationError, match="Invalid LLM_PROVIDER"):
        Settings(_env_file=None, llm_provider="unknown")


def test_settings_absolute_path_kept_as_is(tmp_path: Path) -> None:
    settings = Settings(_env_file=None)
    assert settings.resolve_path(str(tmp_path)) == tmp_path


def test_configure_logging_is_idempotent() -> None:
    logger = configure_logging("WARNING")
    configure_logging("INFO")

    root = logging.getLogger()
    tagged_handlers = [h for h in root.handlers if getattr(h, "_hybrid_rag_handler", False)]
    assert len(tagged_handlers) == 1
    assert logger.level == logging.INFO

    child = get_logger("test_child")
    assert child.name == "hybrid_rag.test_child"


def test_ask_request_strips_and_rejects_blank() -> None:
    req = AskRequest(question="  What is the vacation policy?  ", mode="hybrid", top_k=5)
    assert req.question == "What is the vacation policy?"

    with pytest.raises(ValidationError):
        AskRequest(question="   ")

    with pytest.raises(ValidationError):
        AskRequest(question="Valid?", mode="fuzzy")  # type: ignore[arg-type]


def test_chunk_metadata_and_constants() -> None:
    meta = ChunkMetadata(
        doc_id="abc123",
        filename="policy.pdf",
        file_type="pdf",
        page=2,
        chunk_index=0,
        chunk_id="abc123_c0000",
        content_hash="deadbeef",
    )
    chunk = DocumentChunk(chunk_id=meta.chunk_id, text="Sample policy text.", metadata=meta)
    assert chunk.metadata.page == 2
    assert NOT_FOUND_MESSAGE == "Not found in your documents"

    health = HealthResponse(
        status="ok",
        app_name="Test",
        llm_provider="mock",
        llm_model="gpt-4o-mini",
        total_documents=0,
        total_chunks=0,
        chroma_bm25_in_sync=True,
    )
    assert health.chroma_bm25_in_sync is True
