# Retrieval comparison ladder, golden_v1 (2026-12-08)

n=60 answerable items; pool 20 per retriever; RRF k=10; commit f5f033f; no LLM calls.

| Step | k | doc hit | page hit | doc MRR | page MRR |
|---|---|---|---|---|---|
| vector | 6 | 0.983 (59/60) | 0.683 (41/60) | 0.910 | 0.462 |
| vector | 20 | 0.983 (59/60) | 0.900 (54/60) | 0.910 | 0.481 |
| bm25 | 6 | 0.967 (58/60) | 0.733 (44/60) | 0.851 | 0.434 |
| bm25 | 20 | 0.983 (59/60) | 0.900 (54/60) | 0.852 | 0.453 |
| hybrid | 6 | 0.983 (59/60) | 0.817 (49/60) | 0.903 | 0.505 |
| hybrid | 20 | 1.000 (60/60) | 0.933 (56/60) | 0.905 | 0.517 |
| hybrid_expand | 6 | 0.983 (59/60) | 0.817 (49/60) | 0.903 | 0.505 |
| hybrid_expand | 20 | 1.000 (60/60) | 0.933 (56/60) | 0.905 | 0.517 |
| hybrid_expand_rerank | 6 | 0.933 (56/60) | 0.800 (48/60) | 0.826 | 0.536 |
| hybrid_expand_rerank | 20 | 1.000 (60/60) | 0.933 (56/60) | 0.833 | 0.548 |

## Paired comparisons (page level)

| Before -> after | k | page hits gained | lost | exact McNemar p | page MRR change [95% CI] |
|---|---|---|---|---|---|
| vector -> bm25 | 6 | 11 | 8 | 0.648 | -0.028 [-0.164, +0.112] |
| vector -> bm25 | 20 | 4 | 4 | 1.000 | -0.028 [-0.158, +0.103] |
| vector -> hybrid | 6 | 10 | 2 | 0.039 | +0.043 [-0.044, +0.131] |
| vector -> hybrid | 20 | 4 | 2 | 0.688 | +0.036 [-0.050, +0.119] |
| bm25 -> hybrid | 6 | 7 | 2 | 0.180 | +0.071 [-0.023, +0.161] |
| bm25 -> hybrid | 20 | 2 | 0 | 0.500 | +0.064 [-0.027, +0.152] |
| hybrid -> hybrid_expand | 6 | 0 | 0 | 1.000 | +0.000 [+0.000, +0.000] |
| hybrid -> hybrid_expand | 20 | 0 | 0 | 1.000 | +0.000 [+0.000, +0.000] |
| hybrid_expand -> hybrid_expand_rerank | 6 | 2 | 3 | 1.000 | +0.031 [-0.076, +0.134] |
| hybrid_expand -> hybrid_expand_rerank | 20 | 0 | 0 | 1.000 | +0.032 [-0.073, +0.134] |

Query expansion changed 1 of 60 questions (G07); the hybrid -> hybrid_expand row can only move on those questions.

Categories with n <= 3 are in the JSON but not quoted here.
