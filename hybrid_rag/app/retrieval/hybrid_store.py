"""Coordinates ChromaDB, BM25, and the document manifest to stay strictly in sync."""

from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from app.logging_config import get_logger
from app.retrieval.bm25_store import BM25Store, _atomic_write_json
from app.retrieval.vector_store import ChromaVectorStore
from app.schemas import DocumentChunk, DocumentRecord, RetrievedChunk

logger = get_logger("retrieval.hybrid_store")

IndexStatus = Literal["indexed", "replaced", "duplicate_skipped"]


class HybridStore:
    """Thread-safe facade keeping ChromaDB, BM25, and manifest.json synchronized."""

    def __init__(
        self,
        vector_store: ChromaVectorStore,
        bm25_store: BM25Store,
        manifest_path: Path,
        uploads_dir: Path | None = None,
    ) -> None:
        self._lock = threading.RLock()
        self.vector_store = vector_store
        self.bm25_store = bm25_store
        self.manifest_path = Path(manifest_path)
        self.uploads_dir = Path(uploads_dir) if uploads_dir else None
        self._manifest: dict[str, DocumentRecord] = {}

        self._load_manifest()
        self.sync_if_needed()

    def _load_manifest(self) -> None:
        if not self.manifest_path.exists():
            self._manifest = {}
            return
        try:
            raw = json.loads(self.manifest_path.read_text(encoding="utf-8"))
            self._manifest = {
                doc_id: DocumentRecord.model_validate(record)
                for doc_id, record in raw.items()
            }
        except Exception as exc:
            logger.warning(
                "Failed loading manifest at '%s' (%s); resetting for reconciliation.",
                self.manifest_path,
                exc,
            )
            self._manifest = {}

    def _save_manifest(self) -> None:
        payload = {
            doc_id: record.model_dump(mode="json")
            for doc_id, record in sorted(self._manifest.items())
        }
        _atomic_write_json(self.manifest_path, payload)

    def _rebuild_manifest_from_chunks(self, chunks: list[DocumentChunk]) -> None:
        grouped: dict[str, list[DocumentChunk]] = {}
        for chunk in chunks:
            grouped.setdefault(chunk.metadata.doc_id, []).append(chunk)

        rebuilt: dict[str, DocumentRecord] = {}
        for doc_id, doc_chunks in grouped.items():
            existing = self._manifest.get(doc_id)
            sample = doc_chunks[0].metadata
            rebuilt[doc_id] = DocumentRecord(
                doc_id=doc_id,
                filename=sample.filename,
                file_type=sample.file_type,
                size_bytes=existing.size_bytes if existing else 0,
                chunk_count=len(doc_chunks),
                content_hash=sample.content_hash,
                uploaded_at=(
                    existing.uploaded_at
                    if existing
                    else datetime.now(timezone.utc).isoformat()
                ),
            )
        self._manifest = rebuilt
        self._save_manifest()
        logger.info("Reconciled manifest with %d document(s) from ChromaDB.", len(rebuilt))

    def is_in_sync(self) -> bool:
        """Check whether ChromaDB and BM25 contain the exact same chunk IDs."""
        with self._lock:
            return self.vector_store.get_all_chunk_ids() == self.bm25_store.get_all_chunk_ids()

    def sync_if_needed(self) -> bool:
        """Rebuild BM25 (and manifest if needed) from ChromaDB when out of sync.

        Returns True if a repair rebuild occurred.
        """
        with self._lock:
            chroma_ids = self.vector_store.get_all_chunk_ids()
            bm25_ids = self.bm25_store.get_all_chunk_ids()
            manifest_total = sum(rec.chunk_count for rec in self._manifest.values())

            if chroma_ids == bm25_ids and manifest_total == len(chroma_ids):
                return False

            logger.warning(
                "Store drift detected (chroma=%d, bm25=%d, manifest=%d). Rebuilding from ChromaDB.",
                len(chroma_ids),
                len(bm25_ids),
                manifest_total,
            )
            canonical_chunks = self.vector_store.get_all_chunks()
            self.bm25_store.replace_all(canonical_chunks)
            if manifest_total != len(chroma_ids) or set(self._manifest) != {
                c.metadata.doc_id for c in canonical_chunks
            }:
                self._rebuild_manifest_from_chunks(canonical_chunks)
            return True

    def index_document(
        self,
        record: DocumentRecord,
        chunks: list[DocumentChunk],
        raw_bytes: bytes | None = None,
    ) -> tuple[IndexStatus, DocumentRecord]:
        """Index or replace a document without creating duplicates in either store."""
        with self._lock:
            # 1. Same filename and identical content -> skip cleanly
            existing_by_id = self._manifest.get(record.doc_id)
            if existing_by_id and existing_by_id.content_hash == record.content_hash:
                logger.info(
                    "Skipping duplicate upload '%s' (doc_id=%s, hash=%s...)",
                    record.filename,
                    record.doc_id,
                    record.content_hash[:12],
                )
                return "duplicate_skipped", existing_by_id

            # 2. Identical content already indexed under another filename -> skip cleanly
            for existing in self._manifest.values():
                if existing.content_hash == record.content_hash:
                    logger.info(
                        "Skipping duplicate content '%s' (already indexed as '%s').",
                        record.filename,
                        existing.filename,
                    )
                    return "duplicate_skipped", existing

            is_replacement = existing_by_id is not None

            # 3. Write to ChromaDB first (canonical store), removing old chunks on replace
            if is_replacement:
                self.vector_store.delete_by_doc_id(record.doc_id)
            self.vector_store.upsert_chunks(chunks)

            # 4. Sync BM25 + manifest; if anything fails, resync BM25 from ChromaDB
            try:
                if is_replacement:
                    self.bm25_store.delete_by_doc_id(record.doc_id)
                self.bm25_store.upsert_chunks(chunks)
                self._manifest[record.doc_id] = record
                self._save_manifest()
            except Exception:
                logger.exception(
                    "Failed syncing BM25/manifest for doc_id=%s; resyncing from ChromaDB.",
                    record.doc_id,
                )
                self.bm25_store.replace_all(self.vector_store.get_all_chunks())
                raise

            # 5. Optionally persist the uploaded raw bytes on disk
            if raw_bytes is not None and self.uploads_dir is not None:
                self.uploads_dir.mkdir(parents=True, exist_ok=True)
                ext = Path(record.filename).suffix.lower()
                (self.uploads_dir / f"{record.doc_id}{ext}").write_bytes(raw_bytes)

            status: IndexStatus = "replaced" if is_replacement else "indexed"
            logger.info(
                "Document '%s' %s (doc_id=%s, chunks=%d).",
                record.filename,
                status,
                record.doc_id,
                len(chunks),
            )
            return status, record

    def list_documents(self) -> list[DocumentRecord]:
        with self._lock:
            return sorted(self._manifest.values(), key=lambda r: r.uploaded_at, reverse=True)

    def get_document(self, doc_id: str) -> DocumentRecord | None:
        with self._lock:
            return self._manifest.get(doc_id)

    def delete_document(self, doc_id: str) -> tuple[DocumentRecord, int] | None:
        with self._lock:
            record = self._manifest.get(doc_id)
            if record is None:
                return None

            deleted_vec = self.vector_store.delete_by_doc_id(doc_id)
            deleted_bm25 = self.bm25_store.delete_by_doc_id(doc_id)
            self._manifest.pop(doc_id, None)
            self._save_manifest()

            if self.uploads_dir is not None:
                ext = Path(record.filename).suffix.lower()
                raw_file = self.uploads_dir / f"{doc_id}{ext}"
                if raw_file.exists():
                    raw_file.unlink()

            if deleted_vec != deleted_bm25:
                logger.warning(
                    "Delete count mismatch for doc_id=%s (chroma=%d, bm25=%d); resyncing.",
                    doc_id,
                    deleted_vec,
                    deleted_bm25,
                )
                self.bm25_store.replace_all(self.vector_store.get_all_chunks())

            logger.info(
                "Deleted document '%s' (doc_id=%s, chunks=%d).",
                record.filename,
                doc_id,
                deleted_vec,
            )
            return record, deleted_vec

    def total_chunks(self) -> int:
        with self._lock:
            return self.vector_store.count()

    def search_vector(self, query: str, top_k: int) -> list[RetrievedChunk]:
        with self._lock:
            return self.vector_store.search(query, top_k=top_k)

    def search_bm25(self, query: str, top_k: int) -> list[RetrievedChunk]:
        with self._lock:
            return self.bm25_store.search(query, top_k=top_k)
