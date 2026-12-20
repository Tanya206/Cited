# Cited

A retrieval-augmented question-answering system over 44 research papers on unsupervised and
self-supervised segmentation. Every answer cites the chunks it came from. Citations are checked
in code, and an answer the cited text does not support is refused instead of shown. The project
covers the whole path from PDFs to a deployed demo:

- PDF extraction with table handling;
- hybrid retrieval, fusion and reranking;
- cited generation with refusals;
- Ragas evaluation, a deterministic CI quality gate, request tracing;
- a Docker deployment on AWS.

Every number below comes from a committed script and a recorded configuration. They are
measured against a golden set written by the author (and, for many table items, by Claude Code),
so they are not accuracy claims (see "Caveats").

## Demo

https://github.com/user-attachments/assets/3047b327-c23f-437a-9031-18d3cd78a6ab

**Live demo:** http://13.201.82.150 (AWS EC2 t3.small, Mumbai). Plain HTTP and a bare IP
address, limited to 2 answers a minute per visitor and 60 a day in total to protect the free
generator quota. The public demo does not serve the PDFs, so the highlighted-page view is local only (see
"Quickstart"). The address changes if the instance is restarted; if it does not load, run the
project locally.

| A cited answer | The cited passage, highlighted in the paper |
|---|---|
| ![Answer to "What is SimCLR? Where is it used?" with retrieved and reranked counts](docs/images/answer.png) | ![SimCLR paper page 1 with the cited passage highlighted](docs/images/highlight.png) |
| **A refusal: the topic is not in the corpus** | **One request traced in Langfuse** |
| ![Refusal for "What is NeRF?"](docs/images/refusal.png) | ![Langfuse trace with support score, token usage and per-stage timings](docs/images/langfuse.png) |

The highlighted page is from Chen et al., *A Simple Framework for Contrastive Learning of Visual
Representations* (arXiv:2002.05709), shown to illustrate the evidence view. The trace shows the
support score, the token usage of the one provider call, and where the 2.3 s went: rerank
1.23 s, generation 0.90 s, retrieval 0.16 s.

## Architecture

```mermaid
flowchart LR
  subgraph Offline build
    P[44 PDFs] --> E[PyMuPDF extraction<br/>+ Docling tables]
    E --> C[Chunks<br/>400 tokens, 70 overlap]
    C --> V[(Chroma<br/>bge-small)]
    C --> B[(BM25)]
  end
  subgraph Query path
    Q[Question] --> VA{Validate}
    VA --> R[Vector + BM25<br/>top 20 each]
    V -.-> R
    B -.-> R
    R --> F[RRF fusion]
    F --> RR[Cross-encoder<br/>rerank to 6]
    RR --> G[LLM answer<br/>JSON + chunk IDs]
    G --> CK{IDs valid and<br/>text supports it?}
    CK -- yes --> A[Answer + citations<br/>+ highlighted page]
    CK -- no --> X[Refusal]
  end
```

Stage by stage, with the reason for each choice: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Results

Index of 2026-12-14 (3,001 chunks). Generator `openai/gpt-oss-20b` on Groq, temperature 0,
prompt `answer_v1`; retrieve 20, rerank to 6.

**Retrieval: is the right page among what the model sees?** No LLM calls; golden v2, n=90
answerable questions, k=6 (`eval/results/ladder_s30_2026-12-14/`).

| Configuration | page hit @6 | page MRR @6 | page hit @20 |
|---|---|---|---|
| Vector only (bge-small) | 65/90 (0.722) | 0.484 | 84/90 |
| BM25 only | 66/90 (0.733) | 0.486 | 80/90 |
| Hybrid (RRF) | 76/90 (0.844) | 0.534 | 83/90 |
| Hybrid + rerank (served) | **80/90 (0.889)** | **0.592** | 83/90 |

- Hybrid over vector-only on golden v1: 9 questions gained, 0 lost at k=6 (exact McNemar
  p = 0.004).
- The rerank gain is not statistically significant at this n (ADR 005).

**Answer quality** (Ragas 0.3.9, all four metrics). n=73: the answered items of 90. Judge
`nvidia/nemotron-3-ultra-550b-a55b`, a separate provider from the generator; run 2026-12-15
(`eval/results/FINAL_2026-12-16.md`).

