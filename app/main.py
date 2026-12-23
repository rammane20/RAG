"""FastAPI application exposing upload, list, delete, ask, and health endpoints."""

from __future__ import annotations

from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
import json

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import PROJECT_ROOT, Settings, get_settings
from app.ingestion.chunker import chunk_pages, make_doc_id
from app.ingestion.parsers import parse_document
from app.ingestion.validators import (
    DocumentValidationError,
    compute_content_hash,
    validate_upload,
)
from app.llm.base import LLMProvider, LLMProviderError
from app.llm.factory import create_llm_provider
from app.logging_config import configure_logging, get_logger
from app.rag_service import RAGService
from app.retrieval.bm25_store import BM25Store
from app.retrieval.embeddings import SentenceTransformerEmbedder
from app.retrieval.hybrid_store import HybridStore
from app.retrieval.vector_store import ChromaVectorStore
from app.schemas import (
    AskRequest,
    AskResponse,
    DeleteResponse,
    DocumentListResponse,
    DocumentRecord,
    HealthResponse,
    UploadResponse,
)

logger = get_logger("api")


@dataclass
class AppContainer:
    """Holds initialized runtime dependencies for easy injection in tests."""

    settings: Settings
    store: HybridStore
    llm_provider: LLMProvider
    rag_service: RAGService


def build_default_container(settings: Settings) -> AppContainer:
    """Build production/local dependencies backed by disk storage and .env settings."""
    settings.ensure_data_dirs()
    embedder = SentenceTransformerEmbedder(
        model_name=settings.embedding_model,
        device=settings.embedding_device,
    )
    vector_store = ChromaVectorStore(
        persist_dir=settings.chroma_dir,
        collection_name=settings.chroma_collection_name,
        embedder=embedder,
    )
    bm25_store = BM25Store(index_path=settings.bm25_file)
    hybrid_store = HybridStore(
        vector_store=vector_store,
        bm25_store=bm25_store,
        manifest_path=settings.manifest_file,
        uploads_dir=settings.uploads_dir,
    )
    llm_provider = create_llm_provider(settings)
    rag_service = RAGService(store=hybrid_store, llm_provider=llm_provider, settings=settings)
    return AppContainer(
        settings=settings,
        store=hybrid_store,
        llm_provider=llm_provider,
        rag_service=rag_service,
    )


