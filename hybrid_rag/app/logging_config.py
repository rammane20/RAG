"""Structured logging setup for the Hybrid RAG assistant."""

from __future__ import annotations

import logging
import sys

LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

NOISY_LOGGERS = (
    "httpx",
    "httpcore",
    "urllib3",
    "chromadb.telemetry",
    "sentence_transformers",
)


def configure_logging(level: str = "INFO") -> logging.Logger:
    """Configure application logging once and return the root app logger."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    root_logger = logging.getLogger()

    if not any(getattr(h, "_hybrid_rag_handler", False) for h in root_logger.handlers):
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter(fmt=LOG_FORMAT, datefmt=DATE_FORMAT))
        handler._hybrid_rag_handler = True  # type: ignore[attr-defined]
        root_logger.addHandler(handler)

    root_logger.setLevel(numeric_level)

    for logger_name in NOISY_LOGGERS:
        logging.getLogger(logger_name).setLevel(logging.WARNING)

    app_logger = logging.getLogger("hybrid_rag")
    app_logger.setLevel(numeric_level)
    return app_logger


def get_logger(name: str) -> logging.Logger:
    """Return a child logger scoped under the `hybrid_rag` namespace."""
    return logging.getLogger(f"hybrid_rag.{name}")
