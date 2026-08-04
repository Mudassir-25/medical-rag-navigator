const API_BASE = "/api";

const docList = document.getElementById("doc-list");
const ingestDirBtn = document.getElementById("ingest-dir-btn");
const uploadDrop = document.getElementById("upload-drop");
const fileInput = document.getElementById("file-input");
const statusLlm = document.getElementById("status-llm");
const statusEmbed = document.getElementById("status-embed");
const questionInput = document.getElementById("question-input");
const askBtn = document.getElementById("ask-btn");
const results = document.getElementById("results");

async function fetchJSON(url, options) {
  const resp = await fetch(url, options);
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new Error(data.detail || `Request failed (${resp.status})`);
  }
  return data;
}

async function loadStatus() {
  try {
    const health = await fetchJSON(`${API_BASE}/health`);
    statusLlm.textContent = health.llm_provider;
    statusEmbed.textContent = health.embedding_model;
  } catch (e) {
    statusLlm.textContent = "unreachable";
  }
}

async function loadDocuments() {
  docList.innerHTML = `<div class="empty-hint">Loading…</div>`;
  try {
    const docs = await fetchJSON(`${API_BASE}/documents`);
    if (docs.length === 0) {
      docList.innerHTML = `<div class="empty-hint">No documents indexed yet.</div>`;
      return;
    }
    docList.innerHTML = docs
      .map(
        (d) => `
        <div class="doc-card">
          <div class="doc-title">${escapeHtml(d.title)}</div>
          <div class="doc-meta">${escapeHtml(d.issuing_body)} · ${d.year ?? "n.d."} · ${d.chunk_count} chunks</div>
        </div>`
      )
      .join("");
  } catch (e) {
    docList.innerHTML = `<div class="empty-hint">Could not load documents.</div>`;
  }
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str ?? "";
  return div.innerHTML;
}

ingestDirBtn.addEventListener("click", async () => {
  ingestDirBtn.disabled = true;
  ingestDirBtn.textContent = "Indexing…";
  try {
    const res = await fetchJSON(`${API_BASE}/ingest/directory`, { method: "POST" });
    await loadDocuments();
    ingestDirBtn.textContent = `Indexed ${res.ingested.length} file(s)`;
  } catch (e) {
    ingestDirBtn.textContent = "Failed — see console";
    console.error(e);
  } finally {
    setTimeout(() => {
      ingestDirBtn.disabled = false;
      ingestDirBtn.textContent = "Index files in data/documents";
    }, 2500);
  }
});

async function uploadFiles(fileListLike) {
  const files = Array.from(fileListLike);
  if (files.length === 0) return;
  const formData = new FormData();
  files.forEach((f) => formData.append("files", f));

  uploadDrop.querySelector("span").textContent = "Uploading…";
  try {
    await fetchJSON(`${API_BASE}/ingest/upload`, { method: "POST", body: formData });
    await loadDocuments();
    uploadDrop.querySelector("span").textContent = "Drop PDF / TXT / MD, or click to choose";
  } catch (e) {
    uploadDrop.querySelector("span").textContent = "Upload failed — try again";
    console.error(e);
  }
}

uploadDrop.addEventListener("click", () => fileInput.click());
fileInput.addEventListener("change", (e) => uploadFiles(e.target.files));
["dragover", "dragenter"].forEach((evt) =>
  uploadDrop.addEventListener(evt, (e) => {
    e.preventDefault();
    uploadDrop.classList.add("dragover");
  })
);
["dragleave", "drop"].forEach((evt) =>
  uploadDrop.addEventListener(evt, (e) => {
    e.preventDefault();
    uploadDrop.classList.remove("dragover");
  })
);
uploadDrop.addEventListener("drop", (e) => uploadFiles(e.dataTransfer.files));

function renderCitedAnswer(answer, citations) {
  const tagPattern = /\[(S\d+(?:,\s*S\d+)*)\]/g;
  return escapeHtml(answer).replace(tagPattern, (match) => {
    return `<span class="cite-tag">${match}</span>`;
  });
}

