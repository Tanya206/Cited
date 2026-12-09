# Retrieval comparison ladder, golden_v1 (2026-12-09)

n=60 answerable items; pool 20 per retriever; RRF k=10; commit 39f8f70; no LLM calls.

| Step | k | doc hit | page hit | doc MRR | page MRR |
|---|---|---|---|---|---|
| vector | 6 | 0.983 (59/60) | 0.683 (41/60) | 0.910 | 0.462 |
| vector | 20 | 0.983 (59/60) | 0.883 (53/60) | 0.910 | 0.480 |
| bm25 | 6 | 0.967 (58/60) | 0.700 (42/60) | 0.851 | 0.410 |
| bm25 | 20 | 0.983 (59/60) | 0.900 (54/60) | 0.852 | 0.433 |
| hybrid | 6 | 0.983 (59/60) | 0.817 (49/60) | 0.903 | 0.513 |
| hybrid | 20 | 1.000 (60/60) | 0.933 (56/60) | 0.905 | 0.524 |
| hybrid_expand | 6 | 0.983 (59/60) | 0.817 (49/60) | 0.903 | 0.513 |
| hybrid_expand | 20 | 1.000 (60/60) | 0.933 (56/60) | 0.905 | 0.524 |
| hybrid_expand_rerank | 6 | 0.950 (57/60) | 0.800 (48/60) | 0.851 | 0.537 |
| hybrid_expand_rerank | 20 | 1.000 (60/60) | 0.933 (56/60) | 0.841 | 0.550 |

## Paired comparisons (page level)

| Before -> after | k | page hits gained | lost | exact McNemar p | page MRR change [95% CI] |
|---|---|---|---|---|---|
| vector -> bm25 | 6 | 10 | 9 | 1.000 | -0.052 [-0.185, +0.084] |
| vector -> bm25 | 20 | 5 | 4 | 1.000 | -0.047 [-0.174, +0.080] |
| vector -> hybrid | 6 | 10 | 2 | 0.039 | +0.051 [-0.041, +0.143] |
| vector -> hybrid | 20 | 5 | 2 | 0.453 | +0.044 [-0.044, +0.133] |
| bm25 -> hybrid | 6 | 8 | 1 | 0.039 | +0.103 [+0.011, +0.193] |
| bm25 -> hybrid | 20 | 2 | 0 | 0.500 | +0.091 [+0.002, +0.178] |
| hybrid -> hybrid_expand | 6 | 0 | 0 | 1.000 | +0.000 [+0.000, +0.000] |
| hybrid -> hybrid_expand | 20 | 0 | 0 | 1.000 | +0.000 [+0.000, +0.000] |
| hybrid_expand -> hybrid_expand_rerank | 6 | 2 | 3 | 1.000 | +0.024 [-0.081, +0.128] |
| hybrid_expand -> hybrid_expand_rerank | 20 | 0 | 0 | 1.000 | +0.025 [-0.078, +0.127] |

Query expansion changed 1 of 60 questions (G07); the hybrid -> hybrid_expand row can only move on those questions.

Categories with n <= 3 are in the JSON but not quoted here.
