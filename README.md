# Hybrid RAG

A grounded **Hybrid Retrieval-Augmented Generation (RAG)** AI assistant combining **ChromaDB** dense vector search (`sentence-transformers/all-MiniLM-L6-v2`) with **BM25** lexical search (`rank_bm25`) using **Reciprocal Rank Fusion (RRF)** — served via **FastAPI**, with an upgraded **Streamlit UI** (local) and a zero-build **static web frontend** (Vercel).

---

## Key Features

- **Validated Document Ingestion**: Supports `.pdf` (1-indexed page numbers via `pypdf`), `.docx` (paragraphs + tables via `python-docx`), and UTF-8 `.txt`. Rejects unsupported extensions (`415`), empty files (`400`), oversized uploads (`413`), and likely scanned/image-only PDFs (`422`) with clear messages.
- **Page-Accurate Overlapping Chunks**: Boundary-aware chunking (`CHUNK_SIZE=800`, `CHUNK_OVERLAP=150`) stores `filename`, PDF `page`, `doc_id`, `chunk_index`, `chunk_id`, and `content_hash`.
- **Hybrid Retrieval + RRF**: Runs `BM25Plus` (with token-overlap gating so even tiny 1–2 doc corpora return exact matches) + ChromaDB cosine search, then merges rankings with Reciprocal Rank Fusion (`1 / (k + rank)`, default `k=60`).
- **Persistence, Dedup & Sync**: Data persists locally under `data/` (gitignored). Re-uploading identical content skips duplicates; re-uploading updated content under the same filename replaces old chunks cleanly. `HybridStore` uses an `RLock` and auto-rebuilds BM25 (and `manifest.json`) from ChromaDB on startup if drift or corruption occurs.
- **Grounded Answers & Prompt-Injection Defense**: Retrieved chunks are isolated inside `<document_chunk>` XML-like data tags with delimiter escaping (`escape_delimiters`), treating document text strictly as untrusted **DATA**, citing supporting chunks, and replying `"Not found in your documents"` when unsupported.
- **Swappable LLM Provider Layer**: Includes `MockLLMProvider` (deterministic offline testing) and `OpenAIProvider` (reads `LLM_MODEL`, `LLM_API_KEY`, and optional `LLM_BASE_URL` from `.env` for OpenAI, Groq, Ollama `/v1`, or other OpenAI-compatible APIs).
- **15 Pre-Included Sample Docs (`sample_docs/`)**: Curated PDF, DOCX, and TXT files covering HR, IT, Sales, Procurement, Legal, Tech Support, and Quick Reference.
- **30-Question Evaluation Suite**: 24 source-verified answerable questions + 6 unanswerable questions comparing `bm25`, `vector`, and `hybrid` on **Hit@5**, **MRR@5**, **Unanswerable Refusal Rate**, and **Avg/P95 Latency**.

---

## Architecture

![Hybrid RAG Pipeline Architecture](web/assets/hybrid-rag-architecture.svg)

### API Endpoints

| Method | Path | Purpose |
| :--- | :--- | :--- |
| `GET` | `/health` | App status, LLM provider/model, doc/chunk counts, and `chroma_bm25_in_sync` check |
| `GET` | `/metrics` | Latest real measured evaluation report (no fabricated numbers) |
| `POST` | `/upload` | Validate, parse, chunk, dedup/replace, and index `.pdf`, `.docx`, or `.txt` |
| `GET` | `/documents` | List indexed documents and total chunk count |
| `DELETE` | `/documents/{doc_id}` | Delete a document from ChromaDB, BM25, manifest, and `data/uploads/` |
| `POST` | `/ask` | Run `hybrid`, `vector`, or `bm25` retrieval and return grounded answer + citations + latency |

---

## Repository Structure

```text
Hybrid-RAG/
├── app/                  # FastAPI backend, ingestion, ChromaDB, BM25, RRF, LLM layer, guardrails
├── api/index.py          # Vercel Python Function entrypoint (/api mount + /tmp safety)
├── ui/                   # Upgraded Streamlit UI + .streamlit/config.toml theme
├── web/                  # Upgraded static Vercel frontend (light/dark toggle, charts, gallery)
│   ├── assets/           # Custom generated art, SVG architecture diagram, curated screenshots
│   └── data/             # Real measured eval_report.json served statically
├── eval/                 # 30 curated questions + runnable evaluate.py + last_run_report.json
├── sample_docs/          # 15 sample documents (PDF, DOCX, TXT)
├── scripts/              # seed_demo_data.py
├── tests/                # 55 automated pytest tests
├── .env.example          # Safe environment template
├── .gitignore            # Excludes .env, .venv/, /data/
├── requirements.txt      # Pinned compatible versions
└── vercel.json           # Vercel deployment configuration
```

---

## Local Setup (Windows PowerShell)

```powershell
git clone https://github.com/rammane20/Hybrid-RAG.git
cd Hybrid-RAG

# 1. Create and activate virtual environment (Python 3.12; packages also support >=3.11)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Copy environment template (never commit .env!)
Copy-Item .env.example .env

# 3. Install pinned dependencies
pip install -r requirements.txt
pip check
```