function essBar(label, value) {
  const pct = Math.round(value * 100);
  return `
    <div class="ess-bar-row">
      <span>${label}</span>
      <div class="ess-bar-track"><div class="ess-bar-fill" style="width:${pct}%"></div></div>
      <span class="ess-bar-value">${pct}%</span>
    </div>`;
}

function renderResult(data) {
  const c = data.confidence;
  const audits = data.sentence_audits
    .map((a) => {
      const dotClass = a.cited_sources.length === 0 ? "uncited" : a.verified ? "verified" : "unverified";
      const label =
        a.cited_sources.length === 0
          ? "no citation"
          : a.verified
          ? `verified · ${Math.round(a.similarity * 100)}% match`
          : `unverified · ${Math.round(a.similarity * 100)}% match`;
      return `
        <div class="audit-row">
          <span class="audit-dot ${dotClass}"></span>
          <span class="audit-text"><strong>${label}</strong> — ${escapeHtml(a.sentence)}</span>
        </div>`;
    })
    .join("");

  const citations = data.citations
    .map(
      (cit) => `
      <div class="citation-item">
        <div class="cite-head">
          <span><span class="cite-tag-label">[${cit.tag}]</span> <span class="cite-source">${escapeHtml(cit.title)} — ${escapeHtml(cit.issuing_body)}, ${cit.year ?? "n.d."}</span></span>
          <span class="cite-sim">${Math.round(cit.similarity * 100)}% relevance</span>
        </div>
        <div class="cite-excerpt">${escapeHtml(cit.excerpt)}</div>
      </div>`
    )
    .join("");

  const conflicts = data.conflicts.length
    ? `
      <div class="section-heading">Guideline conflicts detected (${data.conflicts.length})</div>
      ${data.conflicts
        .map(
          (cf) => `
        <div class="conflict-card">
          <div class="conflict-title">Possible disagreement between sources</div>
          <div class="conflict-sources">${escapeHtml(cf.source_a)} vs. ${escapeHtml(cf.source_b)} — ${escapeHtml(cf.reason)}</div>
          <div class="conflict-excerpts">
            <div>${escapeHtml(cf.excerpt_a)}</div>
            <div>${escapeHtml(cf.excerpt_b)}</div>
          </div>
        </div>`
        )
        .join("")}
    `
    : "";

  const card = document.createElement("div");
  card.className = "result-card";
  card.innerHTML = `
    <div class="result-question">Q · ${escapeHtml(data.question)}</div>
    <div class="result-answer">${renderCitedAnswer(data.answer, data.citations)}</div>

    <div class="ess-block">
      <div class="ess-header">
        <span class="ess-score">${Math.round(c.overall * 100)}</span>
        <span class="ess-band band-${c.band}">${c.band} confidence</span>
        <span class="ess-label">Evidence Strength Score</span>
      </div>
      <div class="ess-bars">
        ${essBar("Retrieval strength", c.retrieval_strength)}
        ${essBar("Source agreement", c.source_agreement)}
        ${essBar("Citation coverage", c.citation_coverage)}
        ${essBar("Recency", c.recency)}
      </div>
    </div>

    ${conflicts}

    <div class="section-heading">Sentence-level citation audit</div>
    ${audits}

    <div class="section-heading">Sources consulted</div>
    ${citations}
  `;
  results.prepend(card);
}

async function askQuestion() {
  const question = questionInput.value.trim();
  if (!question) return;

  askBtn.disabled = true;
  askBtn.textContent = "Thinking…";

  const loadingEl = document.createElement("div");
  loadingEl.className = "loading-line";
  loadingEl.textContent = "Retrieving passages, synthesizing, and auditing citations…";
  results.prepend(loadingEl);

  try {
    const data = await fetchJSON(`${API_BASE}/query`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });
    loadingEl.remove();
    renderResult(data);
  } catch (e) {
    loadingEl.remove();
    const err = document.createElement("div");
    err.className = "error-banner";
    err.textContent = e.message;
    results.prepend(err);
  } finally {
    askBtn.disabled = false;
    askBtn.textContent = "Ask";
  }
}

askBtn.addEventListener("click", askQuestion);
questionInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
    askQuestion();
  }
});

loadStatus();
loadDocuments();
