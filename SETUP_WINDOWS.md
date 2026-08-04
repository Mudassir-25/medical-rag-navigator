# Setup — Windows

Tested against Windows 10/11 using PowerShell. Estimated time: 5–10
minutes, most of it spent downloading Python packages.

## 1. Install Python 3.11+

Check what you already have (open PowerShell):

```powershell
python --version
```

If it's below 3.11, or missing, install it from
[python.org/downloads](https://www.python.org/downloads/) — during
installation, make sure to check **"Add python.exe to PATH"** on the first
screen, or later steps won't find the `python` command.

## 2. Unzip the project and open a terminal there

Right-click `medical-rag-navigator.zip` → **Extract All**, then open
PowerShell in that folder (Shift + right-click inside the folder →
**"Open PowerShell window here"**).

```powershell
cd medical-rag-navigator
```

## 3. Create and activate a virtual environment

```powershell
cd backend
python -m venv venv
venv\Scripts\Activate.ps1
```

Your terminal prompt should now start with `(venv)`. Every command below
assumes this environment stays active — if you close the terminal, run
`venv\Scripts\Activate.ps1` again from inside `backend\` before continuing.

> If PowerShell blocks the activation script with an execution-policy error,
> run this once (as your normal user, not admin) and try again:
> ```powershell
> Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
> ```

## 4. Install dependencies

```powershell
pip install --upgrade pip
pip install -r requirements.txt
```

This installs FastAPI, ChromaDB, fastembed (local embeddings), and pypdf.
`fastembed` will also download its embedding model (~130MB) the first time
it's used — that happens automatically during the next step.

## 5. Set up configuration

```powershell
copy .env.example .env
```

The defaults work out of the box with no editing required (offline mode,
no API keys). Open `.env` in Notepad later if you want to point it at
Ollama or OpenAI — see the main [README](./README.md#configuring-an-llm-optional).

## 6. Index the sample documents

```powershell
python ..\scripts\ingest.py
```

You should see three documents indexed. This step downloads the embedding
model on first run, so it may take a minute the first time.

## 7. Start the server

```powershell
uvicorn app.main:app --reload
```

Open **http://localhost:8000** in your browser. You're running.

## Optional: local LLM via Ollama (private, no API key)

Download and install Ollama for Windows from [ollama.com/download](https://ollama.com/download),
then in PowerShell:

```powershell
ollama pull llama3.1
```

(The installer sets up the Ollama background service automatically.) Then
edit `backend\.env` and set:

```
LLM_PROVIDER=ollama
```

Restart `uvicorn` (Ctrl+C, then re-run the command from step 7).

## Troubleshooting

- **`python` not recognized** — Python wasn't added to PATH during install;
  re-run the installer and check "Add python.exe to PATH", or use the
  `py` launcher instead of `python` in the commands above.
- **Activation script blocked** — see the execution-policy note in step 3.
- **Port 8000 already in use** — run
  `uvicorn app.main:app --reload --port 8001` and open that port instead.
- **Long path errors during `pip install`** — enable long paths via
  `Settings → System → About → Advanced system settings`, or run PowerShell
  as Administrator once and enable it with:
  ```powershell
  New-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem" -Name "LongPathsEnabled" -Value 1 -PropertyType DWORD -Force
  ```