| Metric | Mean | 95% CI |
|---|---|---|
| Faithfulness | 0.917 | 0.859-0.964 |
| Answer relevancy | 0.884 | 0.852-0.914 |
| Context precision | 0.754 | 0.696-0.809 |
| Context recall | 0.925 | 0.863-0.979 |

**Refusals:**

| | Result |
|---|---|
| Must-refuse items and out-of-scope probes refused | 22/25 |
| False refusals on answerable questions | 17/90 (18.9%) |

- Of the 17 false refusals:
  - 7 came from the generator: the evidence was not in the 6 chunks it was shown, and in 5 of
    those the reranker had dropped it.
  - 10 came from the support check: 8 were paraphrases, and 2 cited the wrong chunk.

**Tables:** 18/26 answerable table questions contain every required number (deterministic
check).

**Latency and cost:**

| Setting | Measurement |
|---|---|
| Laptop, 1,000 requests, model stubbed | Retrieve p50 36.7 ms; rerank p50 1,106 ms, p99 1,457 ms (95% of local time) |
| Laptop, real model, 85 answers | End to end p50 2.5 s, p95 3.3 s |
| AWS t3.small, 5 answers | 4.3-9.1 s end to end; API peak memory 1,206 MiB |

- Tokens: about 2,600 per request.
- Estimated cost: about $0.0005 per request at Groq's published price (read 2026-12-08). The
  actual cost on the free tier is $0.

## Design decisions

| Decision | Why | Record |
|---|---|---|
| Hybrid retrieval fused with hand-written RRF | Vector search misses exact names and numbers; BM25 misses paraphrase. Fusion beats either alone (table above) | ADR 007 (RRF constant) |
| Cross-encoder rerank kept | Wins on comparison questions; costs about 1.1 s CPU; fails on procedural text | ADR 005 |
| Citation IDs validated, then a lexical support check | Valid IDs alone let a model answer from memory (probe R08, NeRF) | ADR 002 |
| Prompts as versioned YAML, hashed into every log line | Every result says which prompt produced it | ADR 001 |
| Docling for tables, as extra chunks only | Better on clean tables, wrong on merged cells; never delete body text | ADR 003 |
| CI gate on deterministic retrieval over a synthetic corpus | Ragas needs credentials, quota and is not deterministic; the real papers cannot be committed | ADR 004 |
| No LangChain orchestration | The pipeline is linear; plain code keeps each stage visible and testable | ADR 006 |
| Groq generator, NVIDIA NIM judge | Free, allowed behind a public demo; separate budgets so evaluation does not starve the demo | ADR 008 |

## Quickstart (local, Docker)

Requires Docker Desktop and a free Groq API key. The PDFs and indexes are not in the
repository (the papers are not redistributable): download the papers listed in
[PAPERS.md](PAPERS.md) into `data/raw_papers/` and build the indexes (next section) first.

```powershell
git clone https://github.com/Tanya206/Cited.git
cd Cited
copy .env.example .env    # then set GROQ_API_KEY in .env
docker compose up --build
```

Open http://localhost:8501. Locally, each citation can open the cited page with the evidence
highlighted. The public demo does not serve PDFs (`docker-compose.demo.yml` sets
`SERVE_PDFS=false`) and links to the paper's public page instead.

## Run without Docker, and rebuild the indexes

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu
python app\ingestion\extract.py
python app\core\chunking.py
python app\core\embeddings.py
python app\core\bm25_index.py
uvicorn app.main:app --port 8000
streamlit run frontend\streamlit_app.py
```

## API

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8765/answer -ContentType "application/json" `
  -Body '{"query": "How does SimCLR use data augmentation?"}'
