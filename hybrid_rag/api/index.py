"""Vercel Python Function entrypoint exposing the FastAPI backend under `/api`.

Important Vercel runtime constraints:
- Python runtime supports 3.12 / 3.13 / 3.14 (not 3.11).
- Filesystem outside `/tmp` is read-only and ephemeral across cold starts.
  For durable cloud storage on Vercel, swap the store adapter to a Vercel Marketplace
  database (e.g., Neon Postgres with pgvector) + Vercel Blob.
- Request/response bodies are capped at 4.5 MB, so max_file_size_mb defaults to 4.0 here.
- If the Python dependency bundle exceeds 500 MB (e.g., torch + sentence-transformers),
  enable the large-functions beta via `VERCEL_SUPPORT_LARGE_FUNCTIONS=1` in Project Settings.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import Settings
from app.main import AppContainer, create_app


def build_vercel_settings() -> Settings:
    """Configure Settings safely for Vercel's ephemeral `/tmp` filesystem and 4.5 MB cap."""
    is_vercel = os.getenv("VERCEL") == "1"
    data_root = Path("/tmp/hybrid_rag_data") if is_vercel else (ROOT_DIR / "data")
    overrides: dict[str, object] = {
        "max_file_size_mb": min(float(os.getenv("MAX_FILE_SIZE_MB", "4.0")), 4.0),
    }
    if is_vercel:
        overrides.update(
            {
                "chroma_persist_dir": str(data_root / "chroma_db"),
                "bm25_index_path": str(data_root / "bm25_index" / "index.json"),
                "manifest_path": str(data_root / "manifest.json"),
                "upload_dir": str(data_root / "uploads"),
            }
        )
    return Settings(**overrides)  # type: ignore[arg-type]


def create_vercel_app(container: AppContainer | None = None) -> FastAPI:
    """Mount the FastAPI app at `/api` with Vercel-safe `/tmp` settings."""
    if container is None:
        settings = build_vercel_settings()
        inner = create_app(settings=settings)
    else:
        inner = create_app(container=container)

    # Forward outer lifespan to the mounted sub-app so Starlette initializes state.container
    @asynccontextmanager
    async def outer_lifespan(_: FastAPI):
        async with inner.router.lifespan_context(inner):
            yield

    # Mounting handles the full `/api/...` path forwarded by Vercel rewrites
    # while still keeping local `uvicorn app.main:app` clean at root `/`.
    outer = FastAPI(title="FantaCo Hybrid RAG API Wrapper", lifespan=outer_lifespan)
    outer.mount("/api", inner)
    return outer


app = create_vercel_app()
