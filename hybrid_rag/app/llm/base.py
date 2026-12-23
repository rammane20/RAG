"""Abstract base class and error type for LLM providers."""

from __future__ import annotations

from abc import ABC, abstractmethod


class LLMProviderError(Exception):
    """Raised when an LLM provider cannot generate a response cleanly."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class LLMProvider(ABC):
    """Common interface implemented by MockLLMProvider and real providers."""

    provider_name: str
    model_name: str

    @abstractmethod
    def generate(self, system_prompt: str, user_prompt: str) -> str:
        """Return a text completion given system and user prompts."""
        raise NotImplementedError
