"""
Pluggable answer synthesis backend.

Three interchangeable strategies, selected via LLM_PROVIDER in .env:

  - "ollama": calls a local Ollama server. Nothing leaves the machine.
  - "openai": calls the OpenAI API. Requires OPENAI_API_KEY.
  - "none"  : no LLM at all. Produces the answer by extractively composing
              the most relevant sentences from the retrieved passages.
              This is the default so the whole app works the moment you
              clone it — no API key, no local model download required.

All three implement the same synthesize() interface, so the rest of the
app never needs to know which one is active.
"""
import re
from abc import ABC, abstractmethod

import requests

from app.config import settings

SYSTEM_INSTRUCTIONS = """You are a clinical evidence assistant helping a healthcare \
professional. You will be given a question and a set of numbered source excerpts \
pulled from clinical guidelines and research documents.

Rules:
1. Answer using ONLY the information in the provided excerpts. Do not use outside \
knowledge and do not guess.
2. After every factual sentence, cite the excerpt(s) it came from using bracket \
notation like [S1] or [S1, S3].
3. If the excerpts disagree with each other, explicitly say so instead of picking \
one silently.
4. If the excerpts do not contain enough information to answer, say so plainly \
rather than filling gaps.
5. Keep the answer concise and clinically precise. Do not add disclaimers about \
being an AI; the interface already displays a standard disclaimer.
"""


class BaseLLMClient(ABC):
    @abstractmethod
    def synthesize(self, question: str, numbered_excerpts: list[str]) -> str:
        ...


class OllamaClient(BaseLLMClient):
    def synthesize(self, question: str, numbered_excerpts: list[str]) -> str:
        excerpt_block = "\n\n".join(numbered_excerpts)
        prompt = (
            f"{SYSTEM_INSTRUCTIONS}\n\nSOURCE EXCERPTS:\n{excerpt_block}\n\n"
            f"QUESTION: {question}\n\nANSWER:"
        )
        try:
            resp = requests.post(
                f"{settings.OLLAMA_HOST}/api/generate",
                json={"model": settings.OLLAMA_MODEL, "prompt": prompt, "stream": False},
                timeout=120,
            )
            resp.raise_for_status()
            return resp.json().get("response", "").strip()
        except requests.RequestException as exc:
            return (
                "⚠️ Could not reach the local Ollama server "
                f"({settings.OLLAMA_HOST}). Is `ollama serve` running, and is the "
                f"model `{settings.OLLAMA_MODEL}` pulled? Falling back is disabled "
                f"for this request — please check the Ollama setup. Details: {exc}"
            )


class OpenAIClient(BaseLLMClient):
    def synthesize(self, question: str, numbered_excerpts: list[str]) -> str:
        if not settings.OPENAI_API_KEY:
            return "⚠️ OPENAI_API_KEY is not set. Add it to backend/.env or switch LLM_PROVIDER to 'none' or 'ollama'."
        excerpt_block = "\n\n".join(numbered_excerpts)
        try:
            resp = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                json={
                    "model": settings.OPENAI_MODEL,
                    "messages": [
                        {"role": "system", "content": SYSTEM_INSTRUCTIONS},
                        {
                            "role": "user",
                            "content": f"SOURCE EXCERPTS:\n{excerpt_block}\n\nQUESTION: {question}",
                        },
                    ],
                    "temperature": 0.1,
                },
                timeout=60,
            )
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"].strip()
        except requests.RequestException as exc:
            return f"⚠️ OpenAI request failed: {exc}"


_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])")


class ExtractiveClient(BaseLLMClient):
    """
    No LLM required. Builds the answer directly from the highest-relevance
    sentences in the retrieved excerpts, each tagged with its source.
    This keeps the tool fully offline and dependency-free by default while
    still producing a genuinely cited, readable answer.
    """

    def synthesize(self, question: str, numbered_excerpts: list[str]) -> str:
        question_terms = {
            w.lower() for w in re.findall(r"[a-zA-Z]{4,}", question)
        }
        scored_sentences: list[tuple[float, str, str]] = []  # (score, sentence, tag)

        for excerpt in numbered_excerpts:
            tag_match = re.match(r"\[(S\d+)\]", excerpt)
            tag = tag_match.group(1) if tag_match else "S?"
            body = excerpt[tag_match.end():].strip() if tag_match else excerpt
            for sentence in _SENTENCE_SPLIT.split(body):
                sentence = sentence.strip()
                if len(sentence) < 20:
                    continue
                words = {w.lower() for w in re.findall(r"[a-zA-Z]{4,}", sentence)}
                overlap = len(words & question_terms)
                scored_sentences.append((overlap, sentence, tag))

        scored_sentences.sort(key=lambda x: x[0], reverse=True)
        top = [s for s in scored_sentences if s[0] > 0][:6] or scored_sentences[:4]

        if not top:
            return (
                "No relevant information was found in the ingested documents for "
                "this question. Try rephrasing, or ingest documents that cover this topic."
            )

        lines = [f"- {sentence} [{tag}]" for _, sentence, tag in top]
        header = (
            "Extractive summary (no LLM configured — showing the most relevant "
            "sourced statements verbatim):\n"
        )
        return header + "\n".join(lines)


def get_llm_client() -> BaseLLMClient:
    provider = settings.LLM_PROVIDER
    if provider == "ollama":
        return OllamaClient()
    if provider == "openai":
        return OpenAIClient()
    return ExtractiveClient()
