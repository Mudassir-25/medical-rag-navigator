"""
A small, dependency-free text chunker.

Splits on paragraph boundaries first, then sentence boundaries, packing
text into chunks of roughly `chunk_size` characters with `overlap`
characters of context carried over between consecutive chunks. This keeps
clinical statements (e.g. a dosage sentence) from being cut in half at a
chunk boundary as often as a naive fixed-width split would.
"""
import re
from dataclasses import dataclass

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])")
_PARAGRAPH_SPLIT = re.compile(r"\n\s*\n")


@dataclass
class Chunk:
    text: str
    chunk_index: int


def _split_sentences(paragraph: str) -> list[str]:
    paragraph = paragraph.strip()
    if not paragraph:
        return []
    return [s.strip() for s in _SENTENCE_SPLIT.split(paragraph) if s.strip()]


def chunk_text(text: str, chunk_size: int = 900, overlap: int = 150) -> list[Chunk]:
    paragraphs = [p for p in _PARAGRAPH_SPLIT.split(text) if p.strip()]
    sentences: list[str] = []
    for para in paragraphs:
        sentences.extend(_split_sentences(para))

    if not sentences:
        return []

    chunks: list[Chunk] = []
    current: list[str] = []
    current_len = 0

    for sentence in sentences:
        sentence_len = len(sentence) + 1
        if current and current_len + sentence_len > chunk_size:
            chunk_str = " ".join(current).strip()
            chunks.append(Chunk(text=chunk_str, chunk_index=len(chunks)))

            # Build overlap: keep trailing sentences that fit within `overlap`
            overlap_sentences: list[str] = []
            overlap_len = 0
            for s in reversed(current):
                if overlap_len + len(s) > overlap:
                    break
                overlap_sentences.insert(0, s)
                overlap_len += len(s) + 1
            current = overlap_sentences
            current_len = overlap_len

        current.append(sentence)
        current_len += sentence_len

    if current:
        chunks.append(Chunk(text=" ".join(current).strip(), chunk_index=len(chunks)))

    return chunks
