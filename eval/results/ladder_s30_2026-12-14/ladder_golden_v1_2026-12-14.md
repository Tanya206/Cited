# Retrieval comparison ladder, golden_v1 (2026-12-14)

n=60 answerable items; pool 20 per retriever; RRF k=10; commit a1cb038; no LLM calls.

| Step | k | doc hit | page hit | doc MRR | page MRR |
|---|---|---|---|---|---|
| vector | 6 | 0.950 (57/60) | 0.683 (41/60) | 0.893 | 0.435 |
| vector | 20 | 0.983 (59/60) | 0.883 (53/60) | 0.897 | 0.454 |
| bm25 | 6 | 0.967 (58/60) | 0.733 (44/60) | 0.864 | 0.429 |
| bm25 | 20 | 0.983 (59/60) | 0.900 (54/60) | 0.865 | 0.448 |
| hybrid | 6 | 0.983 (59/60) | 0.833 (50/60) | 0.894 | 0.506 |
| hybrid | 20 | 1.000 (60/60) | 0.933 (56/60) | 0.897 | 0.514 |
| hybrid_expand | 6 | 0.983 (59/60) | 0.833 (50/60) | 0.894 | 0.506 |
| hybrid_expand | 20 | 1.000 (60/60) | 0.933 (56/60) | 0.897 | 0.514 |
| hybrid_expand_rerank | 6 | 0.967 (58/60) | 0.850 (51/60) | 0.860 | 0.554 |
| hybrid_expand_rerank | 20 | 1.000 (60/60) | 0.933 (56/60) | 0.849 | 0.562 |

## Paired comparisons (page level)

| Before -> after | k | page hits gained | lost | exact McNemar p | page MRR change [95% CI] |
|---|---|---|---|---|---|
| vector -> bm25 | 6 | 11 | 8 | 0.648 | -0.006 [-0.138, +0.125] |
| vector -> bm25 | 20 | 5 | 4 | 1.000 | -0.007 [-0.131, +0.118] |
| vector -> hybrid | 6 | 9 | 0 | 0.004 | +0.071 [-0.013, +0.156] |
| vector -> hybrid | 20 | 5 | 2 | 0.453 | +0.060 [-0.022, +0.143] |
| bm25 -> hybrid | 6 | 10 | 4 | 0.180 | +0.077 [-0.018, +0.171] |
| bm25 -> hybrid | 20 | 2 | 0 | 0.500 | +0.067 [-0.024, +0.155] |
| hybrid -> hybrid_expand | 6 | 0 | 0 | 1.000 | +0.000 [+0.000, +0.000] |
| hybrid -> hybrid_expand | 20 | 0 | 0 | 1.000 | +0.000 [+0.000, +0.000] |
| hybrid_expand -> hybrid_expand_rerank | 6 | 4 | 3 | 1.000 | +0.048 [-0.054, +0.151] |
| hybrid_expand -> hybrid_expand_rerank | 20 | 0 | 0 | 1.000 | +0.047 [-0.052, +0.149] |

Query expansion changed 1 of 60 questions (G07); the hybrid -> hybrid_expand row can only move on those questions.

Categories with n <= 3 are in the JSON but not quoted here.
