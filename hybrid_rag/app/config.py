"""Application configuration loaded from environment variables and `.env`."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent

ALLOWED_LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
ALLOWED_LLM_PROVIDERS = {"mock", "openai"}


class Settings(BaseSettings):
    """Typed runtime settings with validation."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # App & Logging
    app_name: str = "FantaCo Hybrid RAG Assist"
    log_level: str = "INFO"
    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)
    api_base_url: str = "http://127.0.0.1:8000"

    # Upload & Parsing Limits
    max_file_size_mb: float = Field(default=10.0, gt=0, le=100)
    min_extracted_chars: int = Field(default=50, ge=1)
    min_avg_chars_per_page: int = Field(default=30, ge=1)

    # Chunking
    chunk_size: int = Field(default=800, ge=100, le=4000)
    chunk_overlap: int = Field(default=150, ge=0, le=1000)

    # Storage & Retrieval
    chroma_persist_dir: str = "data/chroma_db"
    chroma_collection_name: str = "hybrid_rag_docs"
    bm25_index_path: str = "data/bm25_index/index.json"
    manifest_path: str = "data/manifest.json"
    upload_dir: str = "data/uploads"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_device: Literal["auto", "cpu", "cuda"] = "auto"
    top_k_vector: int = Field(default=10, ge=1, le=50)
    top_k_bm25: int = Field(default=10, ge=1, le=50)
    top_k_final: int = Field(default=5, ge=1, le=20)
    rrf_k: int = Field(default=60, ge=1, le=500)

    # Grounding Threshold
    min_relevance_score: float = Field(default=0.01, ge=0.0)

    # LLM Provider Layer
    llm_provider: str = "mock"
    llm_model: str = "gpt-4o-mini"
    llm_api_key: str = ""
    llm_base_url: str = ""
    llm_temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    llm_max_tokens: int = Field(default=512, ge=32, le=4096)
    llm_timeout_seconds: float = Field(default=30.0, gt=0, le=120)

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, value: str) -> str:
        normalized = value.strip().upper()
        if normalized not in ALLOWED_LOG_LEVELS:
            raise ValueError(
                f"Invalid LOG_LEVEL '{value}'. Choose one of: {sorted(ALLOWED_LOG_LEVELS)}"
            )
        return normalized

    @field_validator("llm_provider")
    @classmethod
    def validate_llm_provider(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in ALLOWED_LLM_PROVIDERS:
            raise ValueError(
                f"Invalid LLM_PROVIDER '{value}'. Choose one of: {sorted(ALLOWED_LLM_PROVIDERS)}"
            )
        return normalized

    @model_validator(mode="after")
    def validate_chunk_overlap(self) -> "Settings":
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError(
                f"CHUNK_OVERLAP ({self.chunk_overlap}) must be smaller than "
                f"CHUNK_SIZE ({self.chunk_size})."
            )
        return self

    @property
    def max_file_size_bytes(self) -> int:
        return int(self.max_file_size_mb * 1024 * 1024)

    def resolve_path(self, path_str: str) -> Path:
        """Resolve relative paths against PROJECT_ROOT (`hybrid_rag/`)."""
        path = Path(path_str)
        return path if path.is_absolute() else (PROJECT_ROOT / path).resolve()

    @property
    def chroma_dir(self) -> Path:
        return self.resolve_path(self.chroma_persist_dir)

    @property
    def bm25_file(self) -> Path:
        return self.resolve_path(self.bm25_index_path)

    @property
    def manifest_file(self) -> Path:
        return self.resolve_path(self.manifest_path)

    @property
    def uploads_dir(self) -> Path:
        return self.resolve_path(self.upload_dir)

    def ensure_data_dirs(self) -> None:
        """Create local storage directories if they do not exist yet."""
        self.chroma_dir.mkdir(parents=True, exist_ok=True)
        self.bm25_file.parent.mkdir(parents=True, exist_ok=True)
        self.manifest_file.parent.mkdir(parents=True, exist_ok=True)
        self.uploads_dir.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached Settings instance for the current process."""
    return Settings()
