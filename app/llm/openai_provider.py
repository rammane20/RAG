"""OpenAI-compatible LLM provider reading model and credentials from Settings."""

from __future__ import annotations

from app.config import Settings
from app.llm.base import LLMProvider, LLMProviderError
from app.logging_config import get_logger

logger = get_logger("llm.openai_provider")


class OpenAIProvider(LLMProvider):
    """Calls OpenAI or any OpenAI-compatible endpoint (Groq, Ollama /v1, Gemini compat)."""

    provider_name = "openai"

    def __init__(self, settings: Settings) -> None:
        self.model_name = settings.llm_model
        self.temperature = settings.llm_temperature
        self.max_tokens = settings.llm_max_tokens
        self.timeout = settings.llm_timeout_seconds
        self.base_url = settings.llm_base_url.strip() or None

        api_key = settings.llm_api_key.strip()
        if not api_key and not self.base_url:
            raise LLMProviderError(
                "LLM_API_KEY is missing in `.env`. Set LLM_API_KEY for OpenAI, "
                "set LLM_BASE_URL for a local server (e.g. Ollama), or switch LLM_PROVIDER=mock.",
                status_code=500,
            )

        try:
            from openai import OpenAI
        except ImportError as exc:
            raise LLMProviderError(
                "The `openai` package is not installed. Run `pip install -r requirements.txt`.",
                status_code=500,
            ) from exc

        # Local OpenAI-compatible endpoints (e.g. Ollama) often ignore the key string
        self._client = OpenAI(
            api_key=api_key or "local-no-key",
            base_url=self.base_url,
            timeout=self.timeout,
        )
        logger.info(
            "Initialized OpenAI-compatible provider (model='%s', custom_base_url=%s).",
            self.model_name,
            bool(self.base_url),
        )

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        from openai import (
            APIConnectionError,
            APIStatusError,
            APITimeoutError,
            AuthenticationError,
            RateLimitError,
        )

        try:
            response = self._client.chat.completions.create(
                model=self.model_name,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            )
        except AuthenticationError as exc:
            logger.error("LLM authentication failed for model '%s'.", self.model_name)
            raise LLMProviderError(
                "Authentication failed with the LLM provider. Verify LLM_API_KEY in `.env`.",
                status_code=401,
            ) from exc
        except RateLimitError as exc:
            logger.warning("LLM rate limit reached for model '%s'.", self.model_name)
            raise LLMProviderError(
                "The LLM provider rate limit was exceeded. Please wait a moment and try again.",
                status_code=429,
            ) from exc
        except APITimeoutError as exc:
            logger.warning("LLM request timed out after %.1fs.", self.timeout)
            raise LLMProviderError(
                f"The LLM provider timed out after {self.timeout:.0f}s. Please try again.",
                status_code=504,
            ) from exc
        except APIConnectionError as exc:
            logger.error("Could not connect to LLM provider: %s", exc)
            raise LLMProviderError(
                "Could not connect to the LLM provider. Check your network or LLM_BASE_URL.",
                status_code=502,
            ) from exc
        except APIStatusError as exc:
            logger.error("LLM API returned HTTP %s.", exc.status_code)
            raise LLMProviderError(
                f"The LLM provider returned an error (HTTP {exc.status_code}).",
                status_code=502,
            ) from exc

        content = response.choices[0].message.content if response.choices else None
        if not content or not content.strip():
            raise LLMProviderError(
                "The LLM provider returned an empty response.",
                status_code=502,
            )
        return content.strip()
