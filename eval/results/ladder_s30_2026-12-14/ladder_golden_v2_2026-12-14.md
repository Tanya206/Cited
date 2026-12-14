# Retrieval comparison ladder, golden_v2 (2026-12-14)

n=90 answerable items; pool 20 per retriever; RRF k=10; commit a1cb038; no LLM calls.

| Step | k | doc hit | page hit | doc MRR | page MRR |
|---|---|---|---|---|---|
| vector | 6 | 0.978 (88/90) | 0.722 (65/90) | 0.919 | 0.484 |
| vector | 20 | 1.000 (90/90) | 0.933 (84/90) | 0.922 | 0.505 |
| bm25 | 6 | 0.967 (87/90) | 0.733 (66/90) | 0.893 | 0.486 |
| bm25 | 20 | 0.989 (89/90) | 0.889 (80/90) | 0.894 | 0.503 |
| hybrid | 6 | 0.989 (89/90) | 0.844 (76/90) | 0.917 | 0.534 |
| hybrid | 20 | 1.000 (90/90) | 0.922 (83/90) | 0.918 | 0.540 |
| hybrid_expand | 6 | 0.989 (89/90) | 0.844 (76/90) | 0.913 | 0.544 |
| hybrid_expand | 20 | 1.000 (90/90) | 0.922 (83/90) | 0.915 | 0.550 |
| hybrid_expand_rerank | 6 | 0.989 (89/90) | 0.889 (80/90) | 0.897 | 0.592 |
| hybrid_expand_rerank | 20 | 1.000 (90/90) | 0.922 (83/90) | 0.888 | 0.595 |

## Paired comparisons (page level)

| Before -> after | k | page hits gained | lost | exact McNemar p | page MRR change [95% CI] |
|---|---|---|---|---|---|
| vector -> bm25 | 6 | 12 | 11 | 1.000 | +0.002 [-0.094, +0.097] |
| vector -> bm25 | 20 | 3 | 7 | 0.344 | -0.002 [-0.093, +0.089] |
| vector -> hybrid | 6 | 11 | 0 | 0.001 | +0.050 [-0.006, +0.105] |
| vector -> hybrid | 20 | 3 | 4 | 1.000 | +0.036 [-0.018, +0.088] |
| bm25 -> hybrid | 6 | 14 | 4 | 0.031 | +0.048 [-0.021, +0.117] |
| bm25 -> hybrid | 20 | 3 | 0 | 0.250 | +0.037 [-0.029, +0.103] |
| hybrid -> hybrid_expand | 6 | 0 | 0 | 1.000 | +0.010 [+0.000, +0.028] |
| hybrid -> hybrid_expand | 20 | 0 | 0 | 1.000 | +0.010 [+0.000, +0.028] |
| hybrid_expand -> hybrid_expand_rerank | 6 | 5 | 1 | 0.219 | +0.048 [-0.030, +0.127] |
| hybrid_expand -> hybrid_expand_rerank | 20 | 0 | 0 | 1.000 | +0.045 [-0.032, +0.122] |

Query expansion changed 5 of 90 questions (G07, G124, G125, G126, G127); the hybrid -> hybrid_expand row can only move on those questions.

Categories with n <= 3 are in the JSON but not quoted here.
