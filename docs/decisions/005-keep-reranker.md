# 005: Keep the cross-encoder reranker; document where it fails

Date: 2026-12-14. Status: accepted (owner, 2026-12-14). Gap H4.

## Context

The served pipeline reranks the fused top 20 with `cross-encoder/ms-marco-MiniLM-L-6-v2` and
keeps 6. In the 5D load run the reranker took about 1.1 s of the 1.17 s local request time. Earlier
measurement (2026-11-19, v1) showed no significant retrieval benefit, so H4 asked whether it
earns its cost. Re-measured on the index rebuilt for S27 (2026-12-13), with no LLM calls:
`python -m eval.rerank_diagnosis --dataset eval/golden_v2.json`
(`eval/results/rerank_diagnosis_golden_v2_2026-12-14.json`) and the ladders in
`eval/results/ladder_s27_2026-12-13/`.

## Evidence

| | fused top 6 | served top 6 (reranked) | MRR change, 95% CI |
|---|---|---|---|
| golden v1 (n=60) | 50 page hits | 48 (2 gained, 4 lost) | +0.047 [-0.055, +0.151] |
| golden v2 (n=90) | 76 page hits | 77 (3 gained, 2 lost) | +0.038 [-0.039, +0.117] |

- The right page is in the 20-chunk pool for 84 of 90 v2 items. Within the pool the cross-encoder
  moves it up 28 times, down 25 times, and leaves it 31 times.
- The raw cross-encoder and the served reranker (with the table bonus and table promotion) both
  reach 77/90: the table rules have no measured effect.
- Truncation is not a cause: 13 of 1,800 question-chunk pairs exceed the 512-token limit.

Where it wins: comparison questions, which need the question and passage read together. G42
(SimCLR vs BYOL on negative pairs) fused rank 12 -> 1; G45 19 -> 6; G18 8 -> 2.

Where it fails:

1. **Running page headers.** G14: every page of the Saha et al. paper starts with a header that
   repeats the paper title, and the question uses the title's words. Six wrong pages score 6.3-7.1
   against 5.1 for the right one. 15 of 44 papers have a repeated first line on 3 or more chunks
   (at least 194 chunks). This is an extraction defect (gap S30) that the reranker amplifies.
2. **Topical over authoritative.** G34 (objective of k-means): the original 1967 paper scores 2.5;
   modern papers that mention k-means score 4.1-5.8. Some of those may also state the objective,
   so the golden label is partly in question (not checked).
3. **Procedural and equation text ranked down.** G33, G126 rank 1 -> 6; G07 1 -> 4. Hypothesis, not
   proven: the model was trained on web search passages (MS MARCO), which look little like
   numbered algorithm steps.

## Decision

Keep the reranker. Reason: a consistent MRR gain of about 0.04-0.05 on both golden sets (not
statistically significant at this n), net page hits roughly unchanged, and clear wins on
comparison questions, at 1.1 s of CPU time per request, which is acceptable for a demo. The failure
modes above are recorded as known limitations (S30, S31). The table rules stay because they
are harmless and cheap, but they are not claimed as a benefit.

## Alternatives considered

- **Remove it.** Saves 1.1 s per request with no measured loss in hit count. Rejected because the
  ranking gain points the same way on two sets and the generator reads the top 6 in order.
- **Strip running headers in extraction, then re-measure.** Likely to help G14 and every retriever,
  but needs an index rebuild (G3) and re-runs of the ladders, the CI baseline and Ragas. Measured
  impact today: 1 lost question of 90. Deferred (S30).
- **A stronger reranker (`bge-reranker-base`).** Needs a model download (G2) and is slower on CPU.
  Deferred; it is the first thing to try if retrieval becomes the bottleneck.

## Consequences

- Claims about the reranker are limited to: "+0.04 MRR on v2 (CI includes 0), wins on comparison
  questions". No claim of improved hit rate. The running-header failure was fixed at chunk time
  on 2026-12-14 (addendum below); the numbers in the Evidence section above are from the
  index before that fix.
