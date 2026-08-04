"""
Loads source documents (PDF / TXT / MD) from disk and attaches metadata.

Each document may have an optional sidecar JSON file with the same stem
(e.g. "aha_hypertension_2024.pdf" + "aha_hypertension_2024.json") describing:

    {
      "title": "2024 Hypertension Management Guideline",
      "issuing_body": "American Heart Association",
      "year": 2024,
      "specialty": "cardiology"
    }

If no sidecar exists, sensible defaults are inferred from the filename so
ingestion never blocks on missing metadata.
"""
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from pypdf import PdfReader

SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".md"}


@dataclass
class SourceDocument:
    doc_id: str
    filename: str
    title: str
    issuing_body: str
    year: Optional[int]
    specialty: str
    text: str
    metadata: dict = field(default_factory=dict)


def _infer_year(filename: str) -> Optional[int]:
    match = re.search(r"(19|20)\d{2}", filename)
    return int(match.group(0)) if match else None


def _load_sidecar(path: Path) -> dict:
    sidecar = path.with_suffix(".json")
    if sidecar.exists():
        try:
            return json.loads(sidecar.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def _extract_pdf_text(path: Path) -> str:
    reader = PdfReader(str(path))
    pages = []
    for page in reader.pages:
        content = page.extract_text() or ""
        pages.append(content)
    return "\n\n".join(pages)


def load_document(path: Path) -> Optional[SourceDocument]:
    """Load a single file into a SourceDocument, or None if unsupported/empty."""
    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        return None

    if ext == ".pdf":
        text = _extract_pdf_text(path)
    else:
        text = path.read_text(encoding="utf-8", errors="ignore")

    text = text.strip()
    if not text:
        return None

    meta = _load_sidecar(path)
    doc_id = re.sub(r"[^a-zA-Z0-9_-]", "_", path.stem)

    return SourceDocument(
        doc_id=doc_id,
        filename=path.name,
        title=meta.get("title", path.stem.replace("_", " ").title()),
        issuing_body=meta.get("issuing_body", "Unspecified source"),
        year=meta.get("year", _infer_year(path.name)),
        specialty=meta.get("specialty", "general"),
        text=text,
        metadata=meta,
    )


def load_documents_from_dir(directory: Path) -> list[SourceDocument]:
    docs = []
    for path in sorted(Path(directory).glob("*")):
        if path.suffix.lower() in SUPPORTED_EXTENSIONS:
            doc = load_document(path)
            if doc:
                docs.append(doc)
    return docs
