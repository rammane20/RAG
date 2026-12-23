"""Persistent ChromaDB vector store with metadata round-tripping."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.logging_config import get_logger
from app.retrieval.embeddings import EmbeddingProvider
from app.schemas import ChunkMetadata, DocumentChunk, RetrievedChunk

logger = get_logger("retrieval.vector_store")

_NO_PAGE_SENTINEL = -1  # ChromaDB metadata values cannot be None


def _metadata_to_chroma(meta: ChunkMetadata) -> dict[str, str | int | float | bool]:
    return {
        "doc_id": meta.doc_id,
        "filename": meta.filename,
        "file_type": meta.file_type,
        "page": meta.page if meta.page is not None else _NO_PAGE_SENTINEL,
        "chunk_index": meta.chunk_index,
        "chunk_id": meta.chunk_id,
        "content_hash": meta.content_hash,
    }


def _chroma_to_metadata(raw: dict[str, Any]) -> ChunkMetadata:
    raw_page = int(raw.get("page", _NO_PAGE_SENTINEL))
    page = None if raw_page == _NO_PAGE_SENTINEL else raw_page
    return ChunkMetadata(
        doc_id=str(raw["doc_id"]),
        filename=str(raw["filename"]),
        file_type=raw["file_type"],
        page=page,
        chunk_index=int(raw["chunk_index"]),
        chunk_id=str(raw["chunk_id"]),
        content_hash=str(raw["content_hash"]),
    )


class ChromaVectorStore:
    """Disk-persisted ChromaDB collection using cosine similarity."""

    def __init__(
        self,
        persist_dir: Path,
        collection_name: str,
        embedder: EmbeddingProvider,
    ) -> None:
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.collection_name = collection_name
        self.embedder = embedder

        self._client = chromadb.PersistentClient(
            path=str(self.persist_dir),
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._collection = self._client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )
        logger.info(
            "Initialized ChromaDB collection '%s' at '%s' (%d chunk(s))",
            self.collection_name,
            self.persist_dir,
            self._collection.count(),
        )

    def count(self) -> int:
        return int(self._collection.count())

    def upsert_chunks(self, chunks: list[DocumentChunk]) -> None:
        if not chunks:
            return
        ids = [chunk.chunk_id for chunk in chunks]
        texts = [chunk.text for chunk in chunks]
        metadatas = [_metadata_to_chroma(chunk.metadata) for chunk in chunks]
        embeddings = self.embedder.embed_texts(texts)

        self._collection.upsert(
            ids=ids,
            documents=texts,
            metadatas=metadatas,
            embeddings=embeddings,
        )
        logger.info("Upserted %d chunk(s) into ChromaDB.", len(chunks))

    def delete_by_doc_id(self, doc_id: str) -> int:
        existing = self._collection.get(where={"doc_id": doc_id}, include=[])
        ids = existing.get("ids") or []
        if not ids:
            return 0
        self._collection.delete(ids=ids)
        logger.info("Deleted %d chunk(s) for doc_id=%s from ChromaDB.", len(ids), doc_id)
        return len(ids)

    def get_all_chunk_ids(self) -> set[str]:
        existing = self._collection.get(include=[])
        return set(existing.get("ids") or [])

    def get_all_chunks(self) -> list[DocumentChunk]:
        existing = self._collection.get(include=["documents", "metadatas"])
        ids = existing.get("ids") or []
        docs = existing.get("documents") or []
        metas = existing.get("metadatas") or []

        chunks: list[DocumentChunk] = []
        for chunk_id, text, raw_meta in zip(ids, docs, metas):
            if text is None or raw_meta is None:
                continue
            chunks.append(
                DocumentChunk(
                    chunk_id=chunk_id,
                    text=text,
                    metadata=_chroma_to_metadata(raw_meta),
                )
            )
        chunks.sort(key=lambda c: (c.metadata.doc_id, c.metadata.chunk_index))
        return chunks

    def search(self, query: str, top_k: int = 10) -> list[RetrievedChunk]:
        total = self.count()
        if total == 0 or top_k <= 0 or not query.strip():
            return []

        n_results = min(top_k, total)
        query_embedding = self.embedder.embed_query(query)
        result = self._collection.query(
            query_embeddings=[query_embedding],
            n_results=n_results,
            include=["documents", "metadatas", "distances"],
        )

        ids = (result.get("ids") or [[]])[0]
        docs = (result.get("documents") or [[]])[0]
        metas = (result.get("metadatas") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]

        hits: list[RetrievedChunk] = []
        for rank, (chunk_id, text, raw_meta, distance) in enumerate(
            zip(ids, docs, metas, distances), start=1
        ):
            if text is None or raw_meta is None:
                continue
            # Cosine distance is in [0, 2]; convert to similarity in [-1, 1]
            similarity = 1.0 - float(distance)
            hits.append(
                RetrievedChunk(
                    chunk_id=chunk_id,
                    text=text,
                    metadata=_chroma_to_metadata(raw_meta),
                    score=similarity,
                    source="vector",
                    vector_rank=rank,
                )
            )
        return hits
