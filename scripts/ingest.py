#!/usr/bin/env python3
"""
Command-line ingestion helper.

Usage (run from the backend/ folder so relative paths in .env resolve correctly):

    python ../scripts/ingest.py

Reads every supported file (.pdf, .txt, .md) from DOCUMENTS_DIR (default:
backend/data/documents) and indexes it into the local vector store. This is
equivalent to calling POST /api/ingest/directory, just without needing the
server running.
"""
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.config import settings  # noqa: E402
from app.ingestion.chunker import chunk_text  # noqa: E402
from app.ingestion.document_loader import load_documents_from_dir  # noqa: E402
from app.retrieval.vector_store import get_vector_store  # noqa: E402


def main():
    docs_dir = Path(settings.DOCUMENTS_DIR)
    print(f"Scanning {docs_dir} ...")
    docs = load_documents_from_dir(docs_dir)

    if not docs:
        print("No supported documents found (.pdf, .txt, .md).")
        return

    store = get_vector_store()
    total_chunks = 0

    for doc in docs:
        chunks = chunk_text(doc.text, settings.CHUNK_SIZE, settings.CHUNK_OVERLAP)
        if not chunks:
            print(f"  ⚠️  Skipping {doc.filename} — no extractable text")
            continue
        count = store.add_chunks(doc, chunks)
        total_chunks += count
        print(f"  ✓ {doc.filename} → {count} chunks  ({doc.issuing_body}, {doc.year or 'n.d.'})")

    print(f"\nDone. Indexed {len(docs)} document(s), {total_chunks} chunk(s) total.")
    print(f"Vector store location: {settings.CHROMA_PERSIST_DIR}")


if __name__ == "__main__":
    main()