```

(Port 8765 is the Docker compose mapping; 8000 when run with uvicorn directly.) The response has
- `answer`;
- `citations`: chunk ID, doc ID, paper title, page, and links;
- `refused` with `refusal_reason` (`validation`, `generator` or `unsupported`) and
  `support_score`;
- the retrieved and reranked chunk IDs, the prompt version and hash, the generator model, token
  `usage`, and `timings_ms` per stage.
Other routes:
- `GET /health`;
- `GET /papers/{doc_id}`, local only;
- `GET /evidence/{chunk_id}/highlight`, local only;
- interactive docs at `/docs`.

## Configuration

All configuration is through environment variables (`.env.example`).

| Variable | Default | Purpose |
|---|---|---|
| `GROQ_API_KEY` / `LLM_API_KEY` | none | Generator credential |
| `LLM_BASE_URL`, `LLM_MODEL` | Groq, `openai/gpt-oss-20b` | Any OpenAI-compatible generator |
| `PROMPT_VERSION` | `answer_v1` | Prompt file in `prompts/` |
| `SUPPORT_MIN_SCORE` | `0.4` | Support-check threshold (0 turns it off) |
| `SERVE_PDFS` | `true` | Serve PDFs and highlighted pages (`false` on the public demo) |
| `RATE_LIMIT_PER_MINUTE`, `DAILY_ANSWER_CAP` | demo: 2, 60 | Protect the free generator quota |
| `REQUEST_LOG_PATH` | `logs/requests.jsonl` | One JSON line per request |
| `RAGAS_*` | unset | Judge provider and model for evaluation |
| `LANGFUSE_*` | disabled | Optional tracing |
| `DOCLING_TABLES_DIR` | `data/docling_tables` | Docling table sidecars |

## Evaluation and tests

```powershell
python -m pytest -q                                          # unit tests (no data needed)
python -m eval.ci_gate                                       # CI retrieval gate, synthetic corpus
python -m eval.run_ladder --dataset eval/golden_v2.json      # retrieval ladder, no LLM calls
python -m eval.run_ragas --help                              # Ragas, needs a judge key
python -m eval.request_report                                # p50/p95/p99 from the request log
```

How the golden sets were built and reviewed: [docs/EVALUATION.md](docs/EVALUATION.md),
`eval/GOLDEN_REVIEW.md`. Incident handling and baselines: [docs/RUNBOOK.md](docs/RUNBOOK.md).
Deployment: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Known limitations

- **Booktabs tables are not detected** (horizontal rules only). Their values stay searchable as
  body text, without column structure. Figures and equations are not extracted.
- **The reranker drops procedural and algorithm text,** and was the main cause of the generator
  refusing answerable questions (5 of 7).
- **The support check is lexical:**
  - it refuses correct paraphrases (8 of 17 false refusals);
  - it cannot catch a real number copied from the wrong table row (G122, R11).
- **The golden set is small and self-written.** Doc hit is inflated because questions name
  methods. Categories with n <= 3 are not quoted.
- **One judge, one run.** The second-judge agreement check was not completed.
- **The generator is not deterministic** at temperature 0.
- **The free generator quota limits the demo** to about 60 answers per day.
- **Some query expansion and reranker rules are tuned to this corpus.**

The full list with evidence: [docs/GAPS.md](docs/GAPS.md).

## Caveats on the numbers

- **Circularity.** The golden questions were written by the author and by Claude Code, and the
  system under test is also an LLM pipeline. Ragas scores only answered items. Do not compare
  golden v1 numbers with v2 numbers.

## Project structure

```
app/
  ingestion/extract.py   PDF -> typed page elements
  core/                  chunking, embeddings, BM25, retrieval + RRF, reranker, generation,
                         support check, prompts loader, rate limit, request log, tracing
  api/routes.py          FastAPI routes
frontend/                Streamlit UI
prompts/                 versioned prompt files
eval/                    golden sets, ladder, Ragas, refusals, CI gate, results/
scripts/                 load test, Docling sidecars, deploy measurement, debugging tools
tests/                   pytest suite and the synthetic CI corpus
docs/                    architecture, decisions (ADRs), runbook, deployment, change log, gaps
```

## Roadmap

- Locate table chunks by their extracted bounding boxes instead of word alignment.
- A reranker trained on scientific text, compared on the ladder before adoption.
- An NLI or LLM support check for paraphrases, measured against the lexical one.
- A second Ragas judge for an agreement figure.
- HTTPS and a stable address for the demo (an Elastic IP and a domain; skipped for now to
  stay within the free credits).

## Licence and data

Code: MIT ([LICENSE](LICENSE)). The papers are not included and remain under their publishers'
terms. [PAPERS.md](PAPERS.md) lists them with links.
