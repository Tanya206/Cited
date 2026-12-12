# CI gate red-build proof, corpus v2 (2026-12-11)

Supersedes `ci_gate_red_build_2026-12-10.md`, which was measured on the first, shorter corpus
(2-4 page papers, 21 of 40 answers on page 1).

Corpus v2: 16 fictional papers of 4-5 pages (65 pages), 40 questions with answers on pages
1/2/3/4/5 = 7/13/9/9/2. Windows 11, Python 3.14. Each break is applied in memory by
`python scripts/ci_gate_breaks.py <break>`; the gate and baseline are unchanged.

Baseline (`eval/ci_gate_baseline.json`, two runs gave identical per-item scores):

| step | k | page hits | page MRR |
|---|---|---|---|
| vector | 6 | 31/40 | 0.559 |
| bm25 | 6 | 34/40 | 0.522 |
| hybrid + expansion | 20 | 36/40 | 0.613 |
| served (hybrid + expansion + rerank) | 6 | 33/40 | 0.563 |

Index: 332 chunks, mean 133.6 tokens.

Checks (fail when current < baseline - tolerance):
- served@6 page hits (1 question);
- served@6 page MRR (0.03);
- pool@20 page hits (1 question);
- vector@6 page hits (1 question);
- bm25@6 page hits (1 question);
- chunk count and mean chunk length (15%).

| Break | Served hits | Served MRR | Pool@20 | Vector@6 | Index | Gate |
|---|---|---|---|---|---|---|
| RRF output shuffled | 28 | 0.506 | 35 | 31 | unchanged | **FAIL** (served hits, MRR) |
| BM25 dropped from fusion | 29 | 0.525 | 34 | 31 | unchanged | **FAIL** (served hits, MRR, pool) |
| Chunks 400 -> 50 tokens | 35 | 0.625 | 36 | — | 1,087 chunks, 39.0 tokens | **FAIL** (index shape only) |
| bge query instruction removed | 33 | 0.563 | 36 | 27 | unchanged | **FAIL** (vector@6 only) |

Findings:
- 50-token chunks *raise* page hits, because a tiny chunk matches a narrow question very precisely.
  But a 50-token chunk gives the generator a sentence instead of a paragraph. Page metrics cannot
  see that loss, so the index-shape check catches it.
- With the query prefix removed, vector-only search loses 4 questions, but the served pipeline stays
  at 33/40 because BM25 and the reranker recover them. The per-retriever checks were added so a
  regression hidden by fusion still fails the build; on the first corpus this break passed (S29).

## Confirmed on CI (GitHub Actions, Linux, 2026-12-12)

A branch `ws/5e-red-demo` (commit 0424011, now deleted) removed BM25 from fusion in
`app/core/retrieval.py` itself, not in memory, and was pushed. CI run #49 failed:

| Check | Current | Baseline | Threshold | Result |
|---|---|---|---|---|
| served@6 page hits | 29 | 33 | 32 | FAIL |
| served@6 page MRR | 0.525 | 0.5629 | 0.5329 | FAIL |
| pool@20 page hits | 34 | 36 | 35 | FAIL |
| vector@6 page hits | 31 | 31 | 30 | PASS |
| bm25@6 page hits | 34 | 34 | 33 | PASS |
| chunk count | 332 | 332 | 282.2-381.8 | PASS |
| mean chunk tokens | 133.6 | 133.6 | 113.6-153.6 | PASS |

The numbers equal the local in-memory break above (Windows), so the gate gives the same result on
both platforms. `hybrid` equalled `vector` on every row (fusing with an empty list returns the
vector ranking), which is how the report localises the fault to fusion.

The same run also failed the lint job: the break left `bm25_results` assigned and unused (ruff
F841). The clean builds before it (runs #46 branch, #47 pull request, #48 `main`) all passed.
