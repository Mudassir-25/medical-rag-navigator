# Setup — macOS

Tested against macOS with Apple Silicon or Intel. Estimated time: 5–10
minutes, most of it spent downloading Python packages.

## 1. Install Python 3.11+

Check what you already have:

```bash
python3 --version
```

If it's below 3.11, or missing, install via [Homebrew](https://brew.sh):

```bash
brew install python@3.11
```

## 2. Unzip the project and open a terminal there

```bash
cd ~/Downloads
unzip medical-rag-navigator.zip
cd medical-rag-navigator
```

## 3. Create and activate a virtual environment

Keeps this project's dependencies isolated from anything else on your Mac.

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
```

Your terminal prompt should now start with `(venv)`. Every command below
assumes this environment stays active — if you close the terminal, just run
`source venv/bin/activate` again from inside `backend/` before continuing.

## 4. Install dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

This installs FastAPI, ChromaDB, fastembed (local embeddings), and pypdf.
`fastembed` will also download its embedding model (~130MB) the first time
it's used — that happens automatically during the next step.

## 5. Set up configuration

```bash
cp .env.example .env
```

The defaults work out of the box with no editing required (offline mode,
no API keys). Open `.env` in any text editor later if you want to point it
at Ollama or OpenAI — see the main [README](./README.md#configuring-an-llm-optional).

## 6. Index the sample documents

```bash
python ../scripts/ingest.py
```

You should see three documents indexed. This step downloads the embedding
model on first run, so it may take a minute the first time.

## 7. Start the server

```bash
uvicorn app.main:app --reload
```

Open **http://localhost:8000** in your browser. You're running.

## Optional: local LLM via Ollama (private, no API key)

```bash
brew install ollama
ollama serve &
ollama pull llama3.1
```

Then edit `backend/.env` and set:

```
LLM_PROVIDER=ollama
```

Restart `uvicorn` (Ctrl+C, then re-run the command from step 7).

## Troubleshooting

- **`command not found: python3`** — install Python via Homebrew (step 1).
- **Port 8000 already in use** — run `uvicorn app.main:app --reload --port 8001`
  and open that port instead.
- **`fastembed` download seems stuck** — it's fetching the ONNX model on
  first use; this only happens once. Check your network connection if it
  doesn't finish within a few minutes.
- **Gatekeeper blocks something** — this project has no compiled binaries of
  its own; if Homebrew or pip flags anything, it's from an upstream package,
  and standard `brew`/`pip` trust settings apply.
