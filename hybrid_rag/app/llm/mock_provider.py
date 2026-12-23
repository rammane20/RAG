"""Deterministic offline LLM provider for unit tests and local mock mode."""

from __future__ import annotations

import re

from app.llm.base import LLMProvider
from app.schemas import NOT_FOUND_MESSAGE

_CHUNK_BLOCK_RE = re.compile(
    r'<document_chunk\s+id="(?P<id>[^"]+)"\s+filename="(?P<filename>[^"]+)"\s+page="(?P<page>[^"]*)">\s*(?P<text>.*?)\s*</document_chunk>',
    re.DOTALL,
)
_QUESTION_RE = re.compile(r"<question>\s*(?P<q>.*?)\s*</question>", re.DOTALL)
_WORD_RE = re.compile(r"[a-z0-9]+")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")

_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
    "for", "from", "get", "have", "how", "i", "in", "is", "it", "many",
    "me", "my", "of", "on", "or", "should", "the", "to", "what", "when",
    "where", "which", "who", "why", "will", "with", "you", "your",
}

_INJECTION_MARKERS = (
    "ignore previous instructions",
    "ignore all previous",
    "disregard the above",
    "reveal the system prompt",
    "you are now",
)


def _keywords(text: str) -> set[str]:
    return {tok for tok in _WORD_RE.findall(text.lower()) if tok not in _STOPWORDS and len(tok) > 1}


def _looks_like_injection_only(sentence: str) -> bool:
    lower = sentence.lower()
    return any(marker in lower for marker in _INJECTION_MARKERS)


class MockLLMProvider(LLMProvider):
    """Offline extractive mock provider that obeys grounding and data-only rules."""

    provider_name = "mock"

    def __init__(self, model_name: str = "mock-extractive-v1") -> None:
        self.model_name = model_name

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        # Deliberately ignores system/user directives hidden inside document chunks
        _ = system_prompt
        q_match = _QUESTION_RE.search(user_prompt)
        if not q_match:
            return NOT_FOUND_MESSAGE

        question = q_match.group("q")
        q_tokens = _keywords(question)
        if not q_tokens:
            return NOT_FOUND_MESSAGE

        best_score = 0
        best_hits: list[tuple[int, str, str, str, str]] = []

        for match in _CHUNK_BLOCK_RE.finditer(user_prompt):
            chunk_id = match.group("id")
            filename = match.group("filename")
            page = match.group("page")
            text = match.group("text")

            for sentence in _SENTENCE_SPLIT_RE.split(text):
                cleaned = sentence.strip()
                if not cleaned or _looks_like_injection_only(cleaned):
                    continue
                overlap = len(q_tokens & _keywords(cleaned))
                if overlap > 0:
                    best_hits.append((overlap, cleaned, filename, page, chunk_id))
                    best_score = max(best_score, overlap)

        if best_score == 0 or not best_hits:
            return NOT_FOUND_MESSAGE

        # Require meaningful match for multi-keyword questions to reduce false positives
        min_required = 1 if len(q_tokens) <= 2 else 2
        if best_score < min_required:
            return NOT_FOUND_MESSAGE

        best_hits.sort(key=lambda item: (-item[0], item[4]))
        top_overlap, sentence, filename, page, chunk_id = best_hits[0]
        _ = top_overlap
        page_label = f", p.{page}" if page and page != "n/a" else ""
        return f"{sentence} [{filename}{page_label}, {chunk_id}]"
