# 004: CI gates on deterministic retrieval over a synthetic corpus

Date: 2026-12-10, revised 2026-12-11 (corpus v2). Status: accepted; tolerance approved by the owner 2026-12-15. Decision D3, workstream 5E,
gap M7.

## Context

CI ran pytest and checked that the golden files are well-formed. Nothing checked retrieval
quality, so a change that made retrieval worse could merge with a green build. The real corpus
cannot be used in CI: the papers are copyrighted, the repository is public, and `data/` is not in
git. Ragas cannot gate either: it needs an LLM, a credential and quota on every run, and it is not
deterministic (`docs/EVALUATION.md`; D3).

## Decision

1. **A synthetic corpus that looks like research papers to the extractor.** 16 fictional papers of
   4-5 pages (`tests/fixtures/ci_corpus`), written as YAML and rendered to PDF with PyMuPDF:
   - one shared topic and four shared fictional benchmarks;
   - Related Work sections that quote other papers' numbers;
   - grid tables and booktabs tables, `Table 1:` and `TABLE I:` captions;
   - one- and two-column layouts, a 27-row table, figures, equations and appendices;
   - ablation, per-class and analysis sections, and reference lists of 14-36 entries, so answers
     sit deep in a paper among many similar tables.

   PDFs, Docling sidecars and 40 questions are committed. Question pages are located from evidence
   quotes in the PDFs, not typed by hand. Answers are spread over pages 1-5 (7/13/9/9/2).
2. **The real pipeline, unchanged.** `eval/ci_gate.py` calls the same extraction, chunking,
   embedding, BM25, fusion, expansion and reranking functions as the offline build and `/answer`,
   and the same scoring code as `eval/run_ladder.py`.
3. **Gate checks.** The build fails when any of these holds:
   - served top-6 page hits drop by more than 1 question;
   - served page MRR drops by more than 0.03;
   - top-20 pool page hits drop by more than 1 question;
   - vector-only or BM25-only top-6 page hits drop by more than 1 question;
   - chunk count or mean chunk length moves by more than 15%.

   Baseline: `eval/ci_gate_baseline.json`. An intended change is accepted by `--write-baseline` in
   the same pull request, so the new numbers appear in the diff.
4. **Lint.** ruff with an explicit rule set (F, E, W, I, B, UP) in its own fast job.

## Measurements (2026-12-11, corpus v2, Windows 11, Python 3.14)

**Baseline** (40 questions, 332 chunks):

| | page hits | page MRR |
|---|---|---|
| vector @6 | 31/40 | 0.559 |
| BM25 @6 | 34/40 | 0.522 |
| served (hybrid + expansion + rerank @6) | 33/40 | 0.563 |
| candidate pool @20 | 36/40 | 0.613 |

Two runs gave identical per-item scores. For comparison, the served pipeline finds the right page
for 48 of 60 questions (80%) on the real corpus; here it is 33 of 40 (83%).

**Red-build proof** (`eval/results/ci_gate_red_build_2026-12-11.md`):

| break | result |
|---|---|
| RRF output shuffled | fails (served 28/40) |
| BM25 dropped from fusion | fails (served 29/40, pool 34/40) |
| chunks 400 -> 50 tokens | fails on index shape (1,087 chunks); page hits rose to 35/40 |
| bge query instruction removed | fails on vector@6 (31 -> 27); served unchanged |

**On CI (Linux, GitHub Actions, 2026-12-12).** The clean build passed on the branch push, the
pull request and `main` after the merge (runs #46, #47, #48), so the Windows baseline holds on
Linux. A pushed branch with BM25 removed from fusion in `app/core/retrieval.py` (run #49) failed
the gate with exactly the local numbers: served 29/40, MRR 0.525, pool 34/40. Vector@6, BM25@6 and
index shape passed, which points at fusion rather than at either retriever, and `hybrid` equalled
`vector` on every number. That run also failed lint (an unused variable left by the break), so
the lint job did its job before the gate did.

**Baseline re-recorded 2026-12-13 (S27).** Folding ligatures at chunk time changed the CI index
(316 ligatures in the rendered PDFs): served @6 33 -> 32, pool @20 36 -> 37, vector @6 31 -> 29,
331 chunks. On the real corpus the same change lost no served question (v1 48/60 unchanged, v2
75 -> 77/90). Against the new baseline the query-prefix break moves vector @6 by one question only
and passes, so that invariant is now covered by a unit test (`tests/test_query_prefix.py`);
see `eval/results/ci_gate_red_build_2026-12-11.md`. Lesson: a metric gate has a resolution, and
configuration invariants belong in unit tests.

**History.** The first corpus (2026-12-10) had 2-4 page papers with 21 of 40 answers on page 1, and
the served pipeline scored 38/40. The owner declined to push it. The papers were lengthened, 15
questions were replaced with ones about later pages and with less literal wording, and the
per-retriever checks were added after the query-prefix break passed on the first corpus.

## Options considered

| Option | Why not chosen |
|---|---|
| Ragas in CI | LLM cost and credentials per run, non-deterministic; stays an offline job (D3) |
| Real open-licence (CC-BY) arXiv papers | Realistic, but licence checking per paper and megabytes of PDFs; less control over the traps the questions test. Viable later as a second fixture |
| Committing chunk IDs and metadata only | Cannot rebuild an index, so it would not test extraction, chunking or embedding |
| No index-shape check | The chunk-size break passed: page-level metrics cannot see context loss |

## Consequences and limits

- **Proves no regression, not quality.** The same author wrote papers and questions, so questions
  match the text closely; real-corpus numbers stay the quality evidence.
- **Shorter than real papers** (4-5 pages, about 1,400 words each). Difficulty is similar by
  measurement (83% vs 80% served page hits); it was not tuned to a target.
- **Resolution is one question in 40.** Changes smaller than that pass unless they move MRR by 0.03.
- **Per-retriever checks can fail on a harmless change**, for example a better embedder that moves
  questions between vector and BM25. That is accepted: the PR re-records the baseline and the
  reviewer sees why.
- **Platform drift.** CI runs Linux; float differences could swap near-tied chunks. The first
  Linux runs matched the Windows baseline exactly (2026-12-12). A future library or runner
  update could still move a near-tie; if so, the baseline is re-recorded from CI in its own PR.
- **Findings on the way** (logged in `docs/GAPS.md`): ligature characters in half the real index
  (S27), the abstract read after both columns on two-column first pages (S28), and a stale-payload
  bug in `scripts/ask_ids.py` (fixed).

## Tolerance decision (owner, 2026-12-15)

Kept as is: 1 question, 0.03 page MRR, 15% index shape. A strict gate (0 questions, MRR 0.001)
was considered, because the gate measured as deterministic (identical repeated runs; Linux CI
equal to the Windows baseline). Not adopted. Reasons: one question in 40 is the gate's
resolution; a tolerance absorbs a near-tie swapped by a future library or runner update without
a red build on an unchanged codebase; changes smaller than one question are covered by unit
tests for configuration invariants (`tests/test_query_prefix.py`) and by the real-corpus ladders
run before each merge that touches retrieval. Known cost: a regression of exactly one question
passes the gate (the query-prefix break did). Revisit if a one-question regression reaches main
unnoticed.

