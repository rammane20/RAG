"""Lexical BM25 store with safe JSON persistence and rank_bm25 scoring."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from rank_bm25 import BM25Plus

from app.logging_config import get_logger
from app.schemas import DocumentChunk, RetrievedChunk

logger = get_logger("retrieval.bm25_store")

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    """Lowercase alphanumeric tokenizer shared by indexing and querying."""
    return _TOKEN_RE.findall(text.lower())


def _atomic_write_json(path: Path, payload: object) -> None:
    """Write JSON atomically via temp file + os.replace to prevent torn writes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp_path, path)


class BM25Store:
    """In-memory BM25Plus index backed by a JSON snapshot on disk."""

    def __init__(self, index_path: Path) -> None:
        self.index_path = Path(index_path)
        self._chunks: list[DocumentChunk] = []
        self._chunk_token_sets: list[set[str]] = []
        self._bm25: BM25Plus | None = None
        self.load()

    def _rebuild_index(self) -> None:
        if not self._chunks:
            self._chunk_token_sets = []
            self._bm25 = None
            return
        corpus_tokens = [tokenize(chunk.text) for chunk in self._chunks]
        self._chunk_token_sets = [set(tokens) for tokens in corpus_tokens]
        # BM25Plus avoids zero/negative IDF collapse on tiny (1-2 chunk) corpora
        self._bm25 = BM25Plus(corpus_tokens)

    def load(self) -> None:
        """Load persisted chunks from JSON and rebuild the BM25 model."""
        if not self.index_path.exists():
            self._chunks = []
            self._chunk_token_sets = []
            self._bm25 = None
            logger.info("No BM25 snapshot found at '%s'; starting empty.", self.index_path)
            return

        try:
            raw = json.loads(self.index_path.read_text(encoding="utf-8"))
            self._chunks = [DocumentChunk.model_validate(item) for item in raw]
            self._rebuild_index()
            logger.info(
                "Loaded BM25 index from '%s' (%d chunk(s)).",
                self.index_path,
                len(self._chunks),
            )
        except Exception as exc:
            logger.warning(
                "Failed loading BM25 snapshot at '%s' (%s); resetting empty for resync.",
                self.index_path,
                exc,
            )
            self._chunks = []
            self._chunk_token_sets = []
            self._bm25 = None

    def save(self) -> None:
        """Persist current chunks atomically as UTF-8 JSON (no pickle)."""
        payload = [chunk.model_dump(mode="json") for chunk in self._chunks]
        _atomic_write_json(self.index_path, payload)
        logger.debug("Saved BM25 index (%d chunk(s)) to '%s'.", len(self._chunks), self.index_path)

    def count(self) -> int:
        return len(self._chunks)

    def get_all_chunk_ids(self) -> set[str]:
        return {chunk.chunk_id for chunk in self._chunks}

    def replace_all(self, chunks: list[DocumentChunk]) -> None:
        """Replace the entire BM25 corpus (used for reconciliation with ChromaDB)."""
        self._chunks = sorted(chunks, key=lambda c: (c.metadata.doc_id, c.metadata.chunk_index))
        self._rebuild_index()
        self.save()
        logger.info("Rebuilt BM25 index with %d chunk(s).", len(self._chunks))

    def upsert_chunks(self, chunks: list[DocumentChunk]) -> None:
        if not chunks:
            return
        incoming_ids = {c.chunk_id for c in chunks}
        kept = [c for c in self._chunks if c.chunk_id not in incoming_ids]
        self._chunks = sorted(
            kept + chunks,
            key=lambda c: (c.metadata.doc_id, c.metadata.chunk_index),
        )
        self._rebuild_index()
        self.save()
        logger.info("Upserted %d chunk(s) into BM25 index.", len(chunks))

    def delete_by_doc_id(self, doc_id: str) -> int:
        before = len(self._chunks)
        self._chunks = [c for c in self._chunks if c.metadata.doc_id != doc_id]
        deleted = before - len(self._chunks)
        if deleted > 0:
            self._rebuild_index()
            self.save()
            logger.info("Deleted %d chunk(s) for doc_id=%s from BM25 index.", deleted, doc_id)
        return deleted

    def search(self, query: str, top_k: int = 10) -> list[RetrievedChunk]:
        if self._bm25 is None or not self._chunks or top_k <= 0:
            return []

        query_tokens = tokenize(query)
        if not query_tokens:
            return []

        query_token_set = set(query_tokens)
        scores = self._bm25.get_scores(query_tokens)
        # Require at least one matching token (BM25Plus adds a constant delta baseline)
        scored_items = [
            (float(score), chunk)
            for score, chunk, token_set in zip(scores, self._chunks, self._chunk_token_sets)
            if token_set.intersection(query_token_set) and float(score) > 0.0
        ]
        # Deterministic ordering on score ties
        scored_items.sort(key=lambda item: (-item[0], item[1].chunk_id))

        hits: list[RetrievedChunk] = []
        for rank, (score, chunk) in enumerate(scored_items[:top_k], start=1):
            hits.append(
                RetrievedChunk(
                    chunk_id=chunk.chunk_id,
                    text=chunk.text,
                    metadata=chunk.metadata,
                    score=score,
                    source="bm25",
                    bm25_rank=rank,
                )
            )
        return hits
