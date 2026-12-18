# Architecture

Cited answers questions about a 44-paper corpus on unsupervised and self-supervised
segmentation (`PAPERS.md`), and every answer carries citations that point to retrieved chunks.
The system has two paths: an **offline build** that turns PDFs into indexes, and an **online
query path** that answers one question. Decision records are in `docs/decisions/`; the
reasons behind every change, with measurements, are in `docs/CHANGES.md`.

## Offline build (run once, or after the corpus or extraction changes)

```mermaid
flowchart LR
  P[PDFs<br/>data/raw_papers] --> E[extract.py<br/>PyMuPDF: body, captions,<br/>tables as Markdown]
  P -. separate venv .-> D[docling_tables.py<br/>Docling table sidecars]
  E --> C[chunking.py<br/>400 tokens, 70 overlap<br/>strip running headers]
  D --> C
  C --> J[(chunks.jsonl<br/>3,001 chunks)]
  J --> V[embeddings.py<br/>bge-small-en-v1.5]
  J --> B[bm25_index.py<br/>bm25s]
  V --> CH[(Chroma, cosine)]
  B --> BI[(BM25 index)]
```

Order matters: `extract.py` -> `chunking.py` -> `embeddings.py` -> `bm25_index.py`. Each step
reads the previous step's files from `data/` (gitignored: the papers are not ours to publish).

| Stage | What it does | Why this way | Known failure modes |
|---|---|---|---|
| Extraction (`app/ingestion/extract.py`) | Typed page elements with page numbers: body text, captions (including Roman numerals, "TABLE I"), tables as Markdown | Provenance per page is what makes page-level citation possible | Booktabs tables (horizontal rules only) are missed by PyMuPDF; figures and equations are not extracted |
| Table reliability checks | A table is used only if it passes checks (a numeric-only header is suspicious); body text under a table is removed only if 80% of the block lies inside a *usable* table | D4: never silently remove text. An audit found 38 blocks deleted by the old rule | A box covering only some columns can pass (SAM p20) |
| Docling tables (`scripts/docling_tables.py`) | Runs in a separate venv and writes sidecar JSON per paper; added as *extra* table chunks | D1: Docling is far better on clean results tables, but merges side-by-side tables and collapses merged cells; those are flagged and not embedded | Merged-cell collapse left blank cells in G106's table |
| Chunking (`app/core/chunking.py`) | Token-aware 400/70 split; tables whole, or row-split with the header repeated; repeated page headers removed | bge-small reads 512 tokens; headers made the reranker score every page of a paper as matching its title (gap S30) | Page 1 and footers never touched (owner decision) |
| Dense index (`app/core/embeddings.py`) | bge-small-en-v1.5, normalised, in Chroma (cosine) | Small, CPU-friendly, strong on retrieval benchmarks for its size | Weak on exact numbers and rare tokens, which BM25 covers |
| Lexical index (`app/core/bm25_index.py`) | bm25s over the same chunks | Exact terms: method names, dataset names, numbers | No synonyms |

## Online query path (one request to `POST /answer`)

```mermaid
flowchart LR
  Q[Question] --> VA{Validate<br/>actionable?}
  VA -- no --> R1[Refusal:<br/>validation]
  VA -- yes --> X[Expand query<br/>procedural cues]
  X --> VS[Vector top 20]
  X --> BS[BM25 top 20]
  VS --> F[RRF fusion<br/>k=10, top 20]
  BS --> F
  F --> RR[Cross-encoder rerank<br/>MiniLM-L-6, top 6]
  RR --> G[LLM: gpt-oss-20b on Groq<br/>JSON answer + chunk IDs<br/>prompt answer_v1]
  G --> CV{Cited IDs among<br/>the 6 shown?}
  CV -- no, after 1 repair --> R2[Refusal:<br/>generator]
  CV -- yes --> SC{Support check<br/>score >= 0.4?}
  SC -- no --> R3[Refusal:<br/>unsupported]
  SC -- yes --> A[Answer + citations<br/>paper title, page, highlight]
```

