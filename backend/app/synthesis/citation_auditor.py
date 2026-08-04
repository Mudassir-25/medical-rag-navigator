"""
Citation Auditor.

Most RAG demos trust the LLM's citations blindly. This module doesn't:
it re-checks every [S#] tag the model (or the extractive fallback) placed
in its answer by measuring the actual semantic similarity between the
citing sentence and the text of the source chunk it points to. Sentences
whose claimed citation doesn't hold up are flagged as "unverified" in the
UI rather than silently trusted.
"""
import re
from dataclasses import dataclass

from app.retrieval.embedder import embed_texts, cosine_similarity

CITATION_TAG = re.compile(r"\[(S\d+(?:,\s*S\d+)*)\]")
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])")

VERIFIED_THRESHOLD = 0.55  # cosine similarity above this = supported


@dataclass
class SentenceAudit:
    sentence: str
    cited_sources: list[str]
    best_similarity: float
    verified: bool


def _split_sentences(answer: str) -> list[str]:
    # Preserve bullet points from the extractive fallback as their own "sentences".
    lines = [l.strip() for l in answer.split("\n") if l.strip()]
    sentences: list[str] = []
    for line in lines:
        clean = line.lstrip("- ").strip()
        if not clean:
            continue
        sentences.extend([s.strip() for s in SENTENCE_SPLIT.split(clean) if s.strip()])
    return sentences


def audit_answer(answer: str, source_map: dict[str, str]) -> list[SentenceAudit]:
    """
    source_map: {"S1": "<chunk text>", "S2": "<chunk text>", ...}
    """
    sentences = _split_sentences(answer)
    if not sentences:
        return []

    # Batch-embed all sentences once for efficiency.
    sentence_embeddings = embed_texts(sentences)

    audits: list[SentenceAudit] = []
    chunk_embedding_cache: dict[str, list[float]] = {}

    for sentence, sent_emb in zip(sentences, sentence_embeddings):
        tags_match = CITATION_TAG.findall(sentence)
        cited: list[str] = []
        for group in tags_match:
            cited.extend([t.strip() for t in group.split(",")])

        if not cited:
            audits.append(
                SentenceAudit(sentence=sentence, cited_sources=[], best_similarity=0.0, verified=False)
            )
            continue

        best_sim = 0.0
        for tag in cited:
            chunk_text = source_map.get(tag)
            if not chunk_text:
                continue
            if tag not in chunk_embedding_cache:
                chunk_embedding_cache[tag] = embed_texts([chunk_text])[0]
            sim = cosine_similarity(sent_emb, chunk_embedding_cache[tag])
            best_sim = max(best_sim, sim)

        audits.append(
            SentenceAudit(
                sentence=sentence,
                cited_sources=cited,
                best_similarity=round(best_sim, 3),
                verified=best_sim >= VERIFIED_THRESHOLD,
            )
        )

    return audits


def citation_coverage(audits: list[SentenceAudit]) -> float:
    """Fraction of factual sentences (those carrying a citation) that verified."""
    cited = [a for a in audits if a.cited_sources]
    if not cited:
        return 0.0
    verified = sum(1 for a in cited if a.verified)
    return round(verified / len(cited), 3)
