from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=2000)
    top_k: int | None = Field(default=None, ge=1, le=20)
    specialty_filter: str | None = None


class CitationOut(BaseModel):
    tag: str
    doc_id: str
    title: str
    issuing_body: str
    year: int | None
    similarity: float
    excerpt: str


class SentenceAuditOut(BaseModel):
    sentence: str
    cited_sources: list[str]
    similarity: float
    verified: bool


class ConflictOut(BaseModel):
    source_a: str
    source_b: str
    reason: str
    excerpt_a: str
    excerpt_b: str


class ConfidenceOut(BaseModel):
    retrieval_strength: float
    source_agreement: float
    citation_coverage: float
    recency: float
    overall: float
    band: str


class QueryResponse(BaseModel):
    question: str
    answer: str
    citations: list[CitationOut]
    sentence_audits: list[SentenceAuditOut]
    conflicts: list[ConflictOut]
    confidence: ConfidenceOut
    llm_provider: str


class DocumentOut(BaseModel):
    doc_id: str
    title: str
    issuing_body: str
    year: int | None
    specialty: str
    filename: str
    chunk_count: int


class IngestResponse(BaseModel):
    ingested: list[DocumentOut]
    total_chunks: int
    skipped: list[str]


class HealthOut(BaseModel):
    status: str
    documents_indexed: int
    llm_provider: str
    embedding_model: str
