"""Factory that selects the configured LLM provider from Settings."""

from __future__ import annotations

from app.config import Settings
from app.llm.base import LLMProvider
from app.llm.mock_provider import MockLLMProvider
from app.llm.openai_provider import OpenAIProvider


def create_llm_provider(settings: Settings) -> LLMProvider:
    """Create the active LLM provider defined by `LLM_PROVIDER` in `.env`."""
    provider = settings.llm_provider.strip().lower()
    if provider == "mock":
        return MockLLMProvider(model_name=settings.llm_model or "mock-extractive-v1")
    if provider == "openai":
        return OpenAIProvider(settings)
    raise ValueError(f"Unsupported LLM_PROVIDER '{settings.llm_provider}'.")
