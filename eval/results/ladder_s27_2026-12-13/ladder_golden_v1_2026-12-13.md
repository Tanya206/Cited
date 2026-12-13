# Retrieval comparison ladder, golden_v1 (2026-12-13)

n=60 answerable items; pool 20 per retriever; RRF k=10; commit 61b467a; no LLM calls.

| Step | k | doc hit | page hit | doc MRR | page MRR |
|---|---|---|---|---|---|
| vector | 6 | 0.983 (59/60) | 0.683 (41/60) | 0.905 | 0.429 |
| vector | 20 | 0.983 (59/60) | 0.900 (54/60) | 0.905 | 0.450 |
| bm25 | 6 | 0.950 (57/60) | 0.700 (42/60) | 0.859 | 0.402 |
| bm25 | 20 | 0.983 (59/60) | 0.900 (54/60) | 0.863 | 0.424 |
| hybrid | 6 | 1.000 (60/60) | 0.833 (50/60) | 0.912 | 0.489 |
| hybrid | 20 | 1.000 (60/60) | 0.950 (57/60) | 0.912 | 0.499 |
| hybrid_expand | 6 | 1.000 (60/60) | 0.833 (50/60) | 0.912 | 0.489 |
| hybrid_expand | 20 | 1.000 (60/60) | 0.950 (57/60) | 0.912 | 0.499 |
| hybrid_expand_rerank | 6 | 0.967 (58/60) | 0.800 (48/60) | 0.863 | 0.536 |
| hybrid_expand_rerank | 20 | 1.000 (60/60) | 0.950 (57/60) | 0.852 | 0.550 |

## Paired comparisons (page level)

| Before -> after | k | page hits gained | lost | exact McNemar p | page MRR change [95% CI] |
|---|---|---|---|---|---|
| vector -> bm25 | 6 | 9 | 8 | 1.000 | -0.028 [-0.155, +0.100] |
| vector -> bm25 | 20 | 4 | 4 | 1.000 | -0.026 [-0.146, +0.095] |
| vector -> hybrid | 6 | 9 | 0 | 0.004 | +0.060 [-0.017, +0.138] |
| vector -> hybrid | 20 | 4 | 1 | 0.375 | +0.049 [-0.026, +0.125] |
| bm25 -> hybrid | 6 | 9 | 1 | 0.021 | +0.088 [-0.000, +0.172] |
| bm25 -> hybrid | 20 | 3 | 0 | 0.250 | +0.074 [-0.010, +0.157] |
| hybrid -> hybrid_expand | 6 | 0 | 0 | 1.000 | +0.000 [+0.000, +0.000] |
| hybrid -> hybrid_expand | 20 | 0 | 0 | 1.000 | +0.000 [+0.000, +0.000] |
| hybrid_expand -> hybrid_expand_rerank | 6 | 2 | 4 | 0.688 | +0.047 [-0.055, +0.151] |
| hybrid_expand -> hybrid_expand_rerank | 20 | 0 | 0 | 1.000 | +0.052 [-0.048, +0.153] |

Query expansion changed 1 of 60 questions (G07); the hybrid -> hybrid_expand row can only move on those questions.

Categories with n <= 3 are in the JSON but not quoted here.
