"""HTTP route for the complete retrieve, rerank, and cited-answer flow."""

import os
import re
import time
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path
from urllib.parse import quote

import chromadb
import pymupdf
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, Response
from sentence_transformers import SentenceTransformer

from app.core.bm25_index import load_index
from app.core.generation import GenerationError, ProviderRateLimitError, generate_cited_answer
from app.core.llm_client import get_llm_settings
from app.core.observability import answer_trace, flush_traces
from app.core.paper_links import paper_title, source_url
from app.core.prompts import load_prompt
from app.core.query_validation import is_actionable_question
from app.core.rate_limit import RateLimiter
from app.core.request_log import log_request
from app.core.reranker import Reranker
from app.core.retrieval import (
    BM25_INDEX_DIR,
    CHROMA_PATH,
    COLLECTION_NAME,
    MODEL_NAME,
    hybrid_retrieve,
)
from app.core.support import lexical_support
from app.models.schemas import AnswerRequest, AnswerResponse, Citation

router = APIRouter(tags=["answers"])
RAW_PAPERS_DIR = Path("data/raw_papers").resolve()
# One limiter per process (the demo runs a single uvicorn worker); limits come from the
# environment and are off unless set (app/core/rate_limit.py). Created on first use, so values
# from .env (loaded at startup) are seen.
_limiter: RateLimiter | None = None


def limiter() -> RateLimiter:
    global _limiter
    if _limiter is None:
        _limiter = RateLimiter.from_env()
    return _limiter


def serve_pdfs() -> bool:
    """Serve corpus PDFs and highlighted page images. On by default for local use; the public
    demo sets SERVE_PDFS=false because most papers are not redistributable (gap M8)."""
    return os.getenv("SERVE_PDFS", "true").strip().lower() not in {"0", "false", "no"}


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
    "a",
    "an",
    "and",
    "by",
    "for",
    "from",
    "in",
    "is",
    "me",
    "of",
    "paper",
    "the",
    "to",
    "what",
    "which",
    "with",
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


_LIGATURES = str.maketrans({"ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl"})
# A run of fewer matching words than this is treated as a coincidence (for example "of the
# model"), not as part of the cited chunk.
_MIN_RUN_WORDS = 4


def _word_key(token: str) -> str:
    return re.sub(r"[^0-9a-z]", "", token.translate(_LIGATURES).lower())


def chunk_region_rectangles(page: pymupdf.Page, text: str) -> list[pymupdf.Rect]:
    """Locate the cited chunk's own words on the page, one rectangle per text line.

    Chunks keep no coordinates, so the chunk's word sequence is aligned to the page's word
    sequence (difflib); runs of at least _MIN_RUN_WORDS words count. This marks the region the
    answer was taken from, not every place a query word happens to appear (gap S38).
    """
    page_words = page.get_text("words")  # (x0, y0, x1, y1, word, block, line, word_no)
    keyed = [(index, _word_key(word[4])) for index, word in enumerate(page_words)]
    keyed = [(index, key) for index, key in keyed if key]
    chunk_keys = [key for key in (_word_key(token) for token in text.split()) if key]
    matcher = SequenceMatcher(None, [key for _, key in keyed], chunk_keys, autojunk=False)
    lines: dict[tuple[int, int], pymupdf.Rect] = {}
    for block in matcher.get_matching_blocks():
        if block.size < _MIN_RUN_WORDS:
            continue
        for offset in range(block.size):
            word = page_words[keyed[block.a + offset][0]]
            line = (word[5], word[6])
            rectangle = pymupdf.Rect(word[:4])
            lines[line] = lines[line] | rectangle if line in lines else rectangle
    return list(lines.values())


def highlight_rectangles(page: pymupdf.Page, text: str, query: str = "") -> list[pymupdf.Rect]:
    """Highlight the cited chunk's region; fall back to query phrases if it cannot be found."""
    region = chunk_region_rectangles(page, text)
    if region:
        return region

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
    if not serve_pdfs():
        raise HTTPException(status_code=404, detail="PDFs are not served by this deployment.")
    return FileResponse(paper_path(doc_id), media_type="application/pdf")


