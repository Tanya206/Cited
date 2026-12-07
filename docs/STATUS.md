# Status

Rewritten at the end of every session. Read this first, then the last entries of
`docs/CHANGES.md` and `docs/GAPS.md`.

**Last updated:** 2026-11-24
**Working branch:** `ws/5d-instrument` (committed, not pushed). Contains the 5D instrumentation,
latency results, refusal scorer and the full Ragas results.
**Estimated build completion:** Monday 2026-11-30 (the 2026-11-24 estimate slipped; reasons below)

## Next step

1. Owner: review and push `ws/5d-instrument` (it already contains the merged `ws/5b-pilot`
   history; no rebase needed).
2. Owner, G4: approve or reject the G63 wording fix in `eval/GOLDEN_REVIEW.md` (85.5 is mAP,
   not accuracy).
3. Owner, G6: decide the 5F decision rule. New evidence for it: `numeric_table` faithfulness
   0.765 (n=17) against 0.937 for `method` (n=32), and 5 of 9 false refusals are table questions.
4. Assistant, once Groq's rolling daily quota frees up: start the API on port 8765, check the
   health count is 2,771 chunks, `--resume` the collection (9 answers left), judge them, run
   `python -m eval.run_refusals` (26 cases), re-run `python -m eval.ragas_report`.
5. Assistant: second judge (gemma-4-31b, faithfulness, 30 fixed items) only after a one-request
   probe answers in under about 10 s (gap S19).

## Done

- Workstream 0, G1; 5A (PR #5); 5C (PR #6); 5B part 1 (PR #7); 5B part 2 (PR #8); pilot (PR #9).
- 5D part 1: per-stage latency and token usage in `/answer`; collector accounts waits apart.
- Collection: 81 of 90 v2 answers. Latency n=76 sequential: total p50 2,515 ms, p95 3,272 ms;
  rerank is the slowest stage (p50 1,369 ms).
- Full Ragas, n=72 answered items, nemotron judge: faithfulness 0.893, context precision
  0.697, answer relevancy 0.907, context recall 0.875 (95% CIs in the summary file).
- 15 refusal probes committed before any run; scorer written and tested.

## Why the estimate slipped

The 2026-11-24 completion assumed the whole collection and judging would fit in one day. Measured:
Groq's 200K tokens/day stopped the collection at 81 of 90 answers (2,577 tokens per request on
average), and judging hit two timeouts (gap S19). Neither is assistant time; both are provider
limits.

## Re-estimate of the remaining work

Assumes one owner review sitting per day, as before.

| Work | Assistant time (estimate) | What actually limits it |
|---|---|---|
| 5B finish: 9 answers, refusals, second judge | 0.5-1 h | Groq daily quota; NIM queue for gemma |
| 5D rest: 1,000-request no-LLM latency run, runbook, injected failure | 2-3 h | none (no LLM calls for the load run) |
| 5F Docling | 1-2 h | G6 decision rule; G2 model download; G3 rebuild (27 min on 2026-11-12) |
| 5E CI gate, lint, red-build proof | 1-2 h | owner push to show the red build |
| 5G Docker and AWS | 3-4 h | AWS steps need the owner (G5) |
| 5I README and docs | 1-2 h | final numbers |

Calendar: 5B finish and 5D on 25 Nov, 5F on 26 Nov, 5E on 27 Nov, 5G on 28-29 Nov, 5I on
30 Nov. Slips day for day if an owner sitting is skipped or a gate waits.

## Not verified

- CI for `ws/5d-instrument` (runs after the push).
- NIM credit balance (gap S16); whether the gemma queue clears.
- Answers and scores for the 9 uncollected items.

## Session end checklist

- `git status` clean on the session branch; scratch files outside the repo.
- `python -m pytest -q` passes (87 on 2026-11-24).
- One commit per change; `docs/CHANGES.md`, `docs/GAPS.md` and this file updated.
- Owner reviews the diff and pushes (CLAUDE.md rule 3).
