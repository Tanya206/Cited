# Status

Rewritten at the end of every session. Read this first, then the last entries of
`docs/CHANGES.md` and `docs/GAPS.md`.

**Last updated:** 2026-12-16
**Final answer-quality numbers:** `eval/results/FINAL_2026-12-16.md` (Ragas n=73, refusals,
tables, all on the 2026-12-14 index). Branch `ws/ragas-final`, committed, not pushed.
**5G:** branch `ws/5g-deploy` (demo protections, Dockerfile, compose, `docs/DEPLOYMENT.md`),
committed, not pushed. Next: 5G walkthrough and owner AWS steps, then 5I README.
**Merged:** 5B, 5C, 5D, 5F, 5E (PR #14). CI green on Linux (runs #46-#48); red-build proof on CI
(run #49, gate failed as designed).
**Branches:** `ws/s27-ligatures` (pushed; PR open or merged by owner), `ws/h4-reranker` (stacked on it,
committed, not pushed: reranker diagnosis, ADR 005, S30 header stripping with index rebuilt
2026-12-14, reranker head-to-head: MiniLM kept).
**Next (no more improvement loops; owner, 2026-12-14):** Ragas re-run on the final pipeline (G2,
estimate first), then 5G Docker and AWS checklist, then 5I README. Header stripping (S30) and a
stronger reranker (S31) were done and measured on 2026-12-14 (owner's call): headers fixed
(+3 served hits per set), larger rerankers worse and slower.

## Owner decisions taken 2026-12-08

G63 fix approved (G4). S20: measure both scorers, pick. 5F: Docling download, rebuild and rule
approved (G2, G3, G6). 5G: local Docker plus an AWS checklist. If late: drop gemma and prompt v2,
keep the README.

## 3-day plan

| Day | Work | State |
|---|---|---|
| 1 (8 Dec) | G63; S20; rest of 5D (load run, report, runbook, drill); 5F Docling | done: Docling default (table answers 15/29 -> 21/29, v1 page hit 48/60 unchanged, p = 0.109) |
| 2 (9 Dec) | S25 fix on `ws/5f-docling` (owner asked before opening the 5F PR); then 5E CI (lint, lock, synthetic fixture gate, red-build proof) | S25 done: 0 truncated chunks, index 3,031, table answers 21/29, v1 page hit 48/60. 5E next |
| 3 (10-11 Dec) | 5E CI (moved from day 2): ruff, synthetic-corpus retrieval gate, red-build proof; corpus v2 (4-5 page papers, answers spread over pages) after owner review | done, merged (PR #14); green on Linux; red build confirmed on CI (run #49); tolerance approved 2026-12-15 (kept as is, ADR 004) |
| 4 (12 Dec on) | S27 ligature fix (proposal, G3); 5G Docker and AWS checklist; 5I README | |

## Done today (evidence in `docs/CHANGES.md`)

- G63 reworded in v2; re-answered and re-judged: faithfulness 1.0 (was 0.0).
- S20: lexical support check in `/answer` (ADR 002); NLI measured and rejected. Out of sample
  on 24 table answers: 1 correct refusal (G109), 1 likely false refusal (G112).
- 5D: request log; `eval/request_report.py`; 1,000-request load run with a stubbed model
  (p50 1.17 s, p99 1.51 s locally, rerank 95%); real end to end p50 2.54 s, p95 3.27 s; estimated
  $0.52 per 1,000 requests at paid prices; outage drill and postmortem in `docs/RUNBOOK.md`.
- 5F: sidecar exporter, `_d` chunks behind `DOCLING_TABLES_DIR`, table answer metric;
  same-day PyMuPDF baseline 15/29 table answers; v1 ladder reproduces (48/60 page hit at rerank@6).

## Done 2026-12-09

- S25: Docling chunks fit the 510-token embedding limit (separator rows compacted, caption
  counted, MAE Table 1 flagged). Rebuilt; results unchanged (ADR 003 addendum). Long-context
  embedder considered and not pursued; reranker removal deferred (owner chose fix-only).

## Open decisions for the owner


## Not verified

- Results measured on an older index and not yet re-run on the 2026-12-14 index (3,001 chunks):
  load run and outage drill (2026-12-08). Ragas, refusals and table answers were re-run
  2026-12-15/16. Their chunk IDs refer to the index of
  their date (IDs are positional, gap M2). Retrieval ladders, the reranker diagnosis and the CI
  gate are current.

- Second-judge agreement on the Ragas scores (one judge, one run).
