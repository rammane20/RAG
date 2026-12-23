# FantaCo Hybrid RAG AI Assistant

A grounded **Hybrid Retrieval-Augmented Generation (RAG)** assistant built on top of [`rammane20/RAG`](https://github.com/rammane20/RAG), combining **ChromaDB** dense vector search (`sentence-transformers/all-MiniLM-L6-v2`) with **BM25** lexical search (`rank_bm25`) using **Reciprocal Rank Fusion (RRF)** — served via **FastAPI**, with both an upgraded **Streamlit UI** (for local use) and an upgraded **static web frontend** (for Vercel deployment).

---

## Key Features

- **Validated Document Ingestion**: Supports `.pdf` (with 1-indexed page numbers via `pypdf`), `.docx` (paragraphs + tables via `python-docx`), and UTF-8 `.txt`. Rejects unsupported extensions (`415`), empty files (`400`), oversized uploads (`413`), and likely scanned/image-only PDFs (`422`) with clear error messages.
- **Page-Accurate Overlapping Chunks**: Boundary-aware chunking (`CHUNK_SIZE=800`, `CHUNK_OVERLAP=150`) stores `filename`, PDF `page`, `doc_id`, `chunk_index`, `chunk_id`, and `content_hash`.
- **Hybrid Retrieval + RRF**: Runs BM25 (`BM25Plus` with token-overlap gating so even tiny 1–2 doc corpora work cleanly) + ChromaDB cosine search, then merges rankings via Reciprocal Rank Fusion (`1 / (k + rank)`, default `k=60`).
- **Persistence, Dedup & Sync**: Data persists locally under `data/` (gitignored). Re-uploading identical content (same or renamed filename) skips duplicates; re-uploading an updated version under the same filename replaces old chunks cleanly. `HybridStore` uses an `RLock` and auto-rebuilds BM25 (and `manifest.json`) from ChromaDB on startup if drift or corruption occurs.
- **Grounded Answers & Prompt-Injection Defense**: Document chunks are isolated inside `<document_chunk>` XML-like data tags with delimiter escaping (`escape_delimiters`), and the system prompt enforces treating document text strictly as untrusted **DATA**, citing supporting chunks, and replying `"Not found in your documents"` when unsupported.
- **Swappable LLM Provider Layer**: Ships with `MockLLMProvider` (deterministic offline testing) and `OpenAIProvider` (reads `LLM_MODEL`, `LLM_API_KEY`, and optional `LLM_BASE_URL` from `.env` for OpenAI, Groq, Ollama `/v1`, or other OpenAI-compatible APIs).
- **30-Question Evaluation Suite**: 24 source-verified answerable questions from 4 FantaCo PDFs + 6 unanswerable questions comparing `bm25`, `vector`, and `hybrid` on **Hit@5**, **MRR@5**, **Unanswerable Refusal Rate**, and **Avg/P95 Latency**.

---

## Architecture

```mermaid
flowchart LR
    U[User: Streamlit UI / Web UI] -->|HTTP JSON / Multipart| API[FastAPI Backend]
    API -->|/upload| ING[Validators + Parsers + Overlapping Chunker]
    ING --> HS[HybridStore - RLock + Manifest]
    HS <--> CDB[(ChromaDB PersistentClient\nall-MiniLM-L6-v2)]
    HS <--> BM25[(BM25Plus JSON Snapshot\natomic os.replace)]
    API -->|/ask| RET[Unified Retriever: BM25 / Vector / RRF]
    RET --> CDB
    RET --> BM25
    RET --> GUARD[Prompt Builder + Delimiter Escaping\nData-only Policy]
    GUARD --> LLM[LLM Provider Layer\nMock / OpenAI-compatible]
    LLM --> OUT[Grounded Answer + Citations\nor Not found in your documents]
    OUT --> API
```

### API Endpoints

| Method | Path | Purpose |
| :--- | :--- | :--- |
| `GET` | `/health` | App status, LLM provider/model, doc/chunk counts, and `chroma_bm25_in_sync` check |
| `POST` | `/upload` | Validate, parse, chunk, dedup/replace, and index `.pdf`, `.docx`, or `.txt` |
| `GET` | `/documents` | List indexed documents and total chunk count |
| `DELETE` | `/documents/{doc_id}` | Delete a document from ChromaDB, BM25, manifest, and `data/uploads/` |
| `POST` | `/ask` | Run `hybrid`, `vector`, or `bm25` retrieval and return grounded answer + citations + latency |

---

## Local Setup (Windows PowerShell)

> **Python version note**: The project was built and tested on **Python 3.12.10** (because Python 3.12 matches Vercel Python Functions and was already installed locally). All pinned packages in `requirements.txt` also declare `>=3.11` compatibility.

```powershell
cd d:\Suyash\projects\RAG\hybrid_rag

# 1. Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Copy environment template (never commit .env!)
Copy-Item .env.example .env

# 3. Install all pinned dependencies
pip install -r requirements.txt
pip check
```

*(Optional GPU note: PyPI's default Windows `torch` wheel is CPU-only. For CUDA on an NVIDIA GPU such as RTX 3050 6GB, see https://pytorch.org/get-started/locally/.)*

### Run the Backend (Terminal 1)

```powershell
cd d:\Suyash\projects\RAG\hybrid_rag
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
# Interactive API docs: http://127.0.0.1:8000/docs
```

### Run the Upgraded Streamlit UI (Terminal 2)

Run from `hybrid_rag/ui` so `ui/.streamlit/config.toml` loads the FantaCo Assist theme automatically:

```powershell
cd d:\Suyash\projects\RAG\hybrid_rag\ui
..\.venv\Scripts\streamlit.exe run streamlit_app.py --server.port 8501
# Open http://localhost:8501
```

### Switching to a Real LLM Provider

Edit `hybrid_rag/.env` (never commit it):

```env
LLM_PROVIDER=openai
LLM_MODEL=gpt-4o-mini
LLM_API_KEY=<your-api-key>
# Optional for OpenAI-compatible servers (e.g. Ollama, Groq):
# LLM_BASE_URL=http://127.0.0.1:11434/v1
```

---

## Tests

```powershell
cd d:\Suyash\projects\RAG\hybrid_rag
.\.venv\Scripts\python.exe -m pytest
```

The automated test suite validates config/logging/schemas, PDF/DOCX/TXT parsing & scanned-PDF rejection, overlapping chunking, persistent ChromaDB CRUD (using a fast offline `FakeEmbedder`), BM25 + ChromaDB sync/dedup/auto-repair, RRF math, LLM grounding & prompt-injection defenses, FastAPI endpoints (`TestClient`), XSS-safe theme HTML helpers, `questions.json` chunk ID verification against real FantaCo PDFs, and the Vercel `/api` wrapper.

---

## Evaluation (30 Questions: BM25 vs Vector vs Hybrid)

Questions live in `eval/questions.json` (24 answerable across 4 FantaCo policy PDFs + 6 unanswerable). Run the real benchmark **after** `pip install -r requirements.txt`:

```powershell
cd d:\Suyash\projects\RAG\hybrid_rag
.\.venv\Scripts\python.exe -m eval.evaluate --mode all --embedder real
```

Measured output from running `python -m eval.evaluate --mode all --embedder real` on Windows 11 (`Python 3.12.10`, CPU PyTorch `2.16.0`, `sentence-transformers/all-MiniLM-L6-v2`, `LLM_PROVIDER=mock`, 4 FantaCo PDFs = 24 chunks, saved to `eval/last_run_report.json`):

| Mode | Hit@5 | MRR@5 | Refusal Rate | Avg Retrieval (ms) | P95 Retrieval (ms) | Avg E2E (ms) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `bm25` | 1.0000 | 0.9792 | 0.8333 | 0.20 | 0.31 | 0.56 |
| `vector` | 1.0000 | 0.9375 | 0.8333 | 7.33 | 8.34 | 7.62 |
| `hybrid` | 1.0000 | 0.9792 | 0.8333 | 7.66 | 8.49 | 8.13 |

**Honest takeaways from error analysis (`eval/last_run_report.json`):**
- On a small **24-chunk corpus**, `Hit@5 = 1.0000` is easy for all three modes — add larger/harder documents to stress-test recall.
- **Why Hybrid beat Vector on MRR@5**: Vector ranked the wrong chunk #1 on `Q10` (confused IT *security* review with Procurement *security* questionnaire) and `Q17` (picked overlapping chunk `c0005` over `c0004`); Hybrid RRF promoted the right chunk back to **#1** on both (`MRR@5`: `0.9792` vs `0.9375`).
- **`Q23` ranked #2 across all 3 modes**: The heading *"Disclosure of Personal Relationships"* lives in `c0003` while the answer continues into `c0004` — a classic chunk-boundary split.
- **`Q30` (sabbatical leave) was falsely accepted (`5/6` = `0.8333` refusal rate)** because `MockLLMProvider` uses keyword overlap (*"paid"*, *"leave"*, *"weeks"*, *"employees"*, *"receive"*) and matched the parental-leave sentence. Re-run with a real LLM provider (`LLM_PROVIDER=openai`) to measure true semantic refusal.

---

## Deploying to Vercel

This folder includes an upgraded zero-build-step static frontend (`web/`) plus a Vercel Python Function entrypoint (`api/index.py`) and `vercel.json`:

```powershell
npm install -g vercel
vercel login
cd d:\Suyash\projects\RAG\hybrid_rag
vercel link

vercel env add VERCEL_SUPPORT_LARGE_FUNCTIONS   # value: 1 (if bundle exceeds 500 MB)
vercel env add LLM_PROVIDER                     # e.g. openai or mock
vercel env add LLM_MODEL                        # e.g. gpt-4o-mini
vercel env add LLM_API_KEY                      # secret key (if using a real provider)

vercel          # deploy preview first and test /api/health, upload, ask
vercel --prod   # promote to production once verified
```

---

## Screenshots

### Reused Repository Visuals (from `rammane20/RAG/docs/images/`)

| Upstream Architecture Reference | Legacy Dark UI (Before Redesign) | Upstream Workflow Snapshot |
| :---: | :---: | :---: |
| ![Upstream RAG Architecture](../docs/images/rag-architecture.png) | ![Legacy Dark UI](../docs/images/rag-ui-1.png) | ![Upstream UI Workflow](../docs/images/rag-ui-2.png) |

### New Hybrid RAG UI Screenshots *(capture after running locally / deploying)*

- **Streamlit — Ask Assistant (with citations & latency)**: _Add screenshot here (`../docs/images/hybrid-rag-chat.png`)_
- **Streamlit — Documents Manager (upload & delete)**: _Add screenshot here (`../docs/images/hybrid-rag-docs.png`)_
- **Vercel Web UI — Live Deployment**: _Add screenshot here (`../docs/images/hybrid-rag-vercel.png`)_

---

## Known Limitations

- **No OCR for scanned PDFs**: Scanned / image-only PDFs are intentionally rejected via a characters-per-page heuristic. A mixed PDF with one text-heavy cover page and several scanned pages can still slip past the average threshold.
- **Prompt-injection defense is defense-in-depth, not absolute**: XML-like `<document_chunk>` isolation, delimiter escaping, and system instructions substantially lower risk, but no prompt alone makes an LLM 100% immune to adversarial text.
- **Vercel ephemeral filesystem & size limits**: Vercel Python Functions have a read-only filesystem outside `/tmp` (which resets on cold starts/scale-outs), a **4.5 MB** request/response body cap (`api/index.py` caps uploads at `4.0 MB`), and a **500 MB** standard bundle cap (use `VERCEL_SUPPORT_LARGE_FUNCTIONS=1` for larger ML dependencies). For durable production persistence on Vercel, replace local ChromaDB/BM25 storage with a Marketplace database such as **Neon Postgres (`pgvector` + `pg_trgm`)** plus **Vercel Blob**.
- **Single-tenant local index**: No authentication or per-user document isolation is included yet.
- **Character-based chunking**: Overlapping character windows work reliably and stay simple, though token-aware or heading-aware semantic chunking can further improve retrieval on long structured documents.
- **Eval corpus size & mock LLM**: The recorded benchmark above uses 4 FantaCo PDFs (24 chunks) with `LLM_PROVIDER=mock`; re-run `eval/evaluate.py` with a larger corpus and a real LLM (`LLM_PROVIDER=openai`) for production-representative recall, refusal rate, and LLM latency.
- **CPU PyTorch default**: `pip install -r requirements.txt` installed CPU PyTorch (`torch==2.16.0`); switch to a CUDA build from https://pytorch.org/get-started/locally/ to use the RTX 3050 GPU on large ingestion jobs.
