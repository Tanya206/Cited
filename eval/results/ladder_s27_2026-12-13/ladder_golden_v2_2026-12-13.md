# Retrieval comparison ladder, golden_v2 (2026-12-13)

n=90 answerable items; pool 20 per retriever; RRF k=10; commit 61b467a; no LLM calls.

| Step | k | doc hit | page hit | doc MRR | page MRR |
|---|---|---|---|---|---|
| vector | 6 | 1.000 (90/90) | 0.722 (65/90) | 0.920 | 0.470 |
| vector | 20 | 1.000 (90/90) | 0.944 (85/90) | 0.920 | 0.491 |
| bm25 | 6 | 0.956 (86/90) | 0.733 (66/90) | 0.890 | 0.476 |
| bm25 | 20 | 0.989 (89/90) | 0.889 (80/90) | 0.893 | 0.493 |
| hybrid | 6 | 1.000 (90/90) | 0.844 (76/90) | 0.928 | 0.534 |
| hybrid | 20 | 1.000 (90/90) | 0.933 (84/90) | 0.928 | 0.541 |
| hybrid_expand | 6 | 1.000 (90/90) | 0.844 (76/90) | 0.925 | 0.543 |
| hybrid_expand | 20 | 1.000 (90/90) | 0.933 (84/90) | 0.925 | 0.550 |
| hybrid_expand_rerank | 6 | 0.989 (89/90) | 0.856 (77/90) | 0.898 | 0.580 |
| hybrid_expand_rerank | 20 | 1.000 (90/90) | 0.933 (84/90) | 0.890 | 0.588 |

## Paired comparisons (page level)

| Before -> after | k | page hits gained | lost | exact McNemar p | page MRR change [95% CI] |
|---|---|---|---|---|---|
| vector -> bm25 | 6 | 11 | 10 | 1.000 | +0.005 [-0.093, +0.101] |
| vector -> bm25 | 20 | 2 | 7 | 0.180 | +0.003 [-0.090, +0.092] |
| vector -> hybrid | 6 | 11 | 0 | 0.001 | +0.064 [+0.005, +0.122] |
| vector -> hybrid | 20 | 2 | 3 | 1.000 | +0.050 [-0.008, +0.106] |
| bm25 -> hybrid | 6 | 11 | 1 | 0.006 | +0.058 [-0.006, +0.124] |
| bm25 -> hybrid | 20 | 4 | 0 | 0.125 | +0.047 [-0.015, +0.111] |
| hybrid -> hybrid_expand | 6 | 0 | 0 | 1.000 | +0.009 [+0.000, +0.025] |
| hybrid -> hybrid_expand | 20 | 0 | 0 | 1.000 | +0.009 [+0.000, +0.025] |
| hybrid_expand -> hybrid_expand_rerank | 6 | 3 | 2 | 1.000 | +0.038 [-0.039, +0.117] |
| hybrid_expand -> hybrid_expand_rerank | 20 | 0 | 0 | 1.000 | +0.038 [-0.038, +0.116] |

Query expansion changed 5 of 90 questions (G07, G124, G125, G126, G127); the hybrid -> hybrid_expand row can only move on those questions.

Categories with n <= 3 are in the JSON but not quoted here.
