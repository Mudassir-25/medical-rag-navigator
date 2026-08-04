from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.config import settings
from app.api.routes import router as api_router

app = FastAPI(
    title="Healthcare Knowledge Navigator",
    description=(
        "A local-first medical RAG assistant with a transparent Evidence "
        "Strength Score, per-sentence citation auditing, and cross-guideline "
        "conflict detection."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api")

# Serve the vanilla-JS frontend directly — no separate frontend server or
# build step required.
FRONTEND_DIR = (Path(__file__).resolve().parent.parent.parent / "frontend")
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

    @app.get("/")
    def serve_index():
        return FileResponse(str(FRONTEND_DIR / "index.html"))
