"""Pydantic v2 data models shared across ingestion, retrieval, LLM, and API."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

NOT_FOUND_MESSAGE = "Not found in your documents"

FileType = Literal["pdf", "docx", "txt"]
RetrievalMode = Literal["bm25", "vector", "hybrid"]
RetrievalSource = Literal["bm25", "vector", "hybrid"]


class ChunkMetadata(BaseModel):
    """Metadata stored alongside every chunk in ChromaDB and BM25."""

    doc_id: str
    filename: str
    file_type: FileType
    page: Optional[int] = None  # 1-indexed for PDF; None for DOCX/TXT
    chunk_index: int = Field(ge=0)
    chunk_id: str
    content_hash: str


class DocumentChunk(BaseModel):
    """A single overlapping chunk produced during document ingestion."""

    chunk_id: str
    text: str = Field(min_length=1)
    metadata: ChunkMetadata


class RetrievedChunk(BaseModel):
    """A ranked chunk returned by BM25, vector search, or RRF fusion."""

    chunk_id: str
    text: str
    metadata: ChunkMetadata
    score: float
    source: RetrievalSource
    bm25_rank: Optional[int] = Field(default=None, ge=1)
    vector_rank: Optional[int] = Field(default=None, ge=1)


class Citation(BaseModel):
    """Human-readable source reference attached to an answer."""

    chunk_id: str
    filename: str
    page: Optional[int] = None
    score: float
    snippet: str


class DocumentRecord(BaseModel):
    """Persisted record representing one indexed document in the manifest."""

    doc_id: str
    filename: str
    file_type: FileType
    size_bytes: int = Field(ge=0)
    chunk_count: int = Field(ge=0)
    content_hash: str
    uploaded_at: str


class UploadResponse(BaseModel):
    """Response returned by POST /upload."""

    status: Literal["indexed", "replaced", "duplicate_skipped"]
    message: str
    document: DocumentRecord


class DocumentListResponse(BaseModel):
    """Response returned by GET /documents."""

    total_documents: int = Field(ge=0)
    total_chunks: int = Field(ge=0)
    documents: list[DocumentRecord]


class DeleteResponse(BaseModel):
    """Response returned by DELETE /documents/{doc_id}."""

    doc_id: str
    filename: str
    deleted_chunks: int = Field(ge=0)
    message: str


class AskRequest(BaseModel):
    """Request body for POST /ask."""

    model_config = ConfigDict(str_strip_whitespace=True)

    question: str = Field(min_length=1, max_length=2000)
    top_k: Optional[int] = Field(default=None, ge=1, le=20)
    mode: RetrievalMode = "hybrid"

    @field_validator("question")
    @classmethod
    def reject_blank_question(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Question must not be empty or whitespace.")
        return value.strip()


class AskResponse(BaseModel):
    """Response body for POST /ask."""

    answer: str
    found: bool
    citations: list[Citation] = Field(default_factory=list)
    mode: RetrievalMode
    latency_ms: float = Field(ge=0.0)
    model: str
    provider: str
    retrieved_count: int = Field(ge=0)


class HealthResponse(BaseModel):
    """Response body for GET /health."""

    status: Literal["ok"]
    app_name: str
    llm_provider: str
    llm_model: str
    total_documents: int = Field(ge=0)
    total_chunks: int = Field(ge=0)
    chroma_bm25_in_sync: bool
