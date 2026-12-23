"""Benchmark BM25 vs Vector vs Hybrid (RRF) on the 30-question evaluation set.

Computes REAL measured Hit Rate@5, MRR@5, unanswerable refusal rate, and latency.
Run from `hybrid_rag/`:
    python -m eval.evaluate --mode all --embedder real
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Allow running directly as `python eval/evaluate.py`
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import PROJECT_ROOT, Settings, get_settings
from app.ingestion.chunker import chunk_pages, make_doc_id
from app.ingestion.parsers import parse_document
from app.ingestion.validators import compute_content_hash
from app.llm.factory import create_llm_provider
from app.logging_config import configure_logging
from app.rag_service import RAGService
from app.retrieval.bm25_store import BM25Store
from app.retrieval.embeddings import SentenceTransformerEmbedder
from app.retrieval.hybrid_store import HybridStore
from app.retrieval.rrf import retrieve
from app.retrieval.vector_store import ChromaVectorStore
from app.schemas import DocumentRecord, RetrievalMode

REPO_ROOT = PROJECT_ROOT.parent
DEFAULT_EVAL_DOCS = [
    REPO_ROOT / "notebooks" / "hr" / "FantaCo-Employee-Onboarding-Guide.pdf",
    REPO_ROOT / "notebooks" / "it" / "FantaCo-IT-Handbook.pdf",
    REPO_ROOT / "notebooks" / "sales" / "FantaCo-Sales-FAQ.pdf",
    REPO_ROOT / "notebooks" / "procurement" / "FantaCo-Procurement.pdf",
]


def compute_hit_at_k(retrieved_ids: list[str], expected_ids: list[str], k: int = 5) -> float:
    """Return 1.0 if any expected chunk_id appears in the top-k results, else 0.0."""
    expected_set = set(expected_ids)
    return 1.0 if any(cid in expected_set for cid in retrieved_ids[:k]) else 0.0


def compute_reciprocal_rank(retrieved_ids: list[str], expected_ids: list[str], k: int = 5) -> float:
    """Return 1 / rank (1-indexed) of the first expected chunk_id in top-k, else 0.0."""
    expected_set = set(expected_ids)
    for rank, cid in enumerate(retrieved_ids[:k], start=1):
        if cid in expected_set:
            return 1.0 / rank
    return 0.0


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((pct / 100.0) * (len(ordered) - 1)))))
    return ordered[idx]


def index_eval_corpus(store: HybridStore, doc_paths: list[Path], settings: Settings) -> int:
    total_chunks = 0
    for path in doc_paths:
        if not path.exists():
            raise FileNotFoundError(f"Evaluation PDF not found: {path}")
        raw = path.read_bytes()
        pages = parse_document(
            filename=path.name,
            content=raw,
            file_type="pdf",
            min_extracted_chars=settings.min_extracted_chars,
            min_avg_chars_per_page=settings.min_avg_chars_per_page,
        )
        content_hash = compute_content_hash(raw)
        doc_id = make_doc_id(path.name)
        chunks = chunk_pages(
            pages=pages,
            filename=path.name,
            file_type="pdf",
            content_hash=content_hash,
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
            doc_id=doc_id,
        )
        record = DocumentRecord(
            doc_id=doc_id,
            filename=path.name,
            file_type="pdf",
            size_bytes=len(raw),
            chunk_count=len(chunks),
            content_hash=content_hash,
            uploaded_at=datetime.now(timezone.utc).isoformat(),
        )
        store.index_document(record, chunks)
        total_chunks += len(chunks)
    return total_chunks


def run_evaluation(
    questions: list[dict[str, Any]],
    store: HybridStore,
    rag_service: RAGService,
    settings: Settings,
    modes: list[RetrievalMode],
    k: int = 5,
) -> dict[str, Any]:
    summary: dict[str, Any] = {}
    details: dict[str, list[dict[str, Any]]] = {}

    for mode in modes:
        hits_at_k: list[float] = []
        rr_scores: list[float] = []
        retrieval_latencies_ms: list[float] = []
        end_to_end_latencies_ms: list[float] = []
        unanswerable_refused = 0
        unanswerable_total = 0
        mode_details: list[dict[str, Any]] = []

        for item in questions:
            q_text = item["question"]
            expected_ids = item["expected_chunk_ids"]
            is_answerable = bool(item["answerable"])

            t0 = time.perf_counter()
            retrieved = retrieve(
                store=store,
                query=q_text,
                mode=mode,
                top_k_bm25=settings.top_k_bm25,
                top_k_vector=settings.top_k_vector,
                top_k_final=k,
                rrf_k=settings.rrf_k,
            )
            ret_ms = (time.perf_counter() - t0) * 1000.0
            retrieved_ids = [r.chunk_id for r in retrieved]
            retrieval_latencies_ms.append(ret_ms)

            rag_resp = rag_service.ask(question=q_text, mode=mode, top_k=k)
            end_to_end_latencies_ms.append(rag_resp.latency_ms)

            entry: dict[str, Any] = {
                "id": item["id"],
                "category": item["category"],
                "answerable": is_answerable,
                "retrieved_ids": retrieved_ids,
                "expected_chunk_ids": expected_ids,
                "retrieval_ms": round(ret_ms, 2),
                "e2e_ms": rag_resp.latency_ms,
                "found": rag_resp.found,
            }

            if is_answerable:
                hit = compute_hit_at_k(retrieved_ids, expected_ids, k=k)
                rr = compute_reciprocal_rank(retrieved_ids, expected_ids, k=k)
                hits_at_k.append(hit)
                rr_scores.append(rr)
                entry["hit_at_5"] = hit
                entry["rr"] = round(rr, 4)
            else:
                unanswerable_total += 1
                refused = not rag_resp.found
                if refused:
                    unanswerable_refused += 1
                entry["refused_correctly"] = refused

            mode_details.append(entry)

        summary[mode] = {
            "answerable_count": len(hits_at_k),
            "hit_rate_at_5": round(sum(hits_at_k) / len(hits_at_k), 4) if hits_at_k else 0.0,
            "mrr_at_5": round(sum(rr_scores) / len(rr_scores), 4) if rr_scores else 0.0,
            "unanswerable_count": unanswerable_total,
            "unanswerable_refusal_rate": (
                round(unanswerable_refused / unanswerable_total, 4) if unanswerable_total else 0.0
            ),
            "avg_retrieval_ms": round(sum(retrieval_latencies_ms) / len(retrieval_latencies_ms), 2),
            "p95_retrieval_ms": round(percentile(retrieval_latencies_ms, 95), 2),
            "avg_e2e_ms": round(sum(end_to_end_latencies_ms) / len(end_to_end_latencies_ms), 2),
            "p95_e2e_ms": round(percentile(end_to_end_latencies_ms, 95), 2),
        }
        details[mode] = mode_details

    return {"summary": summary, "details": details}


def print_markdown_table(summary: dict[str, Any]) -> None:
    print("\n| Mode | Hit@5 | MRR@5 | Refusal Rate | Avg Retrieval (ms) | P95 Retrieval (ms) | Avg E2E (ms) |")
    print("|------|------:|------:|-------------:|-------------------:|-------------------:|-------------:|")
    for mode, stats in summary.items():
        print(
            f"| {mode} | {stats['hit_rate_at_5']:.4f} | {stats['mrr_at_5']:.4f} | "
            f"{stats['unanswerable_refusal_rate']:.4f} | {stats['avg_retrieval_ms']:.2f} | "
            f"{stats['p95_retrieval_ms']:.2f} | {stats['avg_e2e_ms']:.2f} |"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate BM25 vs Vector vs Hybrid RAG.")
    parser.add_argument(
        "--questions",
        type=Path,
        default=PROJECT_ROOT / "eval" / "questions.json",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "eval" / "last_run_report.json",
    )
    parser.add_argument(
        "--mode",
        choices=["bm25", "vector", "hybrid", "all"],
        default="all",
    )
    parser.add_argument(
        "--embedder",
        choices=["real"],
        default="real",
        help="Uses sentence-transformers/all-MiniLM-L6-v2 for genuine metrics.",
    )
    args = parser.parse_args()

    settings = get_settings()
    configure_logging("WARNING")
    questions = json.loads(args.questions.read_text(encoding="utf-8"))
    modes: list[RetrievalMode] = ["bm25", "vector", "hybrid"] if args.mode == "all" else [args.mode]

    with tempfile.TemporaryDirectory(
        prefix="hybrid_rag_eval_",
        ignore_cleanup_errors=True,  # ChromaDB HNSW mmap handles can linger on Windows
    ) as tmp:
        tmp_path = Path(tmp)
        embedder = SentenceTransformerEmbedder(
            model_name=settings.embedding_model,
            device=settings.embedding_device,
        )
        vec = ChromaVectorStore(tmp_path / "chroma_db", "eval_collection", embedder)
        bm25 = BM25Store(tmp_path / "bm25_index" / "index.json")
        store = HybridStore(vec, bm25, tmp_path / "manifest.json")
        llm = create_llm_provider(settings)
        rag = RAGService(store, llm, settings)

        chunk_count = index_eval_corpus(store, DEFAULT_EVAL_DOCS, settings)
        print(
            f"Indexed {len(DEFAULT_EVAL_DOCS)} FantaCo PDFs ({chunk_count} chunks) "
            f"using {settings.embedding_model} | LLM={llm.provider_name}/{llm.model_name}"
        )

        report = run_evaluation(questions, store, rag, settings, modes=modes, k=5)
        report["metadata"] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "embedding_model": settings.embedding_model,
            "llm_provider": llm.provider_name,
            "llm_model": llm.model_name,
            "chunk_size": settings.chunk_size,
            "chunk_overlap": settings.chunk_overlap,
            "rrf_k": settings.rrf_k,
            "total_questions": len(questions),
            "total_chunks": chunk_count,
        }

        args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print_markdown_table(report["summary"])
        print(f"\nSaved detailed report to {args.output}")


if __name__ == "__main__":
    main()