def create_app(
    container: AppContainer | None = None,
    settings: Settings | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application."""
    boot_settings = container.settings if container else (settings or get_settings())
    configure_logging(boot_settings.log_level)

    @asynccontextmanager
    async def lifespan(fastapi_app: FastAPI):
        if container is not None:
            fastapi_app.state.container = container
        else:
            fastapi_app.state.container = build_default_container(boot_settings)
        logger.info(
            "%s started (provider=%s, model=%s).",
            fastapi_app.state.container.settings.app_name,
            fastapi_app.state.container.llm_provider.provider_name,
            fastapi_app.state.container.llm_provider.model_name,
        )
        yield
        logger.info("%s shutting down.", fastapi_app.state.container.settings.app_name)

    app = FastAPI(
        title=boot_settings.app_name,
        version="1.0.0",
        description="Hybrid RAG AI Assistant (ChromaDB + BM25 + Reciprocal Rank Fusion)",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:8501",
            "http://127.0.0.1:8501",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ],
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    def get_container(request: Request) -> AppContainer:
        return request.app.state.container

    @app.exception_handler(DocumentValidationError)
    async def handle_validation_error(_: Request, exc: DocumentValidationError):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

    @app.exception_handler(LLMProviderError)
    async def handle_llm_error(_: Request, exc: LLMProviderError):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_: Request, exc: Exception):
        logger.exception("Unhandled API error: %s", exc)
        return JSONResponse(
            status_code=500,
            content={"detail": "An internal server error occurred. Please check server logs."},
        )

    @app.get("/health", response_model=HealthResponse, tags=["system"])
    def health(request: Request) -> HealthResponse:
        c = get_container(request)
        docs = c.store.list_documents()
        return HealthResponse(
            status="ok",
            app_name=c.settings.app_name,
            llm_provider=c.llm_provider.provider_name,
            llm_model=c.llm_provider.model_name,
            total_documents=len(docs),
            total_chunks=c.store.total_chunks(),
            chroma_bm25_in_sync=c.store.is_in_sync(),
        )

    @app.post("/upload", response_model=UploadResponse, tags=["documents"])
    async def upload_document(request: Request, file: UploadFile = File(...)):
        c = get_container(request)
        max_bytes = c.settings.max_file_size_bytes

        # Read at most max_bytes + 1 so huge uploads fail cleanly without blowing up RAM
        content = await file.read(max_bytes + 1)
        await file.close()

        safe_name, file_type = validate_upload(
            filename=file.filename or "",
            content=content,
            max_size_bytes=max_bytes,
        )
        pages = parse_document(
            filename=safe_name,
            content=content,
            file_type=file_type,
            min_extracted_chars=c.settings.min_extracted_chars,
            min_avg_chars_per_page=c.settings.min_avg_chars_per_page,
        )

        content_hash = compute_content_hash(content)
        doc_id = make_doc_id(safe_name)
        chunks = chunk_pages(
            pages=pages,
            filename=safe_name,
            file_type=file_type,
            content_hash=content_hash,
            chunk_size=c.settings.chunk_size,
            chunk_overlap=c.settings.chunk_overlap,
            doc_id=doc_id,
        )

        record = DocumentRecord(
            doc_id=doc_id,
            filename=safe_name,
            file_type=file_type,
            size_bytes=len(content),
            chunk_count=len(chunks),
            content_hash=content_hash,
            uploaded_at=datetime.now(timezone.utc).isoformat(),
        )
        status, saved_record = c.store.index_document(record, chunks, raw_bytes=content)

        messages = {
            "indexed": f"Indexed '{saved_record.filename}' ({saved_record.chunk_count} chunks).",
            "replaced": f"Replaced '{saved_record.filename}' with updated version ({saved_record.chunk_count} chunks).",
            "duplicate_skipped": (
                f"Skipped duplicate upload: identical content is already indexed as '{saved_record.filename}'."
            ),
        }
        payload = UploadResponse(
            status=status,
            message=messages[status],
            document=saved_record,
        )
        http_status = 201 if status == "indexed" else 200
        return JSONResponse(status_code=http_status, content=payload.model_dump())

    @app.get("/documents", response_model=DocumentListResponse, tags=["documents"])
    def list_documents(request: Request) -> DocumentListResponse:
        c = get_container(request)
        docs = c.store.list_documents()
        return DocumentListResponse(
            total_documents=len(docs),
            total_chunks=c.store.total_chunks(),
            documents=docs,
        )

    @app.delete("/documents/{doc_id}", response_model=DeleteResponse, tags=["documents"])
    def delete_document(request: Request, doc_id: str) -> DeleteResponse:
        c = get_container(request)
        result = c.store.delete_document(doc_id)
        if result is None:
            raise HTTPException(
                status_code=404,
                detail=f"Document with doc_id '{doc_id}' was not found.",
            )
        record, deleted_chunks = result
        return DeleteResponse(
            doc_id=record.doc_id,
            filename=record.filename,
            deleted_chunks=deleted_chunks,
            message=f"Deleted '{record.filename}' ({deleted_chunks} chunks removed from ChromaDB and BM25).",
        )

    @app.get("/metrics", tags=["system"])
    def evaluation_metrics():
        """Return the latest real measured evaluation report if available."""
        report_candidates = (
            PROJECT_ROOT / "eval" / "last_run_report.json",
            PROJECT_ROOT / "web" / "data" / "eval_report.json",
        )
        for report_path in report_candidates:
            if report_path.exists():
                try:
                    data = json.loads(report_path.read_text(encoding="utf-8"))
                    return {
                        "available": True,
                        "metadata": data.get("metadata", {}),
                        "summary": data.get("summary", {}),
                    }
                except Exception as exc:
                    logger.warning("Failed reading eval report '%s': %s", report_path, exc)
        return {"available": False, "metadata": {}, "summary": {}}

    @app.post("/ask", response_model=AskResponse, tags=["qa"])
    def ask_question(request: Request, body: AskRequest) -> AskResponse:
        c = get_container(request)
        return c.rag_service.ask(
            question=body.question,
            mode=body.mode,
            top_k=body.top_k,
        )

    return app


app = create_app()
