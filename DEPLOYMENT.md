# Deployment Guide — FantaCo Assist (Enterprise RAG Chatbot)

This guide covers every way to run this project, from a zero-dependency UI demo to a full production deployment on OpenShift. Pick the option that matches your goal:

| # | Option | Needs GPU? | Needs OpenShift? | Best for |
|---|--------|-----------|------------------|----------|
| 1 | [Demo mode (UI only)](#1-demo-mode-ui-only-no-server-no-gpu) | No | No | Previewing the UI, sales demos, development |
| 2 | [Local full stack with Podman Compose](#2-local-full-stack-podman-compose) | Optional | No | End-to-end local testing |
| 3 | [OpenShift with a remote LLM](#3-openshift-with-a-remote-llm-no-gpu) | No | Yes | Fastest real deployment |
| 4 | [Full OpenShift install with local models](#4-full-openshift-install-local-models) | Yes | Yes | Production-style deployment |

---

## 1. Demo mode (UI only — no server, no GPU)

Demo mode swaps the Llama Stack client for a stubbed in-memory backend (`frontend/llama_stack_ui/distribution/ui/modules/demo_client.py`) that serves canned FantaCo knowledge. Everything you can do in the real UI works: Direct and Agent-based chat, document collection selection, suggested questions, (simulated) uploads, and the Inspect pages.

### Prerequisites

- Python 3.12+
- No GPU, no models, no Llama Stack server

### Steps

```bash
git clone <your-fork-url> && cd RAG/frontend

# Install only the UI runtime dependencies (the heavy llama-stack server package is NOT needed)
pip install streamlit pandas "llama-stack-client==0.6.0" requests streamlit-option-menu python-docx openpyxl

export RAG_DEMO_MODE=1
streamlit run llama_stack_ui/distribution/ui/app.py --server.port 8501
```

Open <http://localhost:8501>. Then:

1. Pick a **Document Collection** in the sidebar — three demo collections are preloaded:
   *FantaCo HR & Benefits*, *FantaCo IT & Tech Support*, *FantaCo Sales & Procurement*.
2. Click one of the suggested questions (for example *"How many vacation days do I get?"*) or type your own.
3. Watch the Direct RAG flow: vector-store search results appear in the *File Search Results* expander, followed by the grounded answer with its source document.
4. Switch **Processing mode** to *Agent-based* to exercise the Responses-API path; try the **Inspect** page to see providers, models and vector databases.

### Optional: suggested questions

The suggestion chips are driven by the `RAG_QUESTION_SUGGESTIONS` environment variable (a JSON map from vector-database name to question list):

```bash
export RAG_QUESTION_SUGGESTIONS='{
  "FantaCo HR & Benefits": ["How many vacation days do I get?"],
  "FantaCo IT & Tech Support": ["What is the password policy?"]
}'
```

On OpenShift these values are set through the Helm chart (see `deploy/helm/rag-values.yaml.example` and the `configmap-suggested-questions` template).

### Turn demo mode off

Unset the variable (`unset RAG_DEMO_MODE`) or start Streamlit without it — the UI then connects to a real Llama Stack server at `LLAMA_STACK_ENDPOINT` (default `http://localhost:8321`).

---

## 2. Local full stack (Podman Compose)

Runs the complete stack locally in containers: Llama Stack, PostgreSQL + pgvector, the UI and an ingestion pipeline, with either Ollama or a remote model as the LLM.

### Prerequisites

- Podman (or Docker) with Compose support
- For local inference: [Ollama](https://ollama.com) installed on the host (`deploy/local/Makefile` can set it up for you)

### Steps

```bash
cd deploy/local
make help          # list all targets
make setup-ollama  # only for local inference on the host
make start         # start all RAG stack services
make status        # verify every service is running
make logs          # follow logs
make stop          # when finished
```

Other supported local paths are described in `docs/local_setup_guide.md` (Linux/Intel Mac), `docs/AppleSiliconReadMe.md` (M-series Macs) and `docs/ollama_setup.md` (Ollama details).

---

## 3. OpenShift with a remote LLM (no GPU)

The fastest real deployment: the UI and Llama Stack run on OpenShift, but inference is delegated to an OpenAI-compatible endpoint you already have (vLLM server, model gateway, hosted API). No model servers are deployed locally.

### Prerequisites

- OpenShift cluster 4.18+ with OpenShift AI installed, `oc` CLI logged in
- An OpenAI-compatible endpoint URL, its API token and the model ID

### Steps

```bash
cd deploy/helm
make install NAMESPACE=llama-stack-rag \
  LLM=remotellm \
  LLM_URL=https://my-model-endpoint.example.com/v1 \
  LLM_API_TOKEN=my-api-token \
  LLM_ID=meta-llama/Llama-3.3-70B-Instruct
```

No Hugging Face token or GPU toleration is needed for this path because no local model is pulled. Monitor the rollout with:

```bash
oc get pods -n llama-stack-rag            # wait for llamastack pod to be Running
oc get routes -n llama-stack-rag          # the UI route appears here
```

Open the route URL to start chatting. For troubleshooting, see `docs/openshift_setup_guide.md`.

---

## 4. Full OpenShift install (local models)

Deploys vLLM model servers via KServe on your own accelerators, exactly as the upstream quickstart intends.

### Prerequisites

- OpenShift cluster 4.18+ **with OpenShift AI**, `oc` and `helm` CLIs
- 1 GPU/HPU with 24 GB VRAM for the LLM (see the hardware table in the README) — optional second 24 GB GPU for the safety model
- A [Hugging Face token](https://huggingface.co/settings/tokens) with access to Meta Llama models

### Steps

```bash
cd deploy/helm
make list-models   # pick an LLM id, e.g. llama-3-2-3b-instruct

# GPU nodes (default DEVICE=gpu); use DEVICE=hpu / DEVICE=xeon for Gaudi / Xeon
make install NAMESPACE=llama-stack-rag \
  LLM=llama-3-2-3b-instruct \
  LLM_TOLERATION="nvidia.com/gpu" \
  SAFETY=llama-guard-3-8b \
  SAFETY_TOLERATION="nvidia.com/gpu"
```

Notes:

- The namespace is created automatically; you are prompted for the Hugging Face token.
- Model downloads take **10–30 minutes** depending on model size.
- `make init-config` / `make configure-keys` create and fill a `rag_values.yml` if you prefer configuring through a file instead of flags.

Monitor and verify:

```bash
oc get pods -n llama-stack-rag                    # all pods Running/Completed
oc get pods -n llama-stack-rag -l component=predictor   # KServe predictors 2/2 (or 3/3)
oc get routes -n llama-stack-rag                  # open the UI route
make monitor NAMESPACE=llama-stack-rag            # or use the helper target
```

To remove the deployment:

```bash
helm uninstall rag -n llama-stack-rag
```

---

## Post-deployment: adding knowledge

1. **Upload documents via the UI** — open the *Upload Documents* page, select or create a vector database, and upload PDF/DOCX/TXT/CSV files. Files are embedded and become queryable immediately.
2. **Bulk ingestion** — the `notebooks/data-ingestion-pipeline.ipynb` notebook and the `ingestion-service/` container walk through the Kubeflow pipeline that pulls documents from an S3 bucket, cleans, chunks and embeds them into pgvector.
3. **Suggested questions** — set `RAG_QUESTION_SUGGESTIONS` (see section 1) keyed by your vector-database names, or edit `deploy/helm/rag/templates/configmap-suggested-questions.yaml` for Helm deployments.
4. **New sample documents** — the three FantaCo PDFs under `notebooks/` (IT Handbook, Sales FAQ, Employee Onboarding Guide) can be uploaded as-is to try the pipeline with realistic content.

## Troubleshooting

| Symptom | Likely cause and fix |
|---------|----------------------|
| Predictor pods stuck `0/2` | Model still downloading, or GPU toleration wrong — check `oc logs <predictor-pod>` and your `LLM_TOLERATION` |
| `llamastack` pod restarts | Model server not reachable yet; it starts only after all predictors are ready |
| 401/403 from model downloads | Hugging Face token missing or lacks Meta Llama access |
| UI shows "connection refused" to :8321 | Llama Stack service not up yet — `oc get svc -n llama-stack-rag` and re-check the route |
| Suggested questions missing | `RAG_QUESTION_SUGGESTIONS` JSON invalid — the UI logs a warning; validate with `echo $RAG_QUESTION_SUGGESTIONS \| jq .` |
| Demo mode not active | Env var must be set before Streamlit starts; check the yellow "Demo mode" badge in the header |
