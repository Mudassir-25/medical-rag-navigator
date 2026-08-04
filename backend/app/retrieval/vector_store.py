"""
Local, embedded vector store using ChromaDB's persistent client.

No external database server is required — everything lives in a folder on
disk (CHROMA_PERSIST_DIR), which matters for healthcare data: nothing
leaves the machine unless you explicitly configure a cloud LLM provider.
"""
from dataclasses import dataclass

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.config import settings
from app.retrieval.embedder import embed_texts, embed_query


@dataclass
class RetrievedChunk:
    chunk_id: str
    text: str
    similarity: float
    doc_id: str
    title: str
    issuing_body: str
    year: int | None
    specialty: str
    chunk_index: int


class VectorStore:
    def __init__(self):
        self._client = chromadb.PersistentClient(
            path=settings.CHROMA_PERSIST_DIR,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._collection = self._client.get_or_create_collection(
            name=settings.COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

    def add_chunks(self, doc, chunks) -> int:
        """Add all chunks for a document. Returns number of chunks added."""
        if not chunks:
            return 0
        texts = [c.text for c in chunks]
        embeddings = embed_texts(texts)
        ids = [f"{doc.doc_id}__{c.chunk_index}" for c in chunks]
        metadatas = [
            {
                "doc_id": doc.doc_id,
                "title": doc.title,
                "issuing_body": doc.issuing_body,
                "year": doc.year or 0,
                "specialty": doc.specialty,
                "chunk_index": c.chunk_index,
                "filename": doc.filename,
            }
            for c in chunks
        ]
        self._collection.upsert(
            ids=ids, embeddings=embeddings, documents=texts, metadatas=metadatas
        )
        return len(chunks)

    def delete_document(self, doc_id: str) -> None:
        self._collection.delete(where={"doc_id": doc_id})

    def count(self) -> int:
        return self._collection.count()

    def list_documents(self) -> list[dict]:
        if self.count() == 0:
            return []
        result = self._collection.get(include=["metadatas"])
        seen: dict[str, dict] = {}
        for meta in result["metadatas"]:
            doc_id = meta["doc_id"]
            if doc_id not in seen:
                seen[doc_id] = {
                    "doc_id": doc_id,
                    "title": meta["title"],
                    "issuing_body": meta["issuing_body"],
                    "year": meta["year"] or None,
                    "specialty": meta["specialty"],
                    "filename": meta["filename"],
                    "chunk_count": 0,
                }
            seen[doc_id]["chunk_count"] += 1
        return list(seen.values())

    def search(self, query: str, top_k: int) -> list[RetrievedChunk]:
        if self.count() == 0:
            return []
        query_vector = embed_query(query)
        results = self._collection.query(
            query_embeddings=[query_vector],
            n_results=min(top_k, self.count()),
            include=["documents", "metadatas", "distances"],
        )
        chunks: list[RetrievedChunk] = []
        for i in range(len(results["ids"][0])):
            meta = results["metadatas"][0][i]
            distance = results["distances"][0][i]
            # Chroma returns cosine *distance*; convert to similarity in [0, 1].
            similarity = max(0.0, 1.0 - distance / 2.0)
            chunks.append(
                RetrievedChunk(
                    chunk_id=results["ids"][0][i],
                    text=results["documents"][0][i],
                    similarity=similarity,
                    doc_id=meta["doc_id"],
                    title=meta["title"],
                    issuing_body=meta["issuing_body"],
                    year=meta["year"] or None,
                    specialty=meta["specialty"],
                    chunk_index=meta["chunk_index"],
                )
            )
        return chunks


_store: VectorStore | None = None


def get_vector_store() -> VectorStore:
    global _store
    if _store is None:
        _store = VectorStore()
    return _store
