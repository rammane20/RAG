"use strict";

const API_BASE = "/api";
let currentMode = "hybrid";
let allDocuments = [];
let docTypeFilter = "all";

const SUGGESTED_QUESTIONS = [
  { label: "Vacation days (HR)", q: "How many paid vacation days do full-time employees get?" },
  { label: "Password policy (IT)", q: "What are the minimum password length and rotation rules?" },
  { label: "Discount approvals (Sales)", q: "Who approves a customer discount above 20%?" },
  { label: "PO threshold (Procurement)", q: "Above what dollar threshold is a formal Purchase Order mandatory?" },
  { label: "CloudSync Mac (DOCX)", q: "How do I install CloudSync on a Mac?" },
  { label: "Service Desk (TXT)", q: "What extension is the Service Desk?" },
  { label: "Unanswerable test", q: "What is FantaCo's stock ticker symbol and Q4 revenue?", warn: true },
];

const GALLERY_ITEMS = [
  { src: "/assets/hero-hybrid-rag.jpg", title: "Hybrid RAG Fusion Concept", note: "Custom generated brand illustration", cat: "new" },
  { src: "/assets/security-guardrail.jpg", title: "Data-Only Guardrail", note: "Prompt-injection isolation visual", cat: "new" },
  { src: "/assets/eval-analytics.jpg", title: "Evaluation Analytics", note: "Benchmark comparison visual", cat: "new" },
  { src: "/assets/hybrid-rag-architecture.svg", title: "Hybrid RAG Pipeline SVG", note: "Synced ChromaDB + BM25 + RRF diagram", cat: "arch" },
  { src: "/assets/rag-architecture.png", title: "Upstream Architecture", note: "rammane20/RAG reference diagram", cat: "arch" },
  { src: "/assets/psql-pgvector-1.png", title: "Vector Store Reference", note: "Upstream pgvector database view", cat: "arch" },
  { src: "/assets/rag-ui-1.png", title: "Legacy Dark UI", note: "Upstream UI before redesign", cat: "legacy" },
  { src: "/assets/rag-ui-2.png", title: "Upstream Upload Flow", note: "Document upload screen", cat: "legacy" },
  { src: "/assets/rag-ui-3.png", title: "Upstream RAG Results", note: "Search results snapshot", cat: "legacy" },
  { src: "/assets/rag-ui-4.png", title: "Upstream Inspect View", note: "Vector DB inspection view", cat: "legacy" },
  { src: "/assets/rag-ui-5.png", title: "Upstream Chat Session", note: "Legacy chat interface", cat: "legacy" },
  { src: "/assets/Llama-UI.png", title: "Llama Stack UI Overview", note: "Upstream playground screenshot", cat: "legacy" },
];

const syncPill = document.getElementById("syncPill");
const statsPill = document.getElementById("statsPill");
const llmBadge = document.getElementById("llmBadge");
const kpiDocs = document.getElementById("kpiDocs");
const kpiChunks = document.getElementById("kpiChunks");
const kpiHit = document.getElementById("kpiHit");
const kpiMrr = document.getElementById("kpiMrr");
const noticeBanner = document.getElementById("noticeBanner");
const chatMessages = document.getElementById("chatMessages");
const askForm = document.getElementById("askForm");
const askBtn = document.getElementById("askBtn");
const questionInput = document.getElementById("questionInput");
const topKRange = document.getElementById("topKRange");
const topKValue = document.getElementById("topKValue");
const clearChatBtn = document.getElementById("clearChatBtn");
const uploadForm = document.getElementById("uploadForm");
const uploadBtn = document.getElementById("uploadBtn");
const fileInput = document.getElementById("fileInput");
const dropZone = document.getElementById("dropZone");
const uploadFeedback = document.getElementById("uploadFeedback");
const docsList = document.getElementById("docsList");
const docSearchInput = document.getElementById("docSearchInput");
const refreshDocsBtn = document.getElementById("refreshDocsBtn");
const evalMetaChips = document.getElementById("evalMetaChips");
const evalCharts = document.getElementById("evalCharts");
const evalTableWrap = document.getElementById("evalTableWrap");
const galleryGrid = document.getElementById("galleryGrid");
const lightbox = document.getElementById("lightbox");
const lightboxImg = document.getElementById("lightboxImg");
const lightboxCaption = document.getElementById("lightboxCaption");
const lightboxClose = document.getElementById("lightboxClose");
const themeToggleBtn = document.getElementById("themeToggleBtn");
const themeIcon = document.getElementById("themeIcon");

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
}

