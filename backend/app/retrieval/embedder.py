"""
Wraps fastembed for text embeddings.

fastembed runs on ONNX Runtime rather than PyTorch, which means no GPU
drivers, no multi-gigabyte torch install, and consistent behaviour across
macOS and Windows — a deliberate choice to keep this project easy to set
up on a laptop.
"""
import threading
from functools import lru_cache

import numpy as np
from fastembed import TextEmbedding

from app.config import settings

_lock = threading.Lock()


@lru_cache(maxsize=1)
def _get_model() -> TextEmbedding:
    with _lock:
        return TextEmbedding(model_name=settings.EMBEDDING_MODEL)


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed a batch of passages (documents to be stored/searched)."""
    if not texts:
        return []
    model = _get_model()
    # bge-style models expect a passage prefix for best retrieval quality.
    prefixed = [f"passage: {t}" for t in texts]
    vectors = list(model.embed(prefixed))
    return [v.tolist() for v in vectors]


def embed_query(query: str) -> list[float]:
    """Embed a single search query."""
    model = _get_model()
    vector = list(model.embed([f"query: {query}"]))[0]
    return vector.tolist()


def cosine_similarity(a: list[float], b: list[float]) -> float:
    a_arr, b_arr = np.array(a), np.array(b)
    denom = (np.linalg.norm(a_arr) * np.linalg.norm(b_arr))
    if denom == 0:
        return 0.0
    return float(np.dot(a_arr, b_arr) / denom)
