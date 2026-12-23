"""Validate the 30-question evaluation dataset and metric math."""

from __future__ import annotations

import json
from pathlib import Path

from app.config import PROJECT_ROOT
from app.ingestion.chunker import chunk_pages, make_doc_id
from app.ingestion.parsers import parse_document
from app.ingestion.validators import compute_content_hash
from eval.evaluate import (
    DEFAULT_EVAL_DOCS,
    compute_hit_at_k,
    compute_reciprocal_rank,
)

QUESTIONS_PATH = PROJECT_ROOT / "eval" / "questions.json"


def test_questions_file_has_30_valid_entries() -> None:
    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    assert len(questions) == 30

    ids = [q["id"] for q in questions]
    assert len(ids) == len(set(ids))

    answerable = [q for q in questions if q["answerable"]]
    unanswerable = [q for q in questions if not q["answerable"]]
    assert len(answerable) == 24
    assert len(unanswerable) == 6
    assert all(len(q["expected_chunk_ids"]) >= 1 for q in answerable)
    assert all(q["expected_chunk_ids"] == [] for q in unanswerable)


def test_every_expected_chunk_id_exists_in_real_corpus() -> None:
    all_chunk_ids: set[str] = set()
    for path in DEFAULT_EVAL_DOCS:
        assert path.exists(), f"Missing eval PDF: {path}"
        raw = path.read_bytes()
        pages = parse_document(path.name, raw, "pdf")
        chunks = chunk_pages(
            pages=pages,
            filename=path.name,
            file_type="pdf",
            content_hash=compute_content_hash(raw),
            chunk_size=800,
            chunk_overlap=150,
            doc_id=make_doc_id(path.name),
        )
        all_chunk_ids.update(c.chunk_id for c in chunks)

    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    for q in questions:
        for cid in q["expected_chunk_ids"]:
            assert cid in all_chunk_ids, f"{q['id']} references unknown chunk_id {cid}"


def test_metric_functions_return_exact_values() -> None:
    assert compute_hit_at_k(["a", "b", "c"], ["c"], k=5) == 1.0
    assert compute_hit_at_k(["a", "b", "c", "d", "e", "f"], ["f"], k=5) == 0.0
    assert compute_reciprocal_rank(["a", "b", "c"], ["b", "c"], k=5) == 0.5
    assert compute_reciprocal_rank(["a", "b"], ["z"], k=5) == 0.0