function inferDomain(filename) {
  const low = filename.toLowerCase();
  if (low.includes("onboarding") || low.includes("hr-benefits")) return "HR";
  if (low.includes("it-handbook")) return "IT";
  if (low.includes("sales")) return "Sales";
  if (low.includes("procurement")) return "Procurement";
  if (low.includes("contract") || low.includes("legal")) return "Legal";
  if (low.includes("cloudsync") || low.includes("techgear")) return "Tech Support";
  if (low.includes("quick-reference")) return "Reference";
  return "General";
}

function showNotice(msg) {
  noticeBanner.textContent = msg;
  noticeBanner.classList.remove("hidden");
}

function showFeedback(msg, isError) {
  uploadFeedback.textContent = msg;
  uploadFeedback.className = `feedback ${isError ? "feedback-err" : "feedback-ok"}`;
}

// Theme toggle
function applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  themeIcon.textContent = theme === "dark" ? "☀" : "☾";
  try {
    localStorage.setItem("hrag_theme", theme);
  } catch {}
}
applyTheme((() => {
  try { return localStorage.getItem("hrag_theme") || "light"; } catch { return "light"; }
})());
themeToggleBtn.addEventListener("click", () => {
  const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
  applyTheme(next);
});

// Tabs
document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    const target = btn.dataset.tab;
    document.querySelectorAll(".tab").forEach((t) => {
      const active = t === btn;
      t.classList.toggle("active", active);
      t.setAttribute("aria-selected", active ? "true" : "false");
    });
    document.querySelectorAll(".panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${target}`));
    if (target === "docs") loadDocuments();
  });
});

// Retrieval controls
document.querySelectorAll(".mode-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    currentMode = btn.dataset.mode;
    document.querySelectorAll(".mode-btn").forEach((b) => b.classList.toggle("active", b === btn));
  });
});
topKRange.addEventListener("input", () => { topKValue.textContent = topKRange.value; });
clearChatBtn.addEventListener("click", () => {
  chatMessages.textContent = "";
  const empty = el("div", "empty-state");
  empty.appendChild(el("h3", "", "Conversation cleared"));
  empty.appendChild(el("p", "", "Click a suggested question or type a new prompt below."));
  chatMessages.appendChild(empty);
});

// Suggested chips
const suggestedChips = document.getElementById("suggestedChips");
SUGGESTED_QUESTIONS.forEach((item) => {
  const btn = el("button", `q-chip ${item.warn ? "q-chip-warn" : ""}`, item.label);
  btn.type = "button";
  btn.addEventListener("click", () => {
    questionInput.value = item.q;
    askForm.requestSubmit();
  });
  suggestedChips.appendChild(btn);
});

async function apiFetch(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options);
  let data = null;
  try { data = await res.json(); } catch { data = { detail: `HTTP ${res.status}` }; }
  if (!res.ok) throw new Error(data?.detail || `Request failed (HTTP ${res.status})`);
  return data;
}

async function loadHealth() {
  try {
    const data = await apiFetch("/health");
    syncPill.textContent = data.chroma_bm25_in_sync ? "ChromaDB & BM25 In Sync" : "Index Drift";
    syncPill.className = `pill ${data.chroma_bm25_in_sync ? "pill-ok" : "pill-warn"}`;
    statsPill.textContent = `${data.total_documents} doc(s) · ${data.total_chunks} chunk(s)`;
    llmBadge.textContent = `LLM: ${data.llm_provider} (${data.llm_model})`;
    kpiDocs.textContent = String(data.total_documents);
    kpiChunks.textContent = String(data.total_chunks);
  } catch (err) {
    syncPill.textContent = "Backend Offline";
    syncPill.className = "pill pill-warn";
    showNotice(`Could not connect to ${API_BASE}/health: ${err.message}`);
  }
}