*(Optional GPU note: PyPI's default Windows `torch` wheel is CPU-only. For CUDA on an NVIDIA GPU, see https://pytorch.org/get-started/locally/.)*

### Run Locally

```powershell
# Terminal 1: FastAPI backend (http://127.0.0.1:8000/docs)
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2: Seed all 15 sample PDF/DOCX/TXT documents (122 chunks)
python scripts/seed_demo_data.py --api http://127.0.0.1:8000

# Terminal 3: Upgraded Streamlit UI (run from ui/ so .streamlit/config.toml loads)
cd ui
python -m streamlit run streamlit_app.py --server.port 8501
```

### Switching to a Real LLM Provider

Edit `.env` (never commit it):

```env
LLM_PROVIDER=openai
LLM_MODEL=gpt-4o-mini
LLM_API_KEY=<your-api-key>
# Optional for OpenAI-compatible servers (e.g. Ollama, Groq):
# LLM_BASE_URL=http://127.0.0.1:11434/v1
```

---

## Tests & Evaluation

```powershell
python -m pytest
python -m eval.evaluate --mode all --embedder real
```

Measured output from running `python -m eval.evaluate --mode all --embedder real` on Windows 11 (`Python 3.12.10`, CPU PyTorch `2.16.0`, `sentence-transformers/all-MiniLM-L6-v2`, `LLM_PROVIDER=mock`, 4 sample PDFs = 24 chunks, saved to `eval/last_run_report.json`):

| Mode | Hit@5 | MRR@5 | Refusal Rate | Avg Retrieval (ms) | P95 Retrieval (ms) | Avg E2E (ms) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `bm25` | 1.0000 | 0.9792 | 0.8333 | 0.20 | 0.31 | 0.56 |
| `vector` | 1.0000 | 0.9375 | 0.8333 | 7.33 | 8.34 | 7.62 |
| `hybrid` | 1.0000 | 0.9792 | 0.8333 | 7.66 | 8.49 | 8.13 |

**Error analysis (`eval/last_run_report.json`):**
- On a small **24-chunk corpus**, `Hit@5 = 1.0000` is easy for all three modes — add larger/harder documents to stress-test recall.
- **Hybrid beat Vector on MRR@5**: Vector ranked the wrong chunk #1 on `Q10` (confused IT *security* review with Procurement *security* questionnaire) and `Q17` (picked overlapping chunk `c0005` over `c0004`); Hybrid RRF promoted the right chunk back to **#1** on both (`0.9792` vs `0.9375`).
- **`Q23` ranked #2 across all 3 modes**: The heading *"Disclosure of Personal Relationships"* lives in `c0003` while the answer continues into `c0004` — a classic chunk-boundary split.
- **`Q30` (sabbatical leave) was falsely accepted (`5/6` = `0.8333` refusal rate)** because `MockLLMProvider` matched overlapping keywords (*"paid"*, *"leave"*, *"weeks"*, *"employees"*, *"receive"*) against parental leave. Re-run with a real LLM (`LLM_PROVIDER=openai`) to measure true semantic refusal.

---

## Deploying to Vercel

```powershell
npm install -g vercel
vercel login
vercel link

vercel env add VERCEL_SUPPORT_LARGE_FUNCTIONS   # value: 1 (if bundle exceeds 500 MB)
vercel env add LLM_PROVIDER                     # mock or openai
vercel env add LLM_MODEL                        # e.g. gpt-4o-mini
vercel env add LLM_API_KEY                      # secret key (if using a real provider)

vercel          # deploy preview first and test /api/health, upload, ask
vercel --prod   # promote to production once verified
```

---

## Visuals & Screenshots

| Hybrid RAG Concept | Data-Only Guardrail | Evaluation Analytics |
| :---: | :---: | :---: |
| ![Hybrid RAG Concept](web/assets/hero-hybrid-rag.jpg) | ![Data-Only Guardrail](web/assets/security-guardrail.jpg) | ![Evaluation Analytics](web/assets/eval-analytics.jpg) |

| Upstream Reference Architecture | Legacy Dark UI (Before Redesign) | Upstream Workflow |
| :---: | :---: | :---: |
| ![Upstream Architecture](web/assets/rag-architecture.png) | ![Legacy Dark UI](web/assets/rag-ui-1.png) | ![Upstream Workflow](web/assets/rag-ui-2.png) |

---

## Known Limitations

- **No OCR for scanned PDFs**: Image-only PDFs are rejected via a chars-per-page heuristic. A mixed PDF with one text cover page and scanned pages can still slip through.
- **Prompt-injection defense is defense-in-depth, not absolute**: XML tag isolation, delimiter escaping, and system rules strongly lower risk, but no prompt alone makes an LLM 100% immune.
- **Vercel ephemeral filesystem & limits**: Outside `/tmp`, Vercel Functions are read-only, and `/tmp` resets on cold starts/scale-outs. Request/response bodies cap at **4.5 MB** (`api/index.py` caps uploads at `4.0 MB`), and standard Python bundles cap at **500 MB** (`VERCEL_SUPPORT_LARGE_FUNCTIONS=1` unlocks up to 5 GB beta). For durable cloud storage on Vercel, swap to **Neon Postgres (`pgvector` + `pg_trgm`)** + **Vercel Blob**.
- **Single-tenant local index**: No authentication or per-user document isolation is included yet.
- **Eval corpus size & mock LLM**: Recorded benchmark uses 4 sample PDFs (24 chunks) with `LLM_PROVIDER=mock`; re-run with a larger corpus and a real LLM for production-representative numbers.
