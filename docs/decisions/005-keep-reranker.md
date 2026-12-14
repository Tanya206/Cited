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
  questions, fails on repeated running headers". No claim of improved hit rate.
- Latency stays dominated by reranking (p50 1.17 s local, stubbed model).