- Latency stays dominated by reranking (p50 1.17 s local, stubbed model).

## Addendum 2026-12-14: header stripping done, stronger rerankers measured (owner asked for both)

**Running headers stripped (S30).** Repeated lines at the top of pages 2+ are removed at chunk
time; footers are never touched (owner decision). Index rebuilt (3,001 chunks). Served top 6:
v1 48 -> 51/60, v2 77 -> 80/90, 3 gained (G11, G14, G57), 0 lost on each set (p = 0.25). Details:
`eval/results/ladder_s30_2026-12-14/COMPARISON.md`.

**Head-to-head on the new index**, same 20-candidate pool, `python -m eval.rerank_diagnosis --model ...`.
Latency is one rerank call of 20 real chunks on the owner's laptop CPU (3 timed calls after a warm-up).

| Reranker | Params | Download | v1 top 6 | v2 top 6 | v2 MRR@6 | Time per request |
|---|---|---|---|---|---|---|
| ms-marco-MiniLM-L-6-v2 (served) | 23M | cached | 51/60 | 80/90 | 0.592 | 1.3-1.5 s |
| BAAI/bge-reranker-base | 278M | 1,112 MB | 49/60 | 74/90 | 0.567 (raw) | 8.7-9.3 s (p50 9.4 s over v2) |
| mixedbread-ai/mxbai-rerank-base-v1 | 184M | 369 MB | not run | not run | - | 184 s |

- bge-reranker-base against MiniLM on v2: 2 gained (G34, G48), 8 lost, p = 0.109; MRR@6 -0.025
  [-0.104, +0.055]. On v1: 3 gained, 5 lost. It does fix G34 (the original k-means paper), the
  topical-versus-authoritative case, but loses more than it gains.
- mxbai-rerank-base-v1 was abandoned after a full run did not finish in 3 hours: one request takes
  184 s on this CPU (DeBERTa-v3; cause of the slowness not investigated). Unusable for serving
  whatever its accuracy.

**Decision unchanged: MiniLM stays.** It is the most accurate of the three on both golden sets
and 6.5x faster than the next. Larger was not better on this corpus; why bge-reranker-base
loses was not investigated (gap S31 remains a limitation).

## Addendum 2026-12-17: keep the reranker in the deployed demo (t3.small, 2 vCPUs)

Question asked before deploying: on a 2-vCPU, 2 GiB server, does the reranker still earn its cost,
or should the demo serve the fused top 6 without it?

Evidence:

- **Retrieval, current index** (`eval/results/rerank_diagnosis_golden_v{1,2}_s30_MiniLM_2026-12-14.json`,
  no LLM calls): served top 6 against fused top 6, v2 80/90 vs 76/90 (gained G11, G42, G56, G57,
  G115; lost G34), MRR@6 0.592 vs 0.544; v1 51/60 vs 50/60 (4 gained, 3 lost). Not significant at
  this n (v2: 5 against 1 discordant), but the same direction on both sets.
- **Latency on 2 CPUs** (`docker-compose.measure.yml`, `scripts/measure_deploy.py`, 5 real
  queries): rerank 1.6-2.0 s, answer 3.0-4.3 s end to end.
- **Memory:** the whole API, reranker included, peaked at 1,095 MiB. The cross-encoder is a 23M
  parameter model; removing it would not change which instance is needed.
- **CPU credits:** about 0.07 credits per answer; at the demo's 2 answers per minute at most
  about 8 per hour against 24 earned (AWS burstable table, read 2026-12-17). No throttling.
- **The reported numbers were measured with it.** The final Ragas, refusal and table results
  (`eval/results/FINAL_2026-12-16.md`) all use the reranker. A demo without it would serve a
  configuration that was never evaluated.

Decision: keep MiniLM in the demo. Rejected: removing it (saves about 1.8 s per answer, but loses
4 v2 hits net and serves an unevaluated system); a smaller candidate pool (also unevaluated). The
known cost stays: in 5 of the 7 generator refusals the reranker pushed found evidence below
rank 6 (gap S31).
