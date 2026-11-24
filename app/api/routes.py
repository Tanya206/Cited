"""HTTP route for the complete retrieve, rerank, and cited-answer flow."""

from dataclasses import dataclass
from pathlib import Path
import re
import time
from urllib.parse import quote

import chromadb
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, Response
import pymupdf
from sentence_transformers import SentenceTransformer

from app.core.bm25_index import load_index
from app.core.generation import GenerationError, ProviderRateLimitError, generate_cited_answer
from app.core.observability import answer_trace, flush_traces
from app.core.llm_client import get_llm_settings
from app.core.prompts import load_prompt
from app.core.query_validation import is_actionable_question
from app.core.reranker import Reranker
from app.core.retrieval import (
    BM25_INDEX_DIR,
    CHROMA_PATH,
    COLLECTION_NAME,
    MODEL_NAME,
    hybrid_retrieve,
)
from app.models.schemas import AnswerRequest, AnswerResponse, Citation

router = APIRouter(tags=["answers"])
RAW_PAPERS_DIR = Path("data/raw_papers").resolve()


@dataclass
class Services:
    collection: object
    embed_model: SentenceTransformer
    bm25_retriever: object
    chunk_id_map: list[dict]
    reranker: Reranker


def load_services() -> Services:
    client = chromadb.PersistentClient(path=CHROMA_PATH)
    bm25_retriever, chunk_id_map = load_index(BM25_INDEX_DIR)
    return Services(
        collection=client.get_collection(name=COLLECTION_NAME),
        embed_model=SentenceTransformer(MODEL_NAME),
        bm25_retriever=bm25_retriever,
        chunk_id_map=chunk_id_map,
        reranker=Reranker(),
    )


def paper_path(doc_id: str) -> Path:
    """Resolve a corpus PDF without allowing paths outside raw_papers."""
    path = (RAW_PAPERS_DIR / f"{doc_id}.pdf").resolve()
    if path.parent != RAW_PAPERS_DIR or not path.is_file():
        raise HTTPException(status_code=404, detail="Paper not found.")
    return path


_HIGHLIGHT_STOPWORDS = {
    "a", "an", "and", "by", "for", "from", "in", "is", "me", "of",
    "paper", "the", "to", "what", "which", "with",
}


def _query_phrases(query: str) -> list[str]:
    """Return distinctive query phrases before falling back to chunk text."""
    phrases: list[str] = []
    for match in re.findall(r"[A-Z][A-Za-z0-9-]*(?:\s+[A-Z][A-Za-z0-9-]*)+|[A-Z]{2,}[A-Za-z0-9-]*", query):
        phrases.append(match.strip())
    for token in re.findall(r"[A-Za-z][A-Za-z0-9-]{2,}", query):
        if token.lower() not in _HIGHLIGHT_STOPWORDS:
            phrases.append(token)
    return list(dict.fromkeys(sorted(phrases, key=lambda value: (-len(value.split()), -len(value)))))


def highlight_rectangles(page: pymupdf.Page, text: str, query: str = "") -> list[pymupdf.Rect]:
    """Highlight query-matching evidence instead of arbitrary long sentences."""
    normalized = re.sub(r"\s+", " ", text).replace("ﬁ", "fi").replace("ﬂ", "fl")
    rectangles: list[pymupdf.Rect] = []

    for phrase in _query_phrases(query):
        matches = page.search_for(phrase)
        if matches:
            rectangles.extend(matches)
        if len(rectangles) >= 8:
            return rectangles[:8]

    # If the query terms are absent from the page, use readable chunk excerpts.
    sentences = re.findall(r"[^.!?]{35,220}[.!?]", normalized)
    for sentence in sorted(sentences, key=len, reverse=True):
        matches = page.search_for(sentence)
        if matches:
            rectangles.extend(matches)
        if len(rectangles) >= 8:
            break

    # Tables and malformed PDF text may not contain complete sentences.
    if not rectangles:
        for phrase in re.findall(r"[A-Za-z][A-Za-z0-9 ,;:()\-]{30,110}", normalized):
            matches = page.search_for(phrase)
            if matches:
                rectangles.extend(matches)
            if len(rectangles) >= 8:
                break
    return rectangles[:8]

@router.get("/health")
def health(request: Request) -> dict[str, str]:
    return {"status": "ok", "chunks": str(request.app.state.services.collection.count())}


@router.get("/papers/{doc_id}")
def open_paper(doc_id: str) -> FileResponse:
    """Serve a corpus PDF; browser PDF viewers use #page=N anchors."""
    return FileResponse(paper_path(doc_id), media_type="application/pdf")


