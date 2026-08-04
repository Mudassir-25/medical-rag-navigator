import shutil
import tempfile
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile, File

from app.config import settings
from app.ingestion.chunker import chunk_text
from app.ingestion.document_loader import load_document, load_documents_from_dir, SUPPORTED_EXTENSIONS
from app.models.schemas import (
    QueryRequest, QueryResponse, CitationOut, SentenceAuditOut, ConflictOut,
    ConfidenceOut, IngestResponse, DocumentOut, HealthOut,
)
from app.retrieval.embedder import embed_texts
from app.retrieval.vector_store import get_vector_store
from app.synthesis.citation_auditor import audit_answer, citation_coverage
from app.synthesis.confidence_engine import compute_confidence
from app.synthesis.conflict_detector import detect_conflicts
from app.synthesis.llm_client import get_llm_client

router = APIRouter()


@router.get("/health", response_model=HealthOut)
def health():
    store = get_vector_store()
    return HealthOut(
        status="ok",
        documents_indexed=len(store.list_documents()),
        llm_provider=settings.LLM_PROVIDER,
        embedding_model=settings.EMBEDDING_MODEL,
    )


@router.get("/documents", response_model=list[DocumentOut])
def list_documents():
    store = get_vector_store()
    return [DocumentOut(**d) for d in store.list_documents()]


@router.post("/ingest/directory", response_model=IngestResponse)
def ingest_directory():
    """Ingest every supported file currently in backend/data/documents."""
    store = get_vector_store()
    docs = load_documents_from_dir(Path(settings.DOCUMENTS_DIR))
    ingested, skipped, total_chunks = [], [], 0

    for doc in docs:
        chunks = chunk_text(doc.text, settings.CHUNK_SIZE, settings.CHUNK_OVERLAP)
        if not chunks:
            skipped.append(doc.filename)
            continue
        count = store.add_chunks(doc, chunks)
        total_chunks += count
        ingested.append(
            DocumentOut(
                doc_id=doc.doc_id, title=doc.title, issuing_body=doc.issuing_body,
                year=doc.year, specialty=doc.specialty, filename=doc.filename,
                chunk_count=count,
            )
        )

    return IngestResponse(ingested=ingested, total_chunks=total_chunks, skipped=skipped)


@router.post("/ingest/upload", response_model=IngestResponse)
async def ingest_upload(files: list[UploadFile] = File(...)):
    """Upload one or more PDF/TXT/MD files directly and index them."""
    store = get_vector_store()
    ingested, skipped, total_chunks = [], [], 0

    with tempfile.TemporaryDirectory() as tmp:
        for upload in files:
            suffix = Path(upload.filename).suffix.lower()
            if suffix not in SUPPORTED_EXTENSIONS:
                skipped.append(f"{upload.filename} (unsupported type)")
                continue

            dest = Path(tmp) / upload.filename
            with dest.open("wb") as f:
                shutil.copyfileobj(upload.file, f)

            doc = load_document(dest)
            if doc is None:
                skipped.append(f"{upload.filename} (empty or unreadable)")
                continue

            chunks = chunk_text(doc.text, settings.CHUNK_SIZE, settings.CHUNK_OVERLAP)
            if not chunks:
                skipped.append(f"{upload.filename} (no extractable text)")
                continue

            count = store.add_chunks(doc, chunks)
            total_chunks += count
            ingested.append(
                DocumentOut(
                    doc_id=doc.doc_id, title=doc.title, issuing_body=doc.issuing_body,
                    year=doc.year, specialty=doc.specialty, filename=doc.filename,
                    chunk_count=count,
                )
            )

    return IngestResponse(ingested=ingested, total_chunks=total_chunks, skipped=skipped)


@router.delete("/documents/{doc_id}")
def delete_document(doc_id: str):
    store = get_vector_store()
    store.delete_document(doc_id)
    return {"deleted": doc_id}


@router.post("/query", response_model=QueryResponse)
def query(req: QueryRequest):
    store = get_vector_store()
    if store.count() == 0:
        raise HTTPException(
            status_code=400,
            detail="No documents have been ingested yet. Add files to backend/data/documents "
                   "and call /api/ingest/directory, or use /api/ingest/upload.",
        )

    top_k = req.top_k or settings.TOP_K
    chunks = store.search(req.question, top_k)

    if req.specialty_filter:
        filtered = [c for c in chunks if c.specialty == req.specialty_filter]
        chunks = filtered or chunks  # don't return nothing just because of a filter miss

    if not chunks:
        raise HTTPException(status_code=404, detail="No relevant passages found.")

    # Build numbered excerpts for the LLM prompt and a lookup for the auditor.
    tag_for_chunk = {c.chunk_id: f"S{i+1}" for i, c in enumerate(chunks)}
    source_map = {tag_for_chunk[c.chunk_id]: c.text for c in chunks}
    numbered_excerpts = [
        f"[{tag_for_chunk[c.chunk_id]}] ({c.issuing_body}, {c.year or 'n.d.'}) {c.text}"
        for c in chunks
    ]

    llm = get_llm_client()
    answer = llm.synthesize(req.question, numbered_excerpts)

    audits = audit_answer(answer, source_map)
    coverage = citation_coverage(audits)

    # Conflict detection needs embeddings for each retrieved chunk (reuse, don't recompute).
    chunk_embeddings = dict(zip(
        [c.chunk_id for c in chunks],
        embed_texts([c.text for c in chunks]),
    ))
    conflicts = detect_conflicts(chunks, chunk_embeddings)
    conflicted_doc_ids = set()
    for flag in conflicts:
        for c in chunks:
            label = f"{c.title} ({c.issuing_body}, {c.year or 'n.d.'})"
            if label in (flag.source_a, flag.source_b):
                conflicted_doc_ids.add(c.doc_id)

    confidence = compute_confidence(chunks, coverage, conflicted_doc_ids)

    citations_out = [
        CitationOut(
            tag=tag_for_chunk[c.chunk_id], doc_id=c.doc_id, title=c.title,
            issuing_body=c.issuing_body, year=c.year,
            similarity=round(c.similarity, 3), excerpt=c.text,
        )
        for c in chunks
    ]

    return QueryResponse(
        question=req.question,
        answer=answer,
        citations=citations_out,
        sentence_audits=[
            SentenceAuditOut(
                sentence=a.sentence, cited_sources=a.cited_sources,
                similarity=a.best_similarity, verified=a.verified,
            )
            for a in audits
        ],
        conflicts=[
            ConflictOut(
                source_a=f.source_a, source_b=f.source_b, reason=f.reason,
                excerpt_a=f.excerpt_a, excerpt_b=f.excerpt_b,
            )
            for f in conflicts
        ],
        confidence=ConfidenceOut(**confidence.__dict__),
        llm_provider=settings.LLM_PROVIDER,
    )
