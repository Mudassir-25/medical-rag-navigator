# Healthcare Knowledge Navigator

A retrieval-augmented assistant for clinical guidelines and research documents,
built around one idea: **a fluent answer with a confident-sounding citation is
not the same thing as a correct one.** Most of this project exists to close
that gap instead of papering over it.

> ⚕️ **This is an educational / decision-support demo.** It is not a medical
> device, has not been validated for clinical use, and must never replace
> professional judgment, institutional protocols, or reading the primary
> source guideline. The sample documents included are illustrative, not
> authoritative clinical references.

## What makes this different from a standard "chat with your PDFs" RAG app

- **Evidence Strength Score (ESS), not a single opaque confidence number.**
  Every answer is scored on four independently visible factors — retrieval
  strength, source agreement, citation coverage, and recency — so a clinician
  can see *why* the system is or isn't confident, not just trust a percentage.
- **Citation Auditor.** The system doesn't trust its own citations. After an
  answer is generated, each sentence's claimed source is independently
  re-checked by measuring semantic similarity between the sentence and the
  passage it cites. Unsupported citations are flagged in the UI, not hidden.
- **Guideline Conflict Detector.** Clinical guidelines genuinely disagree with
  each other across issuing bodies and years. Instead of silently blending
  contradictory sources into one smooth paragraph, the system detects when two
  retrieved passages address the same topic but disagree (opposite
  recommendation, or different numeric thresholds/dosages) and surfaces both
  side by side.
- **Works fully offline, zero API keys, by default.** Embeddings run locally
  via `fastembed` (ONNX runtime — no PyTorch, no GPU, ~150MB install). With no
  LLM configured, answers are still generated — extractively, from the most
  relevant sourced sentences — so the tool is usable the moment it's cloned.
  Point it at a local Ollama model or the OpenAI API later, if you want.

## Architecture

```
frontend/            Vanilla HTML/CSS/JS UI — no framework, no build step.
                      Served directly by the backend.

backend/app/
  ingestion/          Load PDFs/TXT/MD, chunk into overlapping passages.
  retrieval/          Local embeddings (fastembed) + ChromaDB vector store.
  synthesis/
    llm_client.py       Pluggable: Ollama / OpenAI / offline extractive.
    citation_auditor.py Re-verifies every citation the answer makes.
    conflict_detector.py Flags disagreeing guidelines instead of blending them.
    confidence_engine.py Computes the Evidence Strength Score.
  api/routes.py        FastAPI endpoints tying it all together.
  main.py               App entry point.

backend/data/documents/  Drop your own PDFs/TXT/MD here. Three original
                          sample guideline documents are included, one pair
                          deliberately written to disagree, to demonstrate
                          the conflict detector out of the box.
```

No LangChain, no hosted vector database, no separate frontend build
pipeline. Every moving part is something you can open and read in five
minutes.

## Quickstart

Full step-by-step instructions (including OS-specific package manager
commands) are in:

- **macOS:** [`SETUP_MAC.md`](./SETUP_MAC.md)
- **Windows:** [`SETUP_WINDOWS.md`](./SETUP_WINDOWS.md)

The short version, once dependencies are installed:

```bash
cd backend
python ../scripts/ingest.py   # indexes the sample guideline documents
uvicorn app.main:app --reload
```

Then open **http://localhost:8000** in a browser.

## Using it

1. On first run, click **"Index files in data/documents"** in the sidebar (or
   run `scripts/ingest.py`) to index the three included sample guidelines.
2. Ask a question, e.g. *"What is the first-line pharmacologic therapy for
   hypertension?"* — the two sample hypertension guidelines deliberately
   disagree on beta-blockers as first-line therapy and on the systolic
   target, so you should see a conflict flag and a lower Evidence Strength
   Score than a question with clean agreement, e.g. *"What is the initial
   drug of choice for newly diagnosed type 2 diabetes?"*
3. Drag your own PDFs/TXT/MD files onto the upload area to add real
   documents. Everything stays local unless you configure a cloud LLM
   provider.

## Configuring an LLM (optional)

By default `LLM_PROVIDER=none` — answers are built extractively from
retrieved text, with no external calls at all. To get more fluent,
synthesized answers:

- **Local & private:** install [Ollama](https://ollama.com), run
  `ollama pull llama3.1`, then set `LLM_PROVIDER=ollama` in `backend/.env`.
- **Cloud:** set `LLM_PROVIDER=openai` and `OPENAI_API_KEY=...` in
  `backend/.env`.

See `backend/.env.example` for every option.

## Security & data handling notes

- All dependencies are established, actively maintained libraries (FastAPI,
  ChromaDB, fastembed, pypdf) with no unnecessary transitive dependencies.
- Embeddings and the vector store run entirely on your machine. Document text
  never leaves your machine unless you explicitly enable the OpenAI provider.
- ChromaDB telemetry is disabled in code (`anonymized_telemetry=False`).
- The API only accepts `.pdf`, `.txt`, and `.md` uploads and rejects anything
  else before it touches the parser.
- This is a demo/reference implementation. Before using it with real patient
  data or in any clinical workflow, it would need a security review,
  authentication/access control (there is currently none — it's designed for
  local single-user use), and validation appropriate to your setting.

## License

MIT — see [`LICENSE`](./LICENSE). Sample guideline documents in
`backend/data/documents/` are original text written for this project,
provided for demonstration only and not for clinical use.
