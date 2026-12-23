"""Embedding provider interface and sentence-transformers implementation."""

from __future__ import annotations

from typing import Protocol

from app.logging_config import get_logger

logger = get_logger("retrieval.embeddings")


class EmbeddingProvider(Protocol):
    """Minimal interface so tests can swap in fast deterministic embeddings."""

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        ...

    def embed_query(self, query: str) -> list[float]:
        ...


def resolve_device(preferred: str = "auto") -> str:
    """Resolve 'auto' to 'cuda' if PyTorch detects a GPU, otherwise 'cpu'."""
    normalized = preferred.strip().lower()
    if normalized in {"cpu", "cuda"}:
        return normalized

    try:
        import torch

        if torch.cuda.is_available():
            return "cuda"
    except Exception:
        pass
    return "cpu"


class SentenceTransformerEmbedder:
    """Lazy-loading wrapper around `sentence-transformers` (all-MiniLM-L6-v2)."""

    def __init__(
        self,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
        device: str = "auto",
    ) -> None:
        self.model_name = model_name
        self.preferred_device = device
        self._model = None
        self._resolved_device: str | None = None

    def _load_model(self):
        if self._model is not None:
            return self._model

        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise RuntimeError(
                "sentence-transformers is not installed. "
                "Run `pip install -r requirements.txt` inside your virtual environment."
            ) from exc

        self._resolved_device = resolve_device(self.preferred_device)
        logger.info(
            "Loading embedding model '%s' on device='%s'...",
            self.model_name,
            self._resolved_device,
        )
        self._model = SentenceTransformer(self.model_name, device=self._resolved_device)
        logger.info("Embedding model '%s' ready.", self.model_name)
        return self._model

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        model = self._load_model()
        vectors = model.encode(
            texts,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return vectors.tolist()

    def embed_query(self, query: str) -> list[float]:
        return self.embed_texts([query])[0]
