# 007: Reciprocal Rank Fusion constant k=10, kept after measuring k=60

Date: 2026-12-18. Status: accepted.

## Context

Hybrid retrieval fuses the vector top 20 and the BM25 top 20 with Reciprocal Rank Fusion
(`reciprocal_rank_fusion` in `app/core/retrieval.py`). Each chunk scores the sum over both lists
of `1 / (k + rank)`.

- The constant k decides how fast credit falls with rank. A small k rewards a chunk that one
  retriever ranks very high. A large k flattens the curve and rewards agreement between the two
  lists.
- The original RRF paper uses k=60, and it is the common default.
- The served value, k=10, had "no recorded reason" since the 2026-11-18 audit
  (`docs/CHANGES.md`).

Why rank fusion at all: BM25 scores are unbounded and cosine similarities lie in [-1, 1].
Adding them would need a weight tuned per corpus. RRF uses only ranks, so it needs no
calibration and has a single constant.

## Evidence

`python -m eval.rrf_k_compare --dataset eval/golden_v1.json` and `--dataset eval/golden_v2.json`
(results in `eval/results/rrf_k_compare_2026-12-18/`; index of 2026-12-14, 3,001 chunks; no LLM
calls).

The vector and BM25 lists are fetched **once** per question, and the same pair is fused with
each k, so the comparison is paired on identical inputs. Separate runs are not comparable item
by item: across two ladder runs on the same index, Chroma's approximate (HNSW) vector search
returned different results for 2 of 60 v1 items (G24, G10).

| | k | fused page hits @6 | fused page MRR @6 | served (reranked) page hits @6 | served page MRR @6 |
|---|---|---|---|---|---|
| golden v1 (n=60) | 10 | 50 | 0.506 | 51 | 0.554 |
| golden v1 (n=60) | 60 | 50 | 0.503 | 51 | 0.554 |
| golden v2 (n=90) | 10 | 76 | 0.544 | 80 | 0.592 |
| golden v2 (n=90) | 60 | 76 | 0.546 | 80 | 0.592 |

- **Fused list:** 0 page hits gained or lost at k=6 or k=20 on either set.
- **Fused page MRR:** changes of -0.003 (v1) and +0.002 (v2). Both 95% confidence intervals
  include 0.
- **Served pipeline:** identical on both sets. At k=20 the page hits are 56/60 and 83/90 for
  both constants.

## Why the constant barely matters here

The reranker reorders the fused candidates, so k can only matter by changing **which** 20
chunks enter the pool, not their order. With two lists of 20, a chunk near the cut-off is
judged on the same two ranks under either k. For these questions, the two constants never
admitted a different chunk that held the answer page.

## Decision

Keep k=10.

- The two constants are measured equal on both golden sets.
- Changing the value would invalidate the saved ladders and the CI baseline (ADR 004) for no
  measured gain.

The honest statement is: "the constant does not matter for this pipeline at this pool size; I
checked."

## Consequences

- The RRF constant is not a tuning lever here. Pool size and the reranker are the levers. Five
  of 7 generator refusals were evidence the reranker dropped from the pool
  (`eval/results/FINAL_2026-12-16.md`).
- **New gap S40 (low):** vector search is not perfectly repeatable across process runs. Paired
  comparisons must fetch the lists once (as this script does). Single-run ladder numbers can
  move by about one item.

## Alternatives considered

- **k=60, the literature default.** Measured equal. Adopting it would only churn baselines.
- **Weighted score fusion** (alpha * cosine + (1 - alpha) * normalised BM25). Needs score
  normalisation and a tuned weight. Not tried: RRF already beats either retriever alone (on v1
  at k=6, 9 page hits gained and 0 lost against vector only, McNemar p = 0.004), and the
  constant is not the bottleneck.
- **Sweeping k (for example 1-100).** With 0 discordant items at both 10 and 60, a sweep on 90
  questions would mostly fit noise. Not done.
