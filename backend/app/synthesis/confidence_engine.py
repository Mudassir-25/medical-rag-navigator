"""
Evidence Strength Score (ESS).

Instead of a single opaque "confidence: 82%" number, the ESS is a
transparent weighted blend of four factors, each independently visible to
the user in the API response:

  1. Retrieval strength  — how semantically close the top passages are to
     the question (avg similarity of chunks actually used).
  2. Source agreement    — fraction of distinct source documents consulted
     that were NOT involved in a detected conflict.
  3. Citation coverage   — fraction of the answer's factual sentences whose
     citations were verified by the Citation Auditor.
  4. Recency             — how recent the cited guidelines are, decaying
     for documents older than 5 years (undated documents score neutral).

Weights are deliberately conservative: citation coverage and source
agreement matter most, because a fluent but unsupported or contradicted
answer is the actual clinical risk.
"""
import datetime
from dataclasses import dataclass

from app.retrieval.vector_store import RetrievedChunk

WEIGHTS = {
    "retrieval_strength": 0.25,
    "source_agreement": 0.30,
    "citation_coverage": 0.30,
    "recency": 0.15,
}

CURRENT_YEAR = datetime.date.today().year


@dataclass
class ConfidenceBreakdown:
    retrieval_strength: float
    source_agreement: float
    citation_coverage: float
    recency: float
    overall: float
    band: str  # "High" | "Moderate" | "Low"


def _recency_score(years: list[int]) -> float:
    known = [y for y in years if y]
    if not known:
        return 0.6  # neutral — can't penalize what we don't know
    avg_age = sum(CURRENT_YEAR - y for y in known) / len(known)
    if avg_age <= 2:
        return 1.0
    if avg_age <= 5:
        return 0.8
    if avg_age <= 10:
        return 0.5
    return 0.25


def _band(score: float) -> str:
    if score >= 0.75:
        return "High"
    if score >= 0.5:
        return "Moderate"
    return "Low"


def compute_confidence(
    chunks: list[RetrievedChunk],
    citation_coverage_score: float,
    conflicted_doc_ids: set[str],
) -> ConfidenceBreakdown:
    if not chunks:
        return ConfidenceBreakdown(0, 0, 0, 0, 0.0, "Low")

    retrieval_strength = sum(c.similarity for c in chunks) / len(chunks)

    distinct_docs = {c.doc_id for c in chunks}
    clean_docs = distinct_docs - conflicted_doc_ids
    source_agreement = len(clean_docs) / len(distinct_docs) if distinct_docs else 0.0

    recency = _recency_score([c.year for c in chunks])

    overall = (
        WEIGHTS["retrieval_strength"] * retrieval_strength
        + WEIGHTS["source_agreement"] * source_agreement
        + WEIGHTS["citation_coverage"] * citation_coverage_score
        + WEIGHTS["recency"] * recency
    )

    return ConfidenceBreakdown(
        retrieval_strength=round(retrieval_strength, 3),
        source_agreement=round(source_agreement, 3),
        citation_coverage=round(citation_coverage_score, 3),
        recency=round(recency, 3),
        overall=round(overall, 3),
        band=_band(overall),
    )