@router.get("/evidence/{chunk_id}/highlight")
def highlight_evidence(chunk_id: str, request: Request, q: str = "") -> Response:
    """Render a cited page and mark excerpts that match the evidence chunk."""
    if not serve_pdfs():
        raise HTTPException(status_code=404, detail="PDFs are not served by this deployment.")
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


def _support_min_score() -> float:
    """Answers whose cited text supports them less than this are refused (0 turns it off).

    0.4 was chosen on 2026-12-08 (eval/results/support_eval_2026-12-08_run3_lexical.json):
    it refused R08 (NeRF, answered from model knowledge) and the misread table answers G108
    and G109, and none of the 61 answers the judge rated fully faithful.
    """
    return float(os.getenv("SUPPORT_MIN_SCORE", "0.4"))


@router.post("/answer", response_model=AnswerResponse)
def answer(payload: AnswerRequest, request: Request) -> AnswerResponse:
    # Checked first, so a rejected request costs no retrieval CPU and no provider tokens.
    client = request.client.host if request.client else "unknown"
    allowed, retry_after, reason = limiter().check(client)
    if not allowed:
        log_request({"query": payload.query, "status": 429, "error": f"rate_limited_{reason}"})
        message = (
            "The demo's daily answer budget is used up; it resets at 00:00 UTC."
            if reason == "daily_cap"
            else "Too many questions in the last minute; please wait and try again."
        )
        raise HTTPException(status_code=429, detail=message, headers={"Retry-After": str(retry_after)})
    # Server-side stage timings in milliseconds. A provider call is one attempt
    # (create_llm_client sets max_retries=0), so "generate" never includes rate-limit waits
    # or retries; those happen in the client and are recorded there.
    started = time.perf_counter()
    timings: dict[str, float] = {}
    # Everything the request log records; filled in as the request proceeds and written in
    # the finally block, so failures are logged too.
    log: dict = {
        "query": payload.query,
        "retrieve_k": payload.retrieve_k,
        "rerank_k": payload.rerank_k,
        "status": 200,
        "timings_ms": timings,
    }

    def lap(stage: str, since: float) -> float:
        now = time.perf_counter()
        timings[stage] = round((now - since) * 1000, 1)
        return now

    trace = answer_trace(payload.query)
    trace.__enter__()
    try:
        actionable = is_actionable_question(payload.query)
        mark = lap("validate_ms", started)
        if not actionable:
            timings["total_ms"] = round((time.perf_counter() - started) * 1000, 1)
            log.update(refused=True, refusal_reason="validation", citations=0)
            # Traced too (gap M3: validation refusals used to return before the trace began).
            trace.update(output={"refused": True, "refusal_reason": "validation", "timings_ms": timings})
            return AnswerResponse(
                answer=(
                    "Please ask a complete research question so I can retrieve "
                    "the right evidence. For example: 'What is image segmentation?'"
                ),
                citations=[],
                retrieved_count=0,
                reranked_count=0,
                refused=True,
                refusal_reason="validation",
                timings_ms=timings,
            )

        prompt = load_prompt()
        prompt_info = {
            "prompt_version": prompt.version,
            "prompt_sha256": prompt.sha256,
            "generator_model": get_llm_settings().model,
        }
        log.update(prompt_info)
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
        reranked_ids = [c["chunk_id"] for c in reranked]
        log["reranked_chunk_ids"] = reranked_ids
        trace.update(metadata={"reranked_count": len(reranked), "chunk_ids": reranked_ids})

        usage: dict[str, int] = {}
        log["usage"] = usage
        try:
            answer_text, citation_ids, refused = generate_cited_answer(payload.query, reranked, usage)
        except ProviderRateLimitError as error:
            # Our dependency is temporarily unavailable, not broken: 503, and pass on
            # the provider's Retry-After so clients wait instead of hammering it.
            lap("generate_ms", mark)
            log.update(status=503, error="provider_rate_limit", error_detail=str(error)[:300])
            trace.update(output={"error": str(error), **prompt_info, "timings_ms": timings}, level="ERROR")
            headers = {"Retry-After": str(error.retry_after)} if error.retry_after else None
            raise HTTPException(status_code=503, detail=str(error), headers=headers) from error
        except GenerationError as error:
            lap("generate_ms", mark)
            log.update(status=502, error="generation", error_detail=str(error)[:300])
            trace.update(output={"error": str(error), **prompt_info, "timings_ms": timings}, level="ERROR")
            raise HTTPException(status_code=502, detail=str(error)) from error
        mark = lap("generate_ms", mark)

        by_id = {chunk["chunk_id"]: chunk for chunk in reranked}
        refusal_reason = "generator" if refused else None
        support_score = None
        if not refused:
            # Gap S20: valid IDs are not enough; the cited text must support the answer.
            support_score = lexical_support(answer_text, [by_id[cid]["text"] for cid in citation_ids])["score"]
            if support_score < _support_min_score():
                # Keep what was withheld, for diagnosing false refusals (the client never sees it).
                log.update(withheld_answer=answer_text[:500], withheld_citation_ids=citation_ids)
                answer_text, citation_ids, refused = prompt.refusal, [], True
                refusal_reason = "unsupported"
        lap("support_ms", mark)

        pdfs = serve_pdfs()
        citations = [
            Citation(
                chunk_id=chunk_id,
                doc_id=by_id[chunk_id]["doc_id"],
                page_number=int(by_id[chunk_id]["page_number"]),
                chunk_type=by_id[chunk_id]["chunk_type"],
                source_image_path=by_id[chunk_id].get("source_image_path"),
                paper_path=(
                    f"/papers/{quote(by_id[chunk_id]['doc_id'], safe='')}#page={by_id[chunk_id]['page_number']}"
                    if pdfs
                    else None
                ),
                highlight_path=(
                    f"/evidence/{quote(chunk_id, safe='')}/highlight?q={quote(payload.query, safe='')}"
                    if pdfs
                    else None
                ),
                source_url=source_url(by_id[chunk_id]["doc_id"]),
                paper_title=paper_title(by_id[chunk_id]["doc_id"]),
            )
            for chunk_id in citation_ids
        ]
        timings["total_ms"] = round((time.perf_counter() - started) * 1000, 1)
        log.update(
            refused=refused,
            refusal_reason=refusal_reason,
            support_score=support_score,
            citations=len(citation_ids),
            cited_chunk_ids=citation_ids,
        )
        response = AnswerResponse(
            answer=answer_text,
            citations=citations,
            retrieved_count=len(retrieved),
            reranked_count=len(reranked),
            refused=refused,
            retrieved_chunk_ids=[chunk["chunk_id"] for chunk in retrieved],
            reranked_chunk_ids=reranked_ids,
            **prompt_info,
            usage=usage,
            timings_ms=timings,
            refusal_reason=refusal_reason,
            support_score=support_score,
        )
        # The prompt version is also in the output, so it is recorded even if the tracing
        # backend replaces rather than merges metadata between updates.
        trace.update(
            output={
                "answer": answer_text,
                "citation_ids": citation_ids,
                "refused": refused,
                **prompt_info,
                "refusal_reason": refusal_reason,
                "support_score": support_score,
                "usage": usage,
                "timings_ms": timings,
            }
        )
        return response
    except HTTPException:
        raise
    except Exception as error:
        # Anything unexpected (a broken index, a missing file) is a 500; log its type.
        log.update(status=500, error=type(error).__name__, error_detail=str(error)[:300])
        raise
    finally:
        timings.setdefault("total_ms", round((time.perf_counter() - started) * 1000, 1))
        log_request(log)
        trace.__exit__(None, None, None)
        flush_traces()
