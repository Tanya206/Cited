# 004: CI gates on deterministic retrieval over a synthetic corpus

Date: 2026-12-10. Status: accepted (tolerance pending owner approval). Decision D3, workstream 5E,
gap M7.

## Context

CI ran pytest and checked that the golden files are well-formed. Nothing checked retrieval
quality, so a change that made retrieval worse could merge with a green build. The real corpus
cannot be used in CI: the papers are copyrighted, the repository is public, and `data/` is not in
git. Ragas cannot gate either: it needs an LLM, a credential and quota on every run, and it is not
deterministic (`docs/EVALUATION.md`; D3).

## Decision

1. **A synthetic corpus that looks like research papers to the extractor.** 16 fictional papers
   (`tests/fixtures/ci_corpus`), written as YAML and rendered to PDF with PyMuPDF:
   - one shared topic and four shared fictional benchmarks;
   - Related Work sections that quote other papers' numbers;
   - grid tables and booktabs tables, `Table 1:` and `TABLE I:` captions;
   - one- and two-column layouts, a 27-row table, figures, equations and appendices.

   PDFs, Docling sidecars and 40 questions are committed. Question pages are located from evidence
   quotes in the PDFs, not typed by hand.
2. **The real pipeline, unchanged.** `eval/ci_gate.py` calls the same extraction, chunking,
   embedding, BM25, fusion, expansion and reranking functions as the offline build and `/answer`,
   and the same scoring code as `eval/run_ladder.py`.
3. **Gate checks.** The build fails when any of these holds:
   - served top-6 page hits drop by more than 1 question;
   - served page MRR drops by more than 0.03;
   - top-20 pool page hits drop by more than 1 question;
   - chunk count or mean chunk length moves by more than 15%.

   Baseline: `eval/ci_gate_baseline.json`. An intended change is accepted by `--write-baseline` in
   the same pull request, so the new numbers appear in the diff.
4. **Lint.** ruff with an explicit rule set (F, E, W, I, B, UP) in its own fast job.

## Measurements (2026-12-10, Windows 11, Python 3.14)

**Baseline** (40 questions, 156 chunks):

| | page hits | page MRR |
|---|---|---|
| served (hybrid + expansion + rerank @6) | 38/40 | 0.709 |
| candidate pool @20 | 40/40 | — |

Two runs gave identical per-item scores.

**Red-build proof** (`eval/results/ci_gate_red_build_2026-12-10.md`):

| break | result |
|---|---|
| RRF output shuffled | fails (36/40) |
| BM25 dropped from fusion | fails (35/40) |
| chunks 400 → 50 tokens | passed until the index-shape check was added; fails since (517 chunks, 39.7 tokens) |
| bge query instruction removed | passes; only vector-only MRR moved (0.826 → 0.801) |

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
- **Easier than the real corpus** (38/40 vs 48/60 at the served config), so the gate has little
  room to show improvements; MRR has more.
- **Resolution is one question in 40.** A regression confined to one retriever can be absorbed by
  fusion and reranking (the query-prefix break) and shows only in the per-step table.
- **First CI run is the real check.** CI runs Linux; float differences can swap near-tied chunks.
  If the first Linux run differs from the Windows baseline, the baseline is taken from CI.
- **Findings on the way** (logged in `docs/GAPS.md`): ligature characters in half the real index
  (S27), the abstract read after both columns on two-column first pages (S28), and a stale-payload
  bug in `scripts/ask_ids.py` (fixed).
