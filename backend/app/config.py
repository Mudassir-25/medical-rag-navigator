"""
Central configuration for the Healthcare Knowledge Navigator.

Everything is read from environment variables (with safe defaults) so the
app can be configured the same way on macOS, Windows, or a server, without
touching code.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env if present. Falls back to defaults otherwise — the app never
# refuses to start just because a .env file is missing.
BACKEND_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_ROOT / ".env")


def _bool(val: str, default: bool = False) -> bool:
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


class Settings:
    # LLM
    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "none").strip().lower()
    OLLAMA_HOST: str = os.getenv("OLLAMA_HOST", "http://localhost:11434")
    OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "llama3.1")
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    # Embeddings / retrieval
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
    CHUNK_SIZE: int = int(os.getenv("CHUNK_SIZE", "900"))
    CHUNK_OVERLAP: int = int(os.getenv("CHUNK_OVERLAP", "150"))
    TOP_K: int = int(os.getenv("TOP_K", "6"))

    # Storage — resolved relative to the backend root so it works no matter
    # what directory the process was launched from.
    CHROMA_PERSIST_DIR: str = str(
        (BACKEND_ROOT / os.getenv("CHROMA_PERSIST_DIR", "./data/chroma_db")).resolve()
    ) if not os.path.isabs(os.getenv("CHROMA_PERSIST_DIR", "./data/chroma_db")) else os.getenv("CHROMA_PERSIST_DIR")

    DOCUMENTS_DIR: str = str(
        (BACKEND_ROOT / os.getenv("DOCUMENTS_DIR", "./data/documents")).resolve()
    ) if not os.path.isabs(os.getenv("DOCUMENTS_DIR", "./data/documents")) else os.getenv("DOCUMENTS_DIR")

    # Server
    APP_HOST: str = os.getenv("APP_HOST", "127.0.0.1")
    APP_PORT: int = int(os.getenv("APP_PORT", "8000"))
    CORS_ORIGINS: list = [
        o.strip() for o in os.getenv(
            "CORS_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000"
        ).split(",") if o.strip()
    ]

    COLLECTION_NAME: str = "clinical_guidelines"


settings = Settings()

# Ensure required directories exist so a fresh clone works immediately.
Path(settings.CHROMA_PERSIST_DIR).mkdir(parents=True, exist_ok=True)
Path(settings.DOCUMENTS_DIR).mkdir(parents=True, exist_ok=True)