@router.get("/evidence/{chunk_id}/highlight")
def highlight_evidence(chunk_id: str, request: Request, q: str = "") -> Response:
    """Render a cited page and mark excerpts that match the evidence chunk."""
    services: Services = request.app.state.services
    chunk = next(
        (item for item in services.chunk_id_map if item["chunk_id"] == chunk_id),
        None,
    )
    if chunk is None:
        raise HTTPException(status_code=404, detail="Evidence chunk not found.")

    with pymupdf.open(paper_path(chunk["doc_id"])) as document:
        page = document[chunk["page_number"] - 1]
        for rectangle in highlight_rectangles(page, chunk["text"], q):
            annotation = page.add_highlight_annot(rectangle)
            # paleturquoise (#AFEEEE), translucent like a physical highlighter.
            annotation.set_colors(stroke=(175 / 255, 238 / 255, 238 / 255))
            annotation.set_opacity(0.55)
            annotation.update()
        pixmap = page.get_pixmap(dpi=140, alpha=False)
        return Response(content=pixmap.tobytes("png"), media_type="image/png")


@router.post("/answer", response_model=AnswerResponse)
def answer(payload: AnswerRequest, request: Request) -> AnswerResponse:
    # Server-side stage timings in milliseconds. A provider call is one attempt
    # (create_llm_client sets max_retries=0), so "generate" never includes rate-limit waits
    # or retries; those happen in the client and are recorded there.
    started = time.perf_counter()
    timings: dict[str, float] = {}

    def lap(stage: str, since: float) -> float:
        now = time.perf_counter()
        timings[stage] = round((now - since) * 1000, 1)
        return now

    actionable = is_actionable_question(payload.query)
    mark = lap("validate_ms", started)
    if not actionable:
        timings["total_ms"] = round((time.perf_counter() - started) * 1000, 1)
        return AnswerResponse(
            answer=(
                "Please ask a complete research question so I can retrieve "
                "the right evidence. For example: 'What is image segmentation?'"
            ),
            citations=[],
            retrieved_count=0,
            reranked_count=0,
            refused=True,
            timings_ms=timings,
        )

    trace = answer_trace(payload.query)
    trace.__enter__()
    try:
        prompt = load_prompt()
        prompt_info = {
            "prompt_version": prompt.version,
            "prompt_sha256": prompt.sha256,
            "generator_model": get_llm_settings().model,
        }
        trace.update(metadata=prompt_info)
        services: Services = request.app.state.services
        mark = time.perf_counter()
        retrieved = hybrid_retrieve(
            payload.query,
            services.collection,
            services.embed_model,
            services.bm25_retriever,
            services.chunk_id_map,
            k_per_retriever=payload.retrieve_k,
            k_final=payload.retrieve_k,
        )
        mark = lap("retrieve_ms", mark)
        trace.update(metadata={"retrieved_count": len(retrieved)})
        reranked = services.reranker.rerank(payload.query, retrieved, payload.rerank_k)
        mark = lap("rerank_ms", mark)
        trace.update(metadata={"reranked_count": len(reranked), "chunk_ids": [c["chunk_id"] for c in reranked]})

        usage: dict[str, int] = {}
        try:
            answer_text, citation_ids, refused = generate_cited_answer(payload.query, reranked, usage)
        except ProviderRateLimitError as error:
            # Our dependency is temporarily unavailable, not broken: 503, and pass on
            # the provider's Retry-After so clients wait instead of hammering it.
            lap("generate_ms", mark)
            trace.update(output={"error": str(error), **prompt_info, "timings_ms": timings}, level="ERROR")
            headers = {"Retry-After": str(error.retry_after)} if error.retry_after else None
            raise HTTPException(status_code=503, detail=str(error), headers=headers) from error
        except GenerationError as error:
            lap("generate_ms", mark)
            trace.update(output={"error": str(error), **prompt_info, "timings_ms": timings}, level="ERROR")
            raise HTTPException(status_code=502, detail=str(error)) from error

        lap("generate_ms", mark)
        by_id = {chunk["chunk_id"]: chunk for chunk in reranked}
        citations = [
            Citation(
                chunk_id=chunk_id,
                doc_id=by_id[chunk_id]["doc_id"],
                page_number=int(by_id[chunk_id]["page_number"]),
                chunk_type=by_id[chunk_id]["chunk_type"],
                source_image_path=by_id[chunk_id].get("source_image_path"),
                paper_path=f"/papers/{quote(by_id[chunk_id]['doc_id'], safe='')}#page={by_id[chunk_id]['page_number']}",
                highlight_path=f"/evidence/{quote(chunk_id, safe='')}/highlight?q={quote(payload.query, safe='')}",
            )
            for chunk_id in citation_ids
        ]
        timings["total_ms"] = round((time.perf_counter() - started) * 1000, 1)
        response = AnswerResponse(
            answer=answer_text,
            citations=citations,
            retrieved_count=len(retrieved),
            reranked_count=len(reranked),
            refused=refused,
            retrieved_chunk_ids=[chunk["chunk_id"] for chunk in retrieved],
            reranked_chunk_ids=[chunk["chunk_id"] for chunk in reranked],
            **prompt_info,
            usage=usage,
            timings_ms=timings,
        )
        # The prompt version is also in the output, so it is recorded even if the tracing
        # backend replaces rather than merges metadata between updates.
        trace.update(output={
            "answer": answer_text, "citation_ids": citation_ids, "refused": refused, **prompt_info,
            "usage": usage,
            "timings_ms": timings,
        })
        return response
    finally:
        trace.__exit__(None, None, None)
        flush_traces()
