"""Pydantic contracts for the public cited-answer API."""

from pydantic import BaseModel, Field

# Pydantic ensures that the data entering your Python application follows the structure and data types you expect.


class AnswerRequest(BaseModel):  # This protects the service from invalid input and unbounded resource usage.
    query: str = Field(min_length=3, max_length=1_000)  # Ensures the query is between 3 and 1,000 characters.
    retrieve_k: int = Field(default=20, ge=5, le=50)  # controls how many candidates retrieval returns.
    rerank_k: int = Field(default=6, ge=1, le=12)  # controls how many candidates reranker returns.


class Citation(
    BaseModel
):  # This ensures that each citation follows a consistent structure and data type. It connects generated output to its source evidence.
    chunk_id: str
    doc_id: str
    page_number: int
    chunk_type: str
    source_image_path: str | None = None
    # Paths on this API that serve the PDF and a highlighted page image. None when the server
    # does not serve PDFs (SERVE_PDFS=false, the public demo: most papers are not ours to share).
    paper_path: str | None = None
    highlight_path: str | None = None
    # The paper's public page (arXiv abstract or a verified link), when one is known.
    source_url: str | None = None
    # The paper's real title for display (doc_id is the file name and stays the key).
    paper_title: str | None = None


# The response includes the answer, citations, refusal state, and retrieval
# diagnostics. The diagnostic IDs are useful for debugging and evaluation
# without exposing internal model objects.
class AnswerResponse(BaseModel):
    answer: str
    citations: list[Citation]
    retrieved_count: int
    reranked_count: int
    refused: bool = False
    retrieved_chunk_ids: list[str] = Field(default_factory=list)
    reranked_chunk_ids: list[str] = Field(default_factory=list)
    # Which prompt file produced the answer (None when no prompt was sent, e.g. a question
    # rejected by validation). Eval scripts copy these into every result record.
    prompt_version: str | None = None
    prompt_sha256: str | None = None
    # Model configured for answer generation (LLM_MODEL); recorded in every eval result.
    generator_model: str | None = None
    # Provider-reported tokens for this request, summed over the answer and any repair call
    # (provider_calls, prompt_tokens, completion_tokens, total_tokens, reasoning_tokens).
    # Empty when no provider call was made.
    usage: dict[str, int] = Field(default_factory=dict)
    # Server-side stage latency in ms: validate_ms, retrieve_ms, rerank_ms, generate_ms,
    # total_ms. One provider attempt per call, so no rate-limit wait is inside generate_ms.
    timings_ms: dict[str, float] = Field(default_factory=dict)
    # Why the answer is a refusal (gap M3 kept these apart): "validation" (not a question),
    # "generator" (the model refused, or its citations could not be repaired) or
    # "unsupported" (the cited text does not support the answer, gap S20). None if answered.
    refusal_reason: str | None = None
    # Lexical support of the generated answer by the chunks it cites, 0-1 (app/core/support.py).
    # Computed before the support refusal, so an "unsupported" refusal still shows its score.
    support_score: float | None = None