function appendMessage(role, text, metaText, citations) {
  const empty = chatMessages.querySelector(".empty-state");
  if (empty) empty.remove();

  const wrap = el("div", `msg msg-${role}`);
  wrap.appendChild(el("p", "msg-text", text));

  if (metaText || role === "assistant") {
    const foot = el("div", "msg-footer");
    foot.appendChild(el("div", "msg-meta", metaText || ""));
    if (role === "assistant") {
      const copyBtn = el("button", "copy-btn", "Copy");
      copyBtn.type = "button";
      copyBtn.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(text);
          copyBtn.textContent = "Copied";
          setTimeout(() => { copyBtn.textContent = "Copy"; }, 1200);
        } catch {}
      });
      foot.appendChild(copyBtn);
    }
    wrap.appendChild(foot);
  }

  if (Array.isArray(citations) && citations.length > 0) {
    const box = el("div", "citations");
    citations.forEach((cit) => {
      const card = el("div", "citation");
      const head = el("div", "citation-head");
      head.appendChild(el("span", "", cit.filename));
      if (cit.page !== null && cit.page !== undefined) {
        head.appendChild(el("span", "chip", `p.${cit.page}`));
      }
      head.appendChild(el("span", "chip", cit.chunk_id));
      head.appendChild(el("span", "chip", `score ${Number(cit.score).toFixed(4)}`));
      card.appendChild(head);
      card.appendChild(el("p", "citation-snippet", cit.snippet));
      box.appendChild(card);
    });
    wrap.appendChild(box);
  }

  chatMessages.appendChild(wrap);
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

askForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = questionInput.value.trim();
  if (!question) return;

  appendMessage("user", question, null, null);
  questionInput.value = "";
  askBtn.disabled = true;
  try {
    const data = await apiFetch("/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, mode: currentMode, top_k: Number(topKRange.value) }),
    });
    const meta = `mode: ${data.mode} · retrieved: ${data.retrieved_count} · ${data.latency_ms} ms · ${data.provider}/${data.model}`;
    appendMessage("assistant", data.answer, meta, data.citations || []);
  } catch (err) {
    appendMessage("assistant", `Error: ${err.message}`, null, null);
  } finally {
    askBtn.disabled = false;
    questionInput.focus();
  }
});

// Documents filter & list
function renderDocuments() {
  docsList.textContent = "";
  const query = (docSearchInput.value || "").trim().toLowerCase();
  const filtered = allDocuments.filter((doc) => {
    const typeOk = docTypeFilter === "all" || doc.file_type === docTypeFilter;
    const domain = inferDomain(doc.filename).toLowerCase();
    const searchOk = !query || doc.filename.toLowerCase().includes(query) || domain.includes(query);
    return typeOk && searchOk;
  });

  if (filtered.length === 0) {
    docsList.appendChild(el("p", "muted", allDocuments.length ? "No documents match your filter." : "No documents indexed yet."));
    return;
  }

  filtered.forEach((doc) => {
    const row = el("div", "doc-row");
    const info = el("div");
    info.appendChild(el("div", "doc-name", doc.filename));
    const meta = el("div", "doc-meta");
    meta.appendChild(el("span", "domain-badge", inferDomain(doc.filename)));
    const kb = (doc.size_bytes / 1024).toFixed(1);
    meta.appendChild(el("span", "", `${doc.file_type.toUpperCase()} · ${kb} KB · ${doc.chunk_count} chunk(s) · ${doc.doc_id}`));
    info.appendChild(meta);

    const delBtn = el("button", "btn btn-danger btn-sm", "Delete");
    delBtn.addEventListener("click", async () => {
      delBtn.disabled = true;
      try {
        await apiFetch(`/documents/${encodeURIComponent(doc.doc_id)}`, { method: "DELETE" });
        await loadDocuments();
        await loadHealth();
      } catch (err) {
        showFeedback(`Delete failed: ${err.message}`, true);
        delBtn.disabled = false;
      }
    });
    row.appendChild(info);
    row.appendChild(delBtn);
    docsList.appendChild(row);
  });
}

