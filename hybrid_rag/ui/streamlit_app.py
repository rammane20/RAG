"""Upgraded Streamlit UI for the FantaCo Hybrid RAG AI Assistant."""

from __future__ import annotations

import html
import json
import os
from pathlib import Path
from typing import Any

import pandas as pd
import requests
import streamlit as st
from theme import (
    GLOBAL_CSS,
    infer_domain,
    render_citation_card_html,
    render_footer_html,
    render_hero_html,
    render_kpi_card_html,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = PROJECT_ROOT.parent
ASSETS_DIR = PROJECT_ROOT / "web" / "assets"
DOCS_IMAGES_DIR = REPO_ROOT / "docs" / "images"
EVAL_REPORT_PATH = PROJECT_ROOT / "eval" / "last_run_report.json"
DEFAULT_API_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")

SUGGESTED_QUESTIONS = [
    ("Vacation days (HR)", "How many paid vacation days do full-time employees get?"),
    ("Password rules (IT)", "What are the minimum password length and rotation rules?"),
    ("Discounts >20% (Sales)", "Who approves a customer discount above 20%?"),
    ("PO threshold (Procurement)", "Above what dollar threshold is a formal Purchase Order mandatory?"),
    ("CloudSync Mac (DOCX)", "How do I install CloudSync on a Mac?"),
    ("Service Desk (TXT)", "What extension is the Service Desk?"),
    ("Unanswerable test", "What is FantaCo's stock ticker symbol and Q4 revenue?"),
]


def _api_request(method: str, base_url: str, path: str, **kwargs: Any) -> tuple[Any | None, str | None]:
    url = f"{base_url}{path}"
    try:
        resp = requests.request(method, url, timeout=30, **kwargs)
    except requests.ConnectionError:
        return None, (
            f"Cannot reach FastAPI backend at `{base_url}`. "
            "Start it with: `uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload`"
        )
    except requests.Timeout:
        return None, "Request timed out while waiting for the backend."
    except requests.RequestException as exc:
        return None, f"Network error: {exc}"

    try:
        payload = resp.json()
    except ValueError:
        payload = {"detail": resp.text or f"HTTP {resp.status_code}"}

    if resp.status_code >= 400:
        detail = payload.get("detail") if isinstance(payload, dict) else str(payload)
        return None, f"HTTP {resp.status_code}: {detail}"
    return payload, None


def _load_eval_report(api_url: str) -> dict[str, Any] | None:
    if EVAL_REPORT_PATH.exists():
        try:
            return json.loads(EVAL_REPORT_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    data, _ = _api_request("GET", api_url, "/metrics")
    if data and data.get("available"):
        return data
    return None


def _ask_and_record(api_url: str, question: str, mode: str, top_k: int) -> None:
    st.session_state["messages"].append({"role": "user", "content": question})
    with st.spinner(f"Searching ({mode}) and generating grounded answer..."):
        data, err = _api_request(
            "POST",
            api_url,
            "/ask",
            json={"question": question, "mode": mode, "top_k": top_k},
        )
    if err:
        st.session_state["messages"].append(
            {"role": "assistant", "content": f"Error: {err}", "citations": []}
        )
    elif data:
        st.session_state["messages"].append(
            {
                "role": "assistant",
                "content": data["answer"],
                "citations": data.get("citations") or [],
                "meta": data,
            }
        )


def main() -> None:
    st.set_page_config(
        page_title="FantaCo Hybrid RAG Assist",
        page_icon="leaf",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(GLOBAL_CSS, unsafe_allow_html=True)

    if "messages" not in st.session_state:
        st.session_state["messages"] = []

    # Sidebar
    with st.sidebar:
        st.subheader("Connection")
        api_url = st.text_input("FastAPI Backend URL", value=DEFAULT_API_URL).rstrip("/")

        health_data, health_err = _api_request("GET", api_url, "/health")
        if health_data:
            st.success(f"Connected · {health_data['llm_provider']} / {health_data['llm_model']}")
        else:
            st.warning("Backend unreachable")

        st.divider()
        st.subheader("Retrieval Settings")
        mode = st.selectbox(
            "Retrieval Mode",
            options=["hybrid", "vector", "bm25"],
            index=0,
            help="Hybrid fuses BM25 + ChromaDB vector search with Reciprocal Rank Fusion.",
        )
        top_k = st.slider("Top-K Chunks", min_value=1, max_value=10, value=5)

        if st.button("Clear chat history", width="stretch"):
            st.session_state["messages"] = []
            st.rerun()

        guard_img = ASSETS_DIR / "security-guardrail.jpg"
        if guard_img.exists():
            st.divider()
            st.image(str(guard_img), width="stretch")
            st.caption("**Data-Only Defense**: Chunks are XML-isolated and escaped before the LLM call.")

    # 2-column upgraded hero
    app_name = health_data["app_name"] if health_data else "FantaCo Hybrid RAG"
    eval_report = _load_eval_report(api_url)
    eval_summary = eval_report.get("summary", {}) if eval_report else {}
    hyb_stats = eval_summary.get("hybrid", {})

    hero_left, hero_right = st.columns([1.35, 0.95], gap="medium")
    with hero_left:
        st.markdown(
            render_hero_html(
                app_name=app_name,
                in_sync=health_data["chroma_bm25_in_sync"] if health_data else None,
                total_docs=health_data["total_documents"] if health_data else 0,
                total_chunks=health_data["total_chunks"] if health_data else 0,
                llm_label=(
                    f"{health_data['llm_provider']} ({health_data['llm_model']})"
                    if health_data
                    else "offline"
                ),
            ),
            unsafe_allow_html=True,
        )
    with hero_right:
        hero_img = ASSETS_DIR / "hero-hybrid-rag.jpg"
        if hero_img.exists():
            st.image(str(hero_img), width="stretch")

    # KPI strip
    k1, k2, k3, k4 = st.columns(4)
    k1.markdown(
        render_kpi_card_html(
            "Indexed Documents",
            str(health_data["total_documents"]) if health_data else "0",
            "PDF · DOCX · TXT",
        ),
        unsafe_allow_html=True,
    )
    k2.markdown(
        render_kpi_card_html(
            "Synced Chunks",
            str(health_data["total_chunks"]) if health_data else "0",
            "ChromaDB ↔ BM25Plus",
        ),
        unsafe_allow_html=True,
    )
    k3.markdown(
        render_kpi_card_html(
            "Hybrid Hit@5 (Eval)",
            f"{hyb_stats['hit_rate_at_5']:.4f}" if "hit_rate_at_5" in hyb_stats else "—",
            "30-question benchmark",
        ),
        unsafe_allow_html=True,
    )
    k4.markdown(
        render_kpi_card_html(
            "Hybrid MRR@5 (Eval)",
            f"{hyb_stats['mrr_at_5']:.4f}" if "mrr_at_5" in hyb_stats else "—",
            "vs Vector / BM25",
        ),
        unsafe_allow_html=True,
    )

    if health_err:
        st.info(health_err)

    tab_chat, tab_docs, tab_eval, tab_arch = st.tabs(
        ["Ask Assistant", "Documents", "Evaluation", "Architecture & Gallery"]
    )

    # ------------------------------------------------------------------
    # Tab 1: Ask Assistant + Suggested Chips
    # ------------------------------------------------------------------
    with tab_chat:
        st.caption("Quick-try a question across HR, IT, Sales, Procurement, Tech Support, and TXT reference:")
        chip_cols = st.columns(4)
        for idx, (label, q_text) in enumerate(SUGGESTED_QUESTIONS):
            with chip_cols[idx % 4]:
                if st.button(label, key=f"chip_{idx}", width="stretch"):
                    _ask_and_record(api_url, q_text, mode, top_k)
                    st.rerun()

        st.divider()
        if not st.session_state["messages"]:
            st.info(
                "Click any suggested prompt above or type a question below. "
                "Switch between **hybrid**, **vector**, and **bm25** in the sidebar to compare results!"
            )

        for msg in st.session_state["messages"]:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
                if msg["role"] == "assistant":
                    meta = msg.get("meta")
                    if meta:
                        st.markdown(
                            f'<div class="hrag-meta">mode: <b>{html.escape(str(meta["mode"]))}</b> · '
                            f'retrieved: <b>{html.escape(str(meta["retrieved_count"]))}</b> · '
                            f'latency: <b>{html.escape(str(meta["latency_ms"]))} ms</b> · '
                            f'model: {html.escape(str(meta["provider"]))}/{html.escape(str(meta["model"]))}</div>',
                            unsafe_allow_html=True,
                        )
                    citations = msg.get("citations") or []
                    if citations:
                        with st.expander(f"Citations ({len(citations)} source chunk(s))"):
                            for cit in citations:
                                st.markdown(render_citation_card_html(cit), unsafe_allow_html=True)

        question = st.chat_input("Ask across HR, IT, Sales, Procurement, Legal, or CloudSync...")
        if question:
            _ask_and_record(api_url, question, mode, top_k)
            st.rerun()

    # ------------------------------------------------------------------
    # Tab 2: Upload & Document Manager with Search/Filter
    # ------------------------------------------------------------------
    with tab_docs:
        col_up, col_list = st.columns([0.9, 1.4], gap="large")
        with col_up:
            st.subheader("Upload a Document")
            st.caption("Supported: PDF (text-based), DOCX, TXT. Scanned/empty/duplicate files handled cleanly.")
            uploaded_file = st.file_uploader(
                "Choose a PDF, DOCX, or TXT file",
                type=["pdf", "docx", "txt"],
                label_visibility="collapsed",
            )
            if uploaded_file is not None and st.button("Upload & Index", type="primary", width="stretch"):
                with st.spinner(f"Validating, chunking, and indexing {uploaded_file.name}..."):
                    files = {
                        "file": (
                            uploaded_file.name,
                            uploaded_file.getvalue(),
                            uploaded_file.type or "application/octet-stream",
                        )
                    }
                    result, err = _api_request("POST", api_url, "/upload", files=files)
                if err:
                    st.error(err)
                elif result:
                    if result["status"] == "duplicate_skipped":
                        st.info(result["message"])
                    else:
                        st.success(result["message"])
                    st.rerun()

        with col_list:
            st.subheader("Indexed Documents")
            f1, f2 = st.columns([2, 1])
            search_q = f1.text_input("Filter by filename or domain", placeholder="e.g. Sales, CloudSync, HR...")
            type_filter = f2.selectbox("Format", ["All", "PDF", "DOCX", "TXT"])

            listing, list_err = _api_request("GET", api_url, "/documents")
            if list_err:
                st.warning(list_err)
            elif listing and listing["documents"]:
                docs = listing["documents"]
                if type_filter != "All":
                    docs = [d for d in docs if d["file_type"].upper() == type_filter]
                if search_q.strip():
                    needle = search_q.strip().lower()
                    docs = [
                        d
                        for d in docs
                        if needle in d["filename"].lower() or needle in infer_domain(d["filename"]).lower()
                    ]

                st.caption(f"Showing {len(docs)} of {listing['total_documents']} document(s)")
                for doc in docs:
                    domain = infer_domain(doc["filename"])
                    size_kb = doc["size_bytes"] / 1024
                    ci, cd = st.columns([5, 1])
                    with ci:
                        st.markdown(
                            f'<span class="hrag-domain">{html.escape(domain)}</span> '
                            f'<strong>{html.escape(str(doc["filename"]))}</strong><br/>'
                            f'<code>{html.escape(str(doc["doc_id"]))}</code> · '
                            f'{html.escape(str(doc["file_type"]).upper())} · {size_kb:.1f} KB · '
                            f'<strong>{html.escape(str(doc["chunk_count"]))} chunk(s)</strong>',
                            unsafe_allow_html=True,
                        )
                    with cd:
                        if st.button("Delete", key=f"del_{doc['doc_id']}", width="stretch"):
                            del_res, del_err = _api_request(
                                "DELETE", api_url, f"/documents/{doc['doc_id']}"
                            )
                            if del_err:
                                st.error(del_err)
                            elif del_res:
                                st.success(del_res["message"])
                                st.rerun()
            else:
                st.caption("No documents indexed yet. Upload one on the left or run `python scripts/seed_demo_data.py`.")

    # ------------------------------------------------------------------
    # Tab 3: Real Measured Evaluation Dashboard
    # ------------------------------------------------------------------
    with tab_eval:
        eh_left, eh_right = st.columns([1.4, 0.7], gap="large")
        with eh_left:
            st.subheader("BM25 vs Vector vs Hybrid — Real Measured Results")
            st.caption(
                "Loaded directly from `eval/last_run_report.json` (run `python -m eval.evaluate --mode all --embedder real`). "
                "Zero fabricated metrics."
            )
            if eval_report and eval_summary:
                rows = []
                for m in ("bm25", "vector", "hybrid"):
                    if m in eval_summary:
                        s = eval_summary[m]
                        rows.append(
                            {
                                "Mode": m.upper(),
                                "Hit@5": s["hit_rate_at_5"],
                                "MRR@5": s["mrr_at_5"],
                                "Refusal Rate": s["unanswerable_refusal_rate"],
                                "Avg Retrieval (ms)": s["avg_retrieval_ms"],
                                "P95 Retrieval (ms)": s["p95_retrieval_ms"],
                                "Avg E2E (ms)": s["avg_e2e_ms"],
                            }
                        )
                df = pd.DataFrame(rows).set_index("Mode")
                st.dataframe(df, width="stretch")
            else:
                st.info("No evaluation report found yet. Run `python -m eval.evaluate --mode all --embedder real`.")
        with eh_right:
            eval_img = ASSETS_DIR / "eval-analytics.jpg"
            if eval_img.exists():
                st.image(str(eval_img), width="stretch")

        if eval_report and eval_summary:
            c1, c2 = st.columns(2)
            with c1:
                st.caption("Quality Metrics (higher is better)")
                st.bar_chart(df[["Hit@5", "MRR@5", "Refusal Rate"]])
            with c2:
                st.caption("Latency in ms (lower is faster)")
                st.bar_chart(df[["Avg Retrieval (ms)", "P95 Retrieval (ms)", "Avg E2E (ms)"]])

    # ------------------------------------------------------------------
    # Tab 4: Architecture Diagram & Complete Visual Gallery
    # ------------------------------------------------------------------
    with tab_arch:
        st.subheader("FantaCo Hybrid RAG System Architecture")
        svg_path = ASSETS_DIR / "hybrid-rag-architecture.svg"
        if svg_path.exists():
            st.image(str(svg_path), caption="Synced ChromaDB + BM25Plus + RRF Pipeline", width="stretch")

        st.divider()
        st.subheader("Visual Gallery — Brand Art & Upstream Repository Screenshots")
        gallery_items = [
            (ASSETS_DIR / "hero-hybrid-rag.jpg", "Hybrid RAG Fusion Concept (new illustration)"),
            (ASSETS_DIR / "security-guardrail.jpg", "Data-Only Guardrail (new illustration)"),
            (ASSETS_DIR / "eval-analytics.jpg", "Evaluation Analytics (new illustration)"),
            (DOCS_IMAGES_DIR / "rag-architecture.png", "Upstream Reference Architecture"),
            (DOCS_IMAGES_DIR / "psql-pgvector-1.png", "Upstream Vector Store Reference"),
            (DOCS_IMAGES_DIR / "Llama-UI.png", "Upstream Llama Stack Playground"),
            (DOCS_IMAGES_DIR / "rag-ui-1.png", "Before: Legacy Dark UI"),
            (DOCS_IMAGES_DIR / "rag-ui-2.png", "Upstream Upload Flow"),
            (DOCS_IMAGES_DIR / "rag-ui-3.png", "Upstream Search Results"),
            (DOCS_IMAGES_DIR / "rag-ui-4.png", "Upstream Inspect View"),
            (DOCS_IMAGES_DIR / "rag-ui-5.png", "Upstream Chat View"),
            (DOCS_IMAGES_DIR / "rag-ui-6.png", "Upstream Config View"),
        ]
        existing = [(p, cap) for p, cap in gallery_items if p.exists()]
        gcols = st.columns(3)
        for idx, (img_path, caption) in enumerate(existing):
            with gcols[idx % 3]:
                st.image(str(img_path), caption=caption, width="stretch")

    st.markdown(render_footer_html(app_name), unsafe_allow_html=True)


if __name__ == "__main__":
    main()
