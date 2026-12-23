"""Core RAG orchestration service combining retrieval, grounding, and LLM calls."""

from __future__ import annotations

import time

from app.config import Settings
from app.llm.base import LLMProvider
from app.logging_config import get_logger
from app.prompts import (
    SYSTEM_PROMPT,
    build_user_prompt,
    format_citations,
    is_not_found_answer,
)
from app.retrieval.hybrid_store import HybridStore
from app.retrieval.rrf import retrieve
from app.schemas import NOT_FOUND_MESSAGE, AskResponse, RetrievalMode

logger = get_logger("rag_service")


class RAGService:
    """Runs hybrid retrieval, enforces grounding and data-only prompts, and measures latency."""

    def __init__(
        self,
        store: HybridStore,
        llm_provider: LLMProvider,
        settings: Settings,
    ) -> None:
        self.store = store
        self.llm = llm_provider
        self.settings = settings

    def ask(
        self,
        question: str,
        mode: RetrievalMode = "hybrid",
        top_k: int | None = None,
    ) -> AskResponse:
        start = time.perf_counter()
        effective_top_k = top_k or self.settings.top_k_final

        chunks = retrieve(
            store=self.store,
            query=question,
            mode=mode,
            top_k_bm25=self.settings.top_k_bm25,
            top_k_vector=self.settings.top_k_vector,
            top_k_final=effective_top_k,
            rrf_k=self.settings.rrf_k,
        )

        # Skip LLM entirely when no relevant chunks pass retrieval/threshold
        if not chunks or chunks[0].score < self.settings.min_relevance_score:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            logger.info(
                "Question returned NOT_FOUND (mode=%s, retrieved=%d, latency=%.1fms)",
                mode,
                len(chunks),
                elapsed_ms,
            )
            return AskResponse(
                answer=NOT_FOUND_MESSAGE,
                found=False,
                citations=[],
                mode=mode,
                latency_ms=round(elapsed_ms, 2),
                model=self.llm.model_name,
                provider=self.llm.provider_name,
                retrieved_count=len(chunks),
            )

        user_prompt = build_user_prompt(question=question, chunks=chunks)
        raw_answer = self.llm.generate(system_prompt=SYSTEM_PROMPT, user_prompt=user_prompt).strip()
        elapsed_ms = (time.perf_counter() - start) * 1000.0

        not_found = is_not_found_answer(raw_answer)
        final_answer = NOT_FOUND_MESSAGE if not_found else raw_answer
        citations = [] if not_found else format_citations(chunks)

        logger.info(
            "Answered question (mode=%s, found=%s, retrieved=%d, provider=%s, model=%s, latency=%.1fms)",
            mode,
            not not_found,
            len(chunks),
            self.llm.provider_name,
            self.llm.model_name,
            elapsed_ms,
        )

        return AskResponse(
            answer=final_answer,
            found=not not_found,
            citations=citations,
            mode=mode,
            latency_ms=round(elapsed_ms, 2),
            model=self.llm.model_name,
            provider=self.llm.provider_name,
            retrieved_count=len(chunks),
        )
