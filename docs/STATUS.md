# Status

Rewritten at the end of every session. Read this first, then the last entries of
`docs/CHANGES.md` and `docs/GAPS.md`.

**Last updated:** 2026-12-07
**Working branch:** `ws/5b-finish` (committed, not pushed). PR #10 (`ws/5d-instrument`) is merged.
**Estimated build completion:** the 2026-11-30 date passed with no work between 24 Nov and 7 Dec.
Remaining assistant time is in the table below; the calendar depends on owner sittings.

## Next step

1. Owner: review and push `ws/5b-finish`.
2. Owner, G4: approve or reject the G63 wording fix in `eval/GOLDEN_REVIEW.md` (85.5 is mAP,
   not accuracy).
3. Owner: decide how to handle gap S20 (cited chunks are not checked for support). It is the
   main credibility gap found so far.
4. Owner, G6: the 5F decision rule. Evidence: table faithfulness 0.765 (n=17), table misreads in
   G108, G109 and G121, and 5 of 10 false refusals are table questions.
5. Assistant: rest of 5D (1,000-request no-LLM latency run, runbook, injected failure).
6. Optional: second judge (gemma, 30 fixed items) only after a probe answers in under about 10 s.

## Done

- Workstream 0, G1; 5A (PR #5); 5C (PR #6); 5B part 1 (PR #7); 5B part 2 (PR #8); pilot (PR #9).
- 5D part 1: per-stage latency and token usage in `/answer`; collector accounts waits apart.
- Collection: 81 of 90 v2 answers. Latency n=76 sequential: total p50 2,515 ms, p95 3,272 ms;
  rerank is the slowest stage (p50 1,369 ms).
- Full Ragas, n=72 answered items, nemotron judge: faithfulness 0.893, context precision
  0.697, answer relevancy 0.907, context recall 0.875 (95% CIs in the summary file).
- 15 refusal probes committed before any run; scorer written and tested.
- 2026-12-07: all 90 answers collected (10 refused). Ragas n=80: faithfulness 0.904, context
  precision 0.699, answer relevancy 0.897, context recall 0.887. Refusal run: 22/25 refused.

## Why the estimate slipped

The 2026-11-24 completion assumed the whole collection and judging would fit in one day. Measured:
Groq's 200K tokens/day stopped the collection at 81 of 90 answers (2,577 tokens per request on
average), and judging hit two timeouts (gap S19). Neither is assistant time; both are provider
limits.

## Re-estimate of the remaining work

Assumes one owner review sitting per day, as before.

| Work | Assistant time (estimate) | What actually limits it |
|---|---|---|
| S20 citation support check (design, measure, implement) | 1-2 h | owner decision on approach |
| 5D rest: 1,000-request no-LLM latency run, runbook, injected failure | 2-3 h | none (no LLM calls for the load run) |
| 5F Docling | 1-2 h | G6 decision rule; G2 model download; G3 rebuild (27 min on 2026-11-12) |
| 5E CI gate, lint, red-build proof | 1-2 h | owner push to show the red build |
| 5G Docker and AWS | 3-4 h | AWS steps need the owner (G5) |
| 5I README and docs | 1-2 h | final numbers |

Calendar, assuming one owner sitting per working day from 8 Dec: 5D rest and S20 on 8-9 Dec,
5F on 10 Dec, 5E on 11 Dec, 5G on 12-13 Dec, 5I on 14 Dec. Slips day for day if a sitting is
skipped or a gate waits.

## Not verified

- CI for `ws/5b-finish` (runs after the push).
- NIM credit balance (gap S16); whether the gemma queue clears.
- Second-judge agreement (not run).

## Session end checklist

- `git status` clean on the session branch; scratch files outside the repo.
- `python -m pytest -q` passes (87 on 2026-11-24).
- One commit per change; `docs/CHANGES.md`, `docs/GAPS.md` and this file updated.
- Owner reviews the diff and pushes (CLAUDE.md rule 3).
