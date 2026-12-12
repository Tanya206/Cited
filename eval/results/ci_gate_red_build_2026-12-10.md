# CI gate red-build proof (2026-12-10)

Each break was applied in memory to the real functions (no source edit) and the unchanged gate was
run: `python <scratch>/break_run.py <break> <out.json>`. Baseline: served (hybrid + expansion +
rerank, top 6) 38/40 page hits, page MRR 0.709; candidate pool (top 20) 40/40; index 156 chunks,
mean 135.5 tokens. Tolerance proposed: 1 question, 0.03 MRR, 15% index shape. Windows 11, Python 3.14.

| Break | Served page hits | Served MRR | Pool page hits | Index | Gate |
|---|---|---|---|---|---|
| RRF output shuffled | 36 | 0.758 | 38 | unchanged | **FAIL** (hits) |
| BM25 dropped from fusion | 35 | 0.702 | 37 | unchanged | **FAIL** (hits) |
| Chunks 400 -> 50 tokens | 38 | 0.714 | 39 | 517 chunks, 39.7 tokens | pass before the shape check; **FAIL** after it |
| bge query instruction removed | 38 | 0.709 | 39 | unchanged | pass (vector-only MRR 0.826 -> 0.801; below the gate's resolution) |

Two runs of the unbroken gate on the same machine gave identical per-item scores.

Findings: page-level retrieval cannot see a chunk-size regression (the page is still found; the
generator would get a fraction of the context), hence the index-shape snapshot check. A small
regression confined to one retriever is absorbed by fusion and reranking and shows only in the
per-step table.
