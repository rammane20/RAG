"""Reciprocal Rank Fusion (RRF) and unified retrieval entry point."""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.logging_config import get_logger
from app.schemas import RetrievalMode, RetrievedChunk

if TYPE_CHECKING:
    from app.retrieval.hybrid_store import HybridStore

logger = get_logger("retrieval.rrf")


def reciprocal_rank_fusion(
    bm25_hits: list[RetrievedChunk],
    vector_hits: list[RetrievedChunk],
    k: int = 60,
    top_k: int = 5,
) -> list[RetrievedChunk]:
    """Fuse ranked BM25 and vector results using Reciprocal Rank Fusion.

    Formula: score(d) = sum(1 / (k + rank_i(d))) using 1-indexed ranks.
    """
    if k < 1:
        raise ValueError(f"RRF constant k must be >= 1, got {k}.")
    if top_k <= 0 or (not bm25_hits and not vector_hits):
        return []

    scores: dict[str, float] = {}
    chunks_by_id: dict[str, RetrievedChunk] = {}
    bm25_ranks: dict[str, int] = {}
    vector_ranks: dict[str, int] = {}

    for rank, hit in enumerate(bm25_hits, start=1):
        cid = hit.chunk_id
        # Keep the first (best) rank if a caller ever passes duplicate IDs
        if cid in bm25_ranks:
            continue
        bm25_ranks[cid] = rank
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (k + rank)
        chunks_by_id.setdefault(cid, hit)

    for rank, hit in enumerate(vector_hits, start=1):
        cid = hit.chunk_id
        if cid in vector_ranks:
            continue
        vector_ranks[cid] = rank
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (k + rank)
        chunks_by_id.setdefault(cid, hit)

    def _sort_key(cid: str) -> tuple[float, int, str]:
        best_rank = min(
            bm25_ranks.get(cid, 10**9),
            vector_ranks.get(cid, 10**9),
        )
        return (-scores[cid], best_rank, cid)

    ranked_ids = sorted(scores.keys(), key=_sort_key)[:top_k]

    fused: list[RetrievedChunk] = []
    for cid in ranked_ids:
        base = chunks_by_id[cid]
        fused.append(
            RetrievedChunk(
                chunk_id=base.chunk_id,
                text=base.text,
                metadata=base.metadata,
                score=scores[cid],
                source="hybrid",
                bm25_rank=bm25_ranks.get(cid),
                vector_rank=vector_ranks.get(cid),
            )
        )
    return fused


def retrieve(
    store: "HybridStore",
    query: str,
    mode: RetrievalMode = "hybrid",
    top_k_bm25: int = 10,
    top_k_vector: int = 10,
    top_k_final: int = 5,
    rrf_k: int = 60,
) -> list[RetrievedChunk]:
    """Run BM25-only, vector-only, or RRF hybrid retrieval against HybridStore."""
    if not query.strip() or top_k_final <= 0:
        return []

    if mode == "bm25":
        return store.search_bm25(query, top_k=top_k_final)

    if mode == "vector":
        return store.search_vector(query, top_k=top_k_final)

    if mode == "hybrid":
        bm25_hits = store.search_bm25(query, top_k=top_k_bm25)
        vector_hits = store.search_vector(query, top_k=top_k_vector)
        fused = reciprocal_rank_fusion(
            bm25_hits=bm25_hits,
            vector_hits=vector_hits,
            k=rrf_k,
            top_k=top_k_final,
        )
        logger.debug(
            "Hybrid retrieval for query='%s...': bm25=%d, vector=%d -> fused=%d",
            query[:40],
            len(bm25_hits),
            len(vector_hits),
            len(fused),
        )
        return fused

    raise ValueError(f"Unsupported retrieval mode '{mode}'.")