async function loadDocuments() {
  try {
    const data = await apiFetch("/documents");
    allDocuments = data.documents || [];
    kpiDocs.textContent = String(data.total_documents);
    kpiChunks.textContent = String(data.total_chunks);
    statsPill.textContent = `${data.total_documents} doc(s) · ${data.total_chunks} chunk(s)`;
    renderDocuments();
  } catch (err) {
    docsList.textContent = "";
    docsList.appendChild(el("p", "muted", `Could not load documents: ${err.message}`));
  }
}

docSearchInput.addEventListener("input", renderDocuments);
document.querySelectorAll("#docTypeFilters .filter-pill").forEach((pill) => {
  pill.addEventListener("click", () => {
    docTypeFilter = pill.dataset.type;
    document.querySelectorAll("#docTypeFilters .filter-pill").forEach((p) => p.classList.toggle("active", p === pill));
    renderDocuments();
  });
});

// Drag and drop
["dragenter", "dragover"].forEach((evt) => {
  dropZone.addEventListener(evt, (e) => { e.preventDefault(); dropZone.classList.add("dragover"); });
});
["dragleave", "drop"].forEach((evt) => {
  dropZone.addEventListener(evt, (e) => { e.preventDefault(); dropZone.classList.remove("dragover"); });
});
dropZone.addEventListener("drop", (e) => {
  if (e.dataTransfer?.files?.length) fileInput.files = e.dataTransfer.files;
});

uploadForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const file = fileInput.files?.[0];
  if (!file) { showFeedback("Please choose a .pdf, .docx, or .txt file first.", true); return; }

  uploadBtn.disabled = true;
  const formData = new FormData();
  formData.append("file", file);
  try {
    const result = await apiFetch("/upload", { method: "POST", body: formData });
    showFeedback(result.message, false);
    fileInput.value = "";
    await loadDocuments();
    await loadHealth();
  } catch (err) {
    showFeedback(err.message, true);
  } finally {
    uploadBtn.disabled = false;
  }
});
refreshDocsBtn.addEventListener("click", loadDocuments);

// Evaluation dashboard (real data only)
function buildChartCard(title, metricKey, summary, maxVal, unit) {
  const card = el("div", "card");
  card.appendChild(el("h2", "", title));
  const row = el("div", "chart-row");
  ["bm25", "vector", "hybrid"].forEach((mode) => {
    const val = Number(summary[mode]?.[metricKey] ?? 0);
    const pct = maxVal > 0 ? Math.min(100, (val / maxVal) * 100) : 0;
    const item = el("div", "chart-item");
    const head = el("div", "chart-head");
    head.appendChild(el("span", "", mode.toUpperCase()));
    head.appendChild(el("span", "", `${unit === "ms" ? val.toFixed(2) + " ms" : val.toFixed(4)}`));
    const track = el("div", "bar-track");
    const fill = el("div", `bar-fill bar-${mode}`);
    fill.style.width = `${pct.toFixed(1)}%`;
    track.appendChild(fill);
    item.appendChild(head);
    item.appendChild(track);
    row.appendChild(item);
  });
  card.appendChild(row);
  return card;
}

