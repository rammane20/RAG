<!-- omit from toc -->
# Centralize company knowledge with an Enterprise RAG Chatbot

[![GitHub release](https://img.shields.io/github/v/release/rh-ai-quickstart/RAG)](https://github.com/rh-ai-quickstart/RAG/releases)
[![Quay.io](https://img.shields.io/badge/quay.io-llamastack--dist--ui-blue)](https://quay.io/repository/rh-ai-quickstart/llamastack-dist-ui)

> **Created by [Rammane](https://github.com/rammane20) — my first end-to-end AI project.**

Use retrieval-augmented generation (RAG) to enhance large language models with specialized data sources for more accurate and context-aware responses.

<!-- omit from toc -->
## About this project

I built this project as my first complete AI application: an enterprise RAG chatbot called **FantaCo Assist** that connects employees to internal HR, IT, sales and procurement documentation through a single chat interface. I designed the product identity and the user experience myself, and I wrote the deployment documentation included in this README.

What I created for this project:

- **Minimalist UI redesign** — my own "FantaCo Assist" design system, inspired by clean minimal landing-page layouts: a white canvas, a soft `#F5F7FA` welcome hero with a green highlighted headline, one green accent (`#4CAF4F`) on buttons and links, near-black headings, gray body text, hairline borders, rounded feature cards, a dark footer strip and zero icon clutter. Branded header and footer on every page, improved greeting, chat input placeholder and default system prompt. All branding and design tokens live in one file I wrote: `frontend/llama_stack_ui/distribution/ui/modules/branding.py`, with the Streamlit theme tokens in `frontend/.streamlit/config.toml`.
- **Demo mode** — I added a stubbed backend so the complete UI runs without a Llama Stack server, GPU or models: `RAG_DEMO_MODE=1` serves canned FantaCo knowledge, simulated streaming answers and three sample document collections. See the [Quick start](#quick-start-run-the-ui-in-demo-mode) below.
- **More sample knowledge** — three new FantaCo documents I authored for the knowledge base: `notebooks/it/FantaCo-IT-Handbook.pdf`, `notebooks/sales/FantaCo-Sales-FAQ.pdf` and `notebooks/hr/FantaCo-Employee-Onboarding-Guide.pdf` (their contents match the demo-mode answers, so the demo is grounded in the same material).
- **Deployment guide** — I documented every way to run this project (demo mode, local containers, OpenShift with a remote LLM, full OpenShift install) directly in this README, under [Deployment options](#deployment-options).

This project is built on top of the open-source [rh-ai-quickstart/RAG](https://github.com/rh-ai-quickstart/RAG) quickstart: the architecture, ingestion pipeline, Helm chart and evaluations come from upstream, while the branding, demo mode, sample documents and documentation are my own work.

<!-- omit from toc -->
## Table of Contents
- [About this project](#about-this-project)
- [Quick start: run the UI in demo mode](#quick-start-run-the-ui-in-demo-mode)
- [Detailed description](#detailed-description)
  - [Architecture diagrams](#architecture-diagrams)
- [Requirements](#requirements)
  - [Minimum hardware requirements](#minimum-hardware-requirements)
  - [Minimum software requirements](#minimum-software-requirements)
  - [Required user permissions](#required-user-permissions)
- [Deployment options](#deployment-options)
  - [Option 1: Demo mode (UI only)](#option-1-demo-mode-ui-only)
  - [Option 2: Local full stack with Podman Compose](#option-2-local-full-stack-with-podman-compose)
  - [Option 3: OpenShift with a remote LLM (no GPU)](#option-3-openshift-with-a-remote-llm-no-gpu)
  - [Option 4: Full OpenShift install (local models)](#option-4-full-openshift-install-local-models)
  - [Post-deployment: adding knowledge](#post-deployment-adding-knowledge)
  - [Troubleshooting](#troubleshooting)
- [Deploy](#deploy)
  - [Prerequisites](#prerequisites)
  - [Supported Models](#supported-models)
  - [Installation Steps](#installation-steps)
  - [Local Deployment](#local-deployment)
- [Tags](#tags)


## Quick start: run the UI in demo mode

No cluster, GPU or models required — the UI runs against a stubbed backend with canned FantaCo knowledge:

```bash
cd frontend
pip install streamlit pandas "llama-stack-client==0.6.0" requests streamlit-option-menu python-docx openpyxl
export RAG_DEMO_MODE=1
streamlit run llama_stack_ui/distribution/ui/app.py --server.port 8501
```

Open http://localhost:8501, pick a **Document Collection** in the sidebar (three demo collections are preloaded) and ask a suggested question, for example *"How many vacation days do I get?"*. Watch the Direct RAG flow: vector-store search results appear in the *File Search Results* expander, followed by the grounded answer with its source document.

### Optional: suggested questions (demo mode)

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

## Detailed description

See how FantaCo, a fictional large enterprise, launched a secure RAG chatbot that connects employees to internal HR, procurement, sales, and IT documentation. From policies to startup guides, employees get fast, accurate answers through a single chat interface. Advanced users can extend the experience with AI agents for deeper workflows. 

Retrieval-Augmented Generation (RAG) enhances Large Language Models (LLMs) by retrieving relevant external knowledge to improve accuracy, reduce hallucinations, and support domain-specific conversations.

This QuickStart allows users to explore the capabilities of RAG by:

- Exploring FantaCo's solution
- Uploading new documents to be embedded
- Tweaking sampling parameters to influence LLM responses
- Using custom system prompts
- Switching between simple and agent based RAG


### Architecture diagrams
![RAG System Architecture](docs/images/rag-architecture.png)

*This diagram illustrates both the ingestion pipeline for document processing and the RAG pipeline for query handling. For more details click [here](docs/rag-reference-architecture.md).*

| Layer/Component | Technology | Purpose/Description |
|-----------------|------------|---------------------|
| **Orchestration** | OpenShift AI | Container orchestration and GPU acceleration |
| **Framework** | LLaMA Stack | Standardizes core building blocks and simplifies AI application development |
| **UI Layer** | Streamlit | "FantaCo Assist" branded chatbot interface for chat-based interaction |
| **LLM** | Llama-3.2-3B-Instruct | Generates contextual responses based on retrieved documents |
| **Safety** | Safety Guardrail | Blocks harmful requests and responses for secure AI interactions |
| **Integration** | MCP Servers | Model Context Protocol servers for enhanced functionality |
| **Embedding** | all-MiniLM-L6-v2 | Converts text to vector embeddings |
| **Vector DB** | PostgreSQL + PGVector | Stores embeddings and enables semantic search |
| **Retrieval** | Vector Search | Retrieves relevant documents based on query similarity |
| **Data Ingestion** | Kubeflow Pipelines | Multi-modal data ingestion with preprocessing pipelines for cleaning, chunking, and embedding generation |
| **Storage** | S3 Bucket | Document source for enterprise content |


## Requirements 

### Minimum hardware requirements 
- 1 GPU/HPU with 24GB of VRAM for the LLM, refer to the [chart below](#supported-models)
- 1 GPU/HPU with 24GB of VRAM for the safety/shield model (optional)
- Xeon deployments: one worker node with Intel Xeon processors, Sapphire Rapids (SPR) or newer (EMR/GNR)
  - for example: m8i.8xlarge, m7i.8xlarge, r8i.8xlarge
  - vLLM requires a minimum of 16 vCPUs and 64 GB of RAM to run

### Minimum software requirements 
- OpenShift Client CLI - [oc](https://docs.redhat.com/en/documentation/openshift_container_platform/4.18/html/cli_tools/openshift-cli-oc#installing-openshift-cli)
- OpenShift Cluster 4.18+
- OpenShift AI
- Helm CLI - helm

### Required user permissions 
- Regular user permission for default deployment
- Cluster admin required for *advanced* configurations


## Deployment options

I documented every way to run this project in this single README. Pick the option that matches your goal:

| Option | Needs GPU? | Needs OpenShift? | Best for | Where |
|--------|-----------|------------------|----------|-------|
| 1. Demo mode (UI only) | No | No | Previewing the UI, sales demos, development | [Quick start](#quick-start-run-the-ui-in-demo-mode) |
| 2. Local full stack with Podman Compose | Optional | No | End-to-end local testing | [Below](#option-2-local-full-stack-with-podman-compose) |
| 3. OpenShift with a remote LLM | No | Yes | Fastest real deployment | [Below](#option-3-openshift-with-a-remote-llm-no-gpu) |
| 4. Full OpenShift install (local models) | Yes | Yes | Production-style deployment | [Deploy section](#deploy) |

### Option 1: Demo mode (UI only)

Covered in the [Quick start](#quick-start-run-the-ui-in-demo-mode) section above: no cluster, GPU or models required, with suggested-question configuration included.

### Option 2: Local full stack with Podman Compose

Runs the complete stack locally in containers: Llama Stack, PostgreSQL + pgvector, the UI and an ingestion pipeline, with either Ollama or a remote model as the LLM.

Prerequisites:

- Podman (or Docker) with Compose support
- For local inference: [Ollama](https://ollama.com) installed on the host (the Makefile can set it up for you)

Steps:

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

### Option 3: OpenShift with a remote LLM (no GPU)

The fastest real deployment: the UI and Llama Stack run on OpenShift, but inference is delegated to an OpenAI-compatible endpoint you already have (vLLM server, model gateway, hosted API). No model servers are deployed locally, so **no GPU and no Hugging Face token are needed for this path**.

Prerequisites:

- OpenShift cluster 4.18+ with OpenShift AI installed, `oc` CLI logged in
- An OpenAI-compatible endpoint URL, its API token and the model ID

Run the **Remote LLM Deployment Example** in the [Deploy](#deploy) section below (`LLM=remotellm` with `LLM_URL`, `LLM_API_TOKEN` and `LLM_ID`), then monitor with:

```bash
oc get pods -n llama-stack-rag            # wait for llamastack pod to be Running
oc get routes -n llama-stack-rag          # the UI route appears here
```

### Option 4: Full OpenShift install (local models)

Deploys vLLM model servers via KServe on your own accelerators, exactly as the [Deploy](#deploy) section below describes. Summary of what to expect:

- **Prerequisites:** OpenShift cluster 4.18+ with OpenShift AI, `oc` and `helm` CLIs, 1 GPU/HPU with 24 GB VRAM for the LLM (optional second one for the safety model), a [Hugging Face token](https://huggingface.co/settings/tokens) with access to Meta Llama models
- **Install:** follow the numbered [Installation Steps](#installation-steps) (hardware configuration, `make list-models`, `make install NAMESPACE=llama-stack-rag LLM=... LLM_TOLERATION=...`)
- **Timing:** model downloads take **10 to 30 minutes** depending on the number and size of models
- **Removal:** `helm uninstall rag -n llama-stack-rag`

### Post-deployment: adding knowledge

1. **Upload documents via the UI** — open the *Upload Documents* page, select or create a vector database, and upload PDF/DOCX/TXT/CSV files. Files are embedded and become queryable immediately.
2. **Bulk ingestion** — the `notebooks/data-ingestion-pipeline.ipynb` notebook and the `ingestion-service/` container walk through the Kubeflow pipeline that pulls documents from an S3 bucket, cleans, chunks and embeds them into pgvector.
3. **Suggested questions** — set `RAG_QUESTION_SUGGESTIONS` (see the [Quick start](#quick-start-run-the-ui-in-demo-mode)) keyed by your vector-database names, or edit `deploy/helm/rag/templates/configmap-suggested-questions.yaml` for Helm deployments.
4. **New sample documents** — the three FantaCo PDFs under `notebooks/` (IT Handbook, Sales FAQ, Employee Onboarding Guide) can be uploaded as-is to try the pipeline with realistic content.

### Troubleshooting

| Symptom | Likely cause and fix |
|---------|----------------------|
| Predictor pods stuck `0/2` | Model still downloading, or GPU toleration wrong — check `oc logs <predictor-pod>` and your `LLM_TOLERATION` |
| `llamastack` pod restarts | Model server not reachable yet; it starts only after all predictors are ready |
| 401/403 from model downloads | Hugging Face token missing or lacks Meta Llama access |
| UI shows "connection refused" to :8321 | Llama Stack service not up yet — `oc get svc -n llama-stack-rag` and re-check the route |
| Suggested questions missing | `RAG_QUESTION_SUGGESTIONS` JSON invalid — the UI logs a warning; validate with `echo $RAG_QUESTION_SUGGESTIONS \| jq .` |
| Demo mode not active | Env var must be set before Streamlit starts; check the yellow "Demo mode" badge in the header |


## Deploy

*The instructions below will deploy this quickstart to your OpenShift environment.*

*Please see the [local deployments](#local-deployment) section for additional deployment options.* 

### Prerequisites
- [huggingface-cli](https://huggingface.co/docs/huggingface_hub/guides/cli) (optional)
- [Hugging Face Token](https://huggingface.co/settings/tokens)
- Access to [Meta Llama](https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct/) model
- Access to [Meta Llama Guard](https://huggingface.co/meta-llama/Llama-Guard-3-8B/) model
- Some of the example scripts use `jq` a JSON parsing utility which you can acquire via `brew install jq`

### Supported Models

| Function    | Model Name                             | Hardware    | AWS
|-------------|----------------------------------------|-------------|-------------
| Embedding   | `all-MiniLM-L6-v2`                     | CPU/GPU/HPU |
| Generation  | `meta-llama/Llama-3.2-3B-Instruct`     | L4<br>HPU<br>Xeon | g6.2xlarge<br>N/A<br>m8i.8xlarge
| Generation  | `meta-llama/Llama-3.1-8B-Instruct`     | L4<br>HPU<br>Xeon | g6.2xlarge<br>N/A<br>m8i.8xlarge
| Generation  | `meta-llama/Meta-Llama-3-70B-Instruct` | A100 x2/HPU | p4d.24xlarge
| Safety      | `meta-llama/Llama-Guard-3-8B`          | L4/HPU      | g6.2xlarge

Note: the 70B model is NOT required for initial testing of this example. The safety/shield model `Llama-Guard-3-8B` is also optional.

### Installation Steps

1. **Clone Repository**

```bash
git clone https://github.com/rh-ai-quickstart/RAG
```

2. **Login to OpenShift**

```bash
oc login --server="<cluster-api-endpoint>" --token="sha256~XYZ"
```

3. **Hardware Configuration**

Determine what hardware acceleration is available in your cluster and configure accordingly.

**For NVIDIA GPU nodes**: If GPU nodes are tainted, find the taint key. In the example below the key for the taint is `nvidia.com/gpu`

```bash
oc get nodes -l nvidia.com/gpu.present=true -o yaml | grep -A 3 taint 
```

**For Intel Gaudi HPU nodes**: If HPU nodes are tainted, find the taint key. The taint key is typically `habana.ai/gaudi`

```bash
oc get nodes -l habana.ai/gaudi.present=true -o yaml | grep -A 3 taint 
```

The output of either command may be something like below:
```
taints:
  - effect: NoSchedule
    key: nvidia.com/gpu  # or habana.ai/gaudi for HPU
    value: "true"
```

You can work with your OpenShift cluster admin team to determine what labels and taints identify GPU-enabled or HPU-enabled worker nodes. It is also possible that all your worker nodes have accelerators therefore have no distinguishing taint.

4. **Navigate to Deployment Directory**

```bash
cd deploy/helm
```

5. **List Available Models**

```bash
make list-models
```

The above command will list the models to use in the next command:

```bash
(Output)
model: llama-3-1-8b-instruct (meta-llama/Llama-3.1-8B-Instruct)
model: llama-3-2-1b-instruct (meta-llama/Llama-3.2-1B-Instruct)
model: llama-3-2-1b-instruct-quantized (RedHatAI/Llama-3.2-1B-Instruct-quantized.w8a8)
model: llama-3-2-3b-instruct (meta-llama/Llama-3.2-3B-Instruct)
model: llama-3-3-70b-instruct (meta-llama/Llama-3.3-70B-Instruct)
model: llama-guard-3-1b (meta-llama/Llama-Guard-3-1B)
model: llama-guard-3-8b (meta-llama/Llama-Guard-3-8B)
```

The "guard" models can be used to test shields for profanity, hate speech, violence, etc.

6. **Deploy with Helm**

Use the taint key from above as the `LLM_TOLERATION` and `SAFETY_TOLERATION`. The namespace will be auto-created.

> **Note Running just `make install` from the deploy/helm directory will create a rag_values.yml file which can be edited to use in deployments.**

**GPU Deployment Examples (Default):**

To install only the RAG example, no shields:

```bash
make install NAMESPACE=llama-stack-rag LLM=llama-3-2-3b-instruct LLM_TOLERATION="nvidia.com/gpu"
```

To install both the RAG example as well as the guard model to allow for shields:

```bash
make install NAMESPACE=llama-stack-rag LLM=llama-3-2-3b-instruct LLM_TOLERATION="nvidia.com/gpu" SAFETY=llama-guard-3-8b SAFETY_TOLERATION="nvidia.com/gpu"
```

*Note: `DEVICE=gpu` is the default and can be omitted.*

**Intel Gaudi HPU Deployment Examples:**

To install only the RAG example on Intel Gaudi HPU nodes:

```bash
make install NAMESPACE=llama-stack-rag LLM=llama-3-2-3b-instruct LLM_TOLERATION="habana.ai/gaudi" DEVICE=hpu
```

To install both the RAG example and guard model on Intel Gaudi HPU nodes:

```bash
make install NAMESPACE=llama-stack-rag LLM=llama-3-2-3b-instruct LLM_TOLERATION="habana.ai/gaudi" SAFETY=llama-guard-3-8b SAFETY_TOLERATION="habana.ai/gaudi" DEVICE=hpu
```

**CPU Deployment Example:**

To install on CPU nodes only:

```bash
make install NAMESPACE=llama-stack-rag LLM=llama-3-2-3b-instruct DEVICE=cpu
```

**Xeon Deployment Example:**
To install on Xeon nodes only:

```bash
make install NAMESPACE=llama-stack-rag LLM=llama-3-2-3b-instruct DEVICE=xeon
```
- This assumes that all your worker nodes use Sapphire Rapids (SPR) or newer Intel Xeon processors.
- If you have heterogeneous worker nodes, work with your cluster administrator to identify SPR+ nodes and use taint keys, similar to the GPU and HPU deployments above, to set `LLM_TOLERATION` and `SAFETY_TOLERATION` to schedule on valid nodes.

**Simplified Commands (No Tolerations Needed):**

If you have no tainted nodes (all worker nodes have accelerators), you can use simplified commands:

```bash
# GPU deployment (default - DEVICE=gpu can be omitted)
make install NAMESPACE=llama-stack-rag LLM=llama-3-2-3b-instruct SAFETY=llama-guard-3-8b

# HPU deployment  
make install NAMESPACE=llama-stack-rag LLM=llama-3-2-3b-instruct SAFETY=llama-guard-3-8b DEVICE=hpu

# CPU deployment
make install NAMESPACE=llama-stack-rag LLM=llama-3-2-3b-instruct SAFETY=llama-guard-3-8b DEVICE=cpu

# Xeon deployment
make install NAMESPACE=llama-stack-rag LLM=llama-3-2-3b-instruct SAFETY=llama-guard-3-8b DEVICE=xeon
```

**Remote LLM Deployment Example:**

To connect to a remote LLM endpoint instead of deploying a local model, use `LLM_URL` and `LLM_API_TOKEN`:

```bash
make install NAMESPACE=llama-stack-rag \
  LLM=remotellm \
  LLM_URL=https://my-model-endpoint.example.com/v1 \
  LLM_API_TOKEN=my-api-token \
  LLM_ID=llm_model_id
```
| Parameter | Description |
|-----------|-------------|
| `LLM=remotellm` | Indicates a remote model (no local vLLM deployment) |
| `LLM_URL` | The base URL of the remote model endpoint |
| `LLM_API_TOKEN` | Authentication token for the remote endpoint |
| `LLM_ID` | The model of the llm you wish to use |

This skips local model deployment and configures LlamaStack to use the remote inference endpoint directly. No GPU or HF token is required for the LLM.

When prompted, enter your **[Hugging Face Token](https://huggingface.co/settings/tokens)**.

Note: This process may take 10 to 30 minutes depending on the number and size of models to be downloaded.

- Note: Developers can also use a remote LLM via the helm chart (see [Remote LLM Deployment Example](#installation-steps) above) or by modifying the `rag-values.yaml` file directly:

```yaml
  global:
    models:
      remotellm:
        id: meta-llama/Llama-3.3-70B-Instruct
        url: https://llm-gateway.com/v1
        apiToken: api-token
        enabled: true
```

7. **Monitor Deployment**

```bash
oc get pods -n llama-stack-rag
```

Watch for all pods to reach Running or Completed status. Key pods to watch include **predictor** in their name (these are the KServe model servers running vLLM):

```bash
oc get pods -l component=predictor
```

Look for **2/2** (or **3/3** when RAW_DEPLOYMENT=false) under the Ready column.

8. **Verify Installation**

Watch the **llamastack** pod as that one becomes available after all the model servers are up:

```bash
oc get pods -l app.kubernetes.io/name=llamastack
```

Verify all resources:

```bash
oc get pods -n llama-stack-rag
oc get svc -n llama-stack-rag
oc get routes -n llama-stack-rag
```

For detailed post-installation verification, configuration options, and usage instructions, see the [complete OpenShift deployment guide](docs/openshift_setup_guide.md).

### Local Deployment

For local development and testing, see the [Local Setup Guide](docs/local_setup_guide.md).

## Tags

* **Product:** OpenShift AI
* **Use case:** RAG
* **Business challenge:** Adopt and scale AI