| Stage | Code | Design choice and evidence |
|---|---|---|
| Validation | `app/core/query_validation.py`, `app/models/schemas.py` | Rejects bare keywords before any spend: at least 3 words, and a question mark or a question opener; 3-1,000 characters in the schema |
| Hybrid retrieval | `app/core/retrieval.py` `hybrid_retrieve` | On golden v1 at k=6, hybrid finds the right page for 50/60 against 41 (vector) and 44 (BM25) (`eval/results/ladder_s30_2026-12-14/`) |
| RRF | `reciprocal_rank_fusion` (hand-written) | Rank-based, so the two retrievers' incomparable scores never need calibrating; k chosen by measurement (ADR 007) |
| Rerank | `app/core/reranker.py` | Reads question and passage together; wins on comparison questions, loses on procedural text; kept by ADR 005 |
| Generation | `app/core/generation.py`, `prompts/answer_v1.yaml` | Temperature 0, JSON with chunk IDs, one repair call; prompt versioned and hashed into every log line (ADR 001); model choice in ADR 008 |
| Citation validation | `generation.py` | Cited IDs must be among the 6 shown; otherwise repair once, then refuse |
| Support check | `app/core/support.py` | Valid IDs are not enough: probe R08 (NeRF) was answered from model memory with valid IDs. Lexical coverage plus "every number must be in the cited text", threshold 0.4 (ADR 002) |
| Display | `frontend/streamlit_app.py`, `frontend/render.py` | Real paper titles (`app/core/paper_titles.json`), the cited page with the chunk's lines highlighted (gap S38), output always HTML-escaped |

## Serving

- **FastAPI** (`app/main.py`, `app/api/routes.py`):
  - `/answer`, `/health`, `/papers/{doc_id}` and `/evidence/{chunk_id}/highlight`.
  - The last two exist only when `SERVE_PDFS` is true, which is the default locally and `false`
    on the public demo.
  - All models load once at startup.
- **Streamlit UI** (`frontend/`) calls the API.
- **Protection** (`app/core/rate_limit.py`): a per-client rate limit and a daily answer cap.
  The demo uses 2 per minute and 60 per day.
  - Our own limits return 429 with `Retry-After`. When the provider's limit is hit, the API
    returns 503 and passes on the provider's `Retry-After`, not 502.
- **Docker:**
  - The image is built in two stages, with the models baked in, and runs as non-root uid 10001.
  - `docker-compose.yml` runs locally.
  - `docker-compose.demo.yml` layers the public-demo settings on top: the API port is not
    published, `SERVE_PDFS=false`, and the rate limits are set.
- **Deployment:** AWS t3.small (2 vCPU, 2 GiB), Mumbai. The image is built on the laptop and
  shipped as a file (`docs/DEPLOYMENT.md`). Measured on the instance:
  - API peak memory: 1,206 MiB.
  - Answers: 4.3-9.1 s.

## Observability

- Every `/answer` request writes one JSON line to `logs/requests.jsonl` (`app/core/request_log.py`).
  It contains:
  - the per-stage timings;
  - the prompt version and its SHA-256;
  - the generator model;
  - the reranked chunk IDs and token usage;
  - the refusal reason and support score;
  - the withheld answer, when a refusal hid one.
- Langfuse tracing is optional (`app/core/observability.py`).
- `eval/request_report.py` turns the log into p50/p95/p99, citation coverage, refusal rate and
  failure rate.
- `docs/RUNBOOK.md` has the measured baselines and an injected-outage postmortem.
- The S39 diagnosis (2026-12-18) was made from one log line. It showed that retrieval and the
  model were right and the support check was wrong.

## Evaluation and CI

- **Golden sets:**
  - v1 (68 items) is frozen.
  - v2 has 101 items, of which 90 are answerable. It includes table questions, refusal probes
    and provenance per item.
- **Retrieval:** `eval/run_ladder.py` measures vector, BM25, hybrid, expansion and rerank at k=6
  and k=20, with paired McNemar tests. No LLM calls.
- **Answer quality:** `eval/run_ragas.py` runs all four Ragas metrics. It is resumable per item
  and per metric, and records the judge in every result.
  - Final run: n=73 (`eval/results/FINAL_2026-12-16.md`).
- **CI** (ADR 004):
  - pytest and ruff;
  - a deterministic retrieval gate on a committed synthetic 16-paper corpus
    (`tests/fixtures/ci_corpus`).
  - The build fails if page hits drop by more than 1 question or page MRR drops by more than 0.03.
  - Ragas is not a gate: it needs credentials and is not deterministic.

## What breaks at scale, and what would change

| Pressure | What breaks first | Change |
|---|---|---|
| 100x documents (about 300K chunks) | Not measured. Extraction time, index RAM and the t3.small's 2 GiB grow roughly linearly; the BM25 index is held in memory | Batch extraction jobs; a vector store with sharding (for example Qdrant or pgvector); BM25 in OpenSearch |
| 100 queries per second | The reranker: about 1.1 s of CPU per request on the laptop, 3-4 s on t3.small, 20 pairs per request | Batch pairs across requests on a GPU, shrink the pool, or distil to a smaller reranker; async workers and a queue in front |
| Generator quota | Groq free tier: about 2 answers per minute | Paid tier or self-hosted model; cache answers for repeated questions |
| Cold start | Models load at startup (about 1 GiB resident) | Keep one warm instance; models are baked into the image, so there is no download |