async function loadEvaluation() {
  let report = null;
  try {
    const res = await fetch("/data/eval_report.json");
    if (res.ok) report = await res.json();
  } catch {}
  if (!report) {
    try {
      const apiRes = await apiFetch("/metrics");
      if (apiRes.available) report = apiRes;
    } catch {}
  }

  evalCharts.textContent = "";
  evalMetaChips.textContent = "";
  evalTableWrap.textContent = "";

  if (!report || !report.summary) {
    evalTableWrap.appendChild(el("p", "muted", "No measured evaluation report found yet. Run `python -m eval.evaluate --mode all --embedder real`."));
    return;
  }

  const meta = report.metadata || {};
  const s = report.summary;
  if (s.hybrid) {
    kpiHit.textContent = Number(s.hybrid.hit_rate_at_5).toFixed(4);
    kpiMrr.textContent = Number(s.hybrid.mrr_at_5).toFixed(4);
  }
  [
    `${meta.total_questions || 30} questions`,
    `${meta.total_chunks || "?"} eval chunks`,
    `Embedder: ${meta.embedding_model || "all-MiniLM-L6-v2"}`,
    `LLM: ${meta.llm_provider || "mock"}`,
  ].forEach((txt) => evalMetaChips.appendChild(el("span", "badge", txt)));

  const maxLat = Math.max(
    s.bm25?.avg_retrieval_ms || 1,
    s.vector?.avg_retrieval_ms || 1,
    s.hybrid?.avg_retrieval_ms || 1,
    1
  );
  evalCharts.appendChild(buildChartCard("Hit Rate @ 5 (higher is better)", "hit_rate_at_5", s, 1.0, ""));
  evalCharts.appendChild(buildChartCard("MRR @ 5 (higher is better)", "mrr_at_5", s, 1.0, ""));
  evalCharts.appendChild(buildChartCard("Unanswerable Refusal Rate", "unanswerable_refusal_rate", s, 1.0, ""));
  evalCharts.appendChild(buildChartCard("Avg Retrieval Latency (ms, lower is faster)", "avg_retrieval_ms", s, maxLat, "ms"));

  const table = el("table", "eval-table");
  const thead = el("thead");
  const hr = el("tr");
  ["Mode", "Hit@5", "MRR@5", "Refusal Rate", "Avg Retrieval (ms)", "P95 Retrieval (ms)", "Avg E2E (ms)"].forEach((h) => hr.appendChild(el("th", "", h)));
  thead.appendChild(hr);
  table.appendChild(thead);
  const tbody = el("tbody");
  ["bm25", "vector", "hybrid"].forEach((mode) => {
    const row = s[mode];
    if (!row) return;
    const tr = el("tr");
    tr.appendChild(el("td", "", mode.toUpperCase()));
    tr.appendChild(el("td", "", Number(row.hit_rate_at_5).toFixed(4)));
    tr.appendChild(el("td", "", Number(row.mrr_at_5).toFixed(4)));
    tr.appendChild(el("td", "", Number(row.unanswerable_refusal_rate).toFixed(4)));
    tr.appendChild(el("td", "", Number(row.avg_retrieval_ms).toFixed(2)));
    tr.appendChild(el("td", "", Number(row.p95_retrieval_ms).toFixed(2)));
    tr.appendChild(el("td", "", Number(row.avg_e2e_ms).toFixed(2)));
    tbody.appendChild(tr);
  });
  table.appendChild(tbody);
  evalTableWrap.appendChild(table);
}

// Gallery + lightbox
function openLightbox(src, caption) {
  lightboxImg.src = src;
  lightboxImg.alt = caption;
  lightboxCaption.textContent = caption;
  lightbox.classList.remove("hidden");
}
lightboxClose.addEventListener("click", () => lightbox.classList.add("hidden"));
lightbox.addEventListener("click", (e) => { if (e.target === lightbox) lightbox.classList.add("hidden"); });
document.addEventListener("keydown", (e) => { if (e.key === "Escape") lightbox.classList.add("hidden"); });

document.querySelectorAll(".zoomable").forEach((img) => {
  img.addEventListener("click", () => openLightbox(img.src, img.alt));
});

function renderGallery(category) {
  galleryGrid.textContent = "";
  const items = category === "all" ? GALLERY_ITEMS : GALLERY_ITEMS.filter((i) => i.cat === category);
  items.forEach((item) => {
    const fig = el("figure", "card visual-card");
    const img = el("img");
    img.src = item.src;
    img.alt = item.title;
    img.loading = "lazy";
    const cap = el("figcaption");
    cap.appendChild(el("strong", "", item.title));
    cap.appendChild(el("span", "", item.note));
    fig.appendChild(img);
    fig.appendChild(cap);
    fig.addEventListener("click", () => openLightbox(item.src, `${item.title} — ${item.note}`));
    galleryGrid.appendChild(fig);
  });
}

document.querySelectorAll("#galleryFilters .filter-pill").forEach((pill) => {
  pill.addEventListener("click", () => {
    document.querySelectorAll("#galleryFilters .filter-pill").forEach((p) => p.classList.toggle("active", p === pill));
    renderGallery(pill.dataset.cat);
  });
});

renderGallery("all");
loadHealth();
loadDocuments();
loadEvaluation();
