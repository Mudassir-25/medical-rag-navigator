"""
Guideline Conflict Detector.

Clinical guidelines genuinely disagree with each other (different bodies,
different years, different patient populations). A RAG system that just
blends everything into one smooth paragraph hides that disagreement — which
is dangerous in a clinical context. This module looks for pairs of
retrieved chunks that are clearly discussing the *same* topic (high
semantic similarity) but originate from different source documents and
contain either:

  (a) conflicting recommendation polarity ("recommended" vs "not
      recommended" / "contraindicated" / "avoid"), or
  (b) different numeric values for what looks like the same measurement
      (e.g. a dosage or threshold).

Flags are surfaced to the user rather than resolved silently.
"""
import re
from dataclasses import dataclass
from itertools import combinations

from app.retrieval.embedder import cosine_similarity
from app.retrieval.vector_store import RetrievedChunk

TOPIC_SIMILARITY_THRESHOLD = 0.80

POSITIVE_TERMS = {
    "recommended", "recommend", "first-line", "preferred", "indicated",
    "should be used", "standard of care", "effective",
}
NEGATIVE_TERMS = {
    "not recommended", "contraindicated", "avoid", "should not", "second-line",
    "not indicated", "discouraged", "ineffective",
}

NUMERIC_PATTERN = re.compile(
    r"(\d+(?:\.\d+)?)\s?(mg|mcg|g|ml|units?|mmhg|%|mg/dl|mmol/l)", re.IGNORECASE
)


@dataclass
class ConflictFlag:
    topic_snippet: str
    source_a: str
    source_b: str
    reason: str
    excerpt_a: str
    excerpt_b: str


def _polarity(text: str) -> str:
    lowered = text.lower()
    has_neg = any(term in lowered for term in NEGATIVE_TERMS)
    has_pos = any(term in lowered for term in POSITIVE_TERMS)
    if has_neg and not has_pos:
        return "negative"
    if has_pos and not has_neg:
        return "positive"
    return "neutral"


def _numeric_values(text: str) -> set[str]:
    return {f"{num}{unit.lower()}" for num, unit in NUMERIC_PATTERN.findall(text)}


def detect_conflicts(
    chunks: list[RetrievedChunk], embeddings: dict[str, list[float]]
) -> list[ConflictFlag]:
    flags: list[ConflictFlag] = []

    for a, b in combinations(chunks, 2):
        if a.doc_id == b.doc_id:
            continue  # only cross-source conflicts matter

        sim = cosine_similarity(embeddings[a.chunk_id], embeddings[b.chunk_id])
        if sim < TOPIC_SIMILARITY_THRESHOLD:
            continue  # not clearly about the same topic

        reasons = []

        pol_a, pol_b = _polarity(a.text), _polarity(b.text)
        if pol_a != "neutral" and pol_b != "neutral" and pol_a != pol_b:
            reasons.append(
                f"one source reads as '{pol_a}' and the other as '{pol_b}' on what "
                "appears to be the same recommendation"
            )

        nums_a, nums_b = _numeric_values(a.text), _numeric_values(b.text)
        if nums_a and nums_b and nums_a != nums_b and not (nums_a & nums_b):
            reasons.append(
                f"differing figures cited ({', '.join(sorted(nums_a))} vs "
                f"{', '.join(sorted(nums_b))})"
            )

        if reasons:
            flags.append(
                ConflictFlag(
                    topic_snippet=a.text[:80] + "…",
                    source_a=f"{a.title} ({a.issuing_body}, {a.year or 'n.d.'})",
                    source_b=f"{b.title} ({b.issuing_body}, {b.year or 'n.d.'})",
                    reason="; ".join(reasons),
                    excerpt_a=a.text,
                    excerpt_b=b.text,
                )
            )

    return flags
