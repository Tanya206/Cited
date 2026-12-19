# Retrieval comparison ladder, golden_v2 (2026-12-18)

n=90 answerable items; pool 20 per retriever; RRF k=60; commit 8396bfd; no LLM calls.

| Step | k | doc hit | page hit | doc MRR | page MRR |
|---|---|---|---|---|---|
| vector | 6 | 0.978 (88/90) | 0.722 (65/90) | 0.919 | 0.484 |
| vector | 20 | 1.000 (90/90) | 0.933 (84/90) | 0.922 | 0.504 |
| bm25 | 6 | 0.967 (87/90) | 0.733 (66/90) | 0.893 | 0.486 |
| bm25 | 20 | 0.989 (89/90) | 0.889 (80/90) | 0.894 | 0.503 |
| hybrid | 6 | 0.989 (89/90) | 0.844 (76/90) | 0.918 | 0.536 |
| hybrid | 20 | 1.000 (90/90) | 0.922 (83/90) | 0.920 | 0.542 |
| hybrid_expand | 6 | 0.989 (89/90) | 0.844 (76/90) | 0.915 | 0.545 |
| hybrid_expand | 20 | 1.000 (90/90) | 0.922 (83/90) | 0.917 | 0.552 |
| hybrid_expand_rerank | 6 | 0.989 (89/90) | 0.889 (80/90) | 0.897 | 0.592 |
| hybrid_expand_rerank | 20 | 1.000 (90/90) | 0.922 (83/90) | 0.888 | 0.595 |

## Paired comparisons (page level)

| Before -> after | k | page hits gained | lost | exact McNemar p | page MRR change [95% CI] |
|---|---|---|---|---|---|
| vector -> bm25 | 6 | 12 | 11 | 1.000 | +0.002 [-0.094, +0.097] |
| vector -> bm25 | 20 | 3 | 7 | 0.344 | -0.001 [-0.093, +0.089] |
| vector -> hybrid | 6 | 11 | 0 | 0.001 | +0.052 [-0.006, +0.110] |
| vector -> hybrid | 20 | 3 | 4 | 1.000 | +0.038 [-0.018, +0.094] |
| bm25 -> hybrid | 6 | 14 | 4 | 0.031 | +0.050 [-0.018, +0.118] |
| bm25 -> hybrid | 20 | 3 | 0 | 0.250 | +0.039 [-0.025, +0.104] |
| hybrid -> hybrid_expand | 6 | 0 | 0 | 1.000 | +0.009 [+0.000, +0.026] |
| hybrid -> hybrid_expand | 20 | 0 | 0 | 1.000 | +0.009 [+0.000, +0.026] |
| hybrid_expand -> hybrid_expand_rerank | 6 | 5 | 1 | 0.219 | +0.047 [-0.030, +0.125] |
| hybrid_expand -> hybrid_expand_rerank | 20 | 0 | 0 | 1.000 | +0.043 [-0.033, +0.121] |

Query expansion changed 5 of 90 questions (G07, G124, G125, G126, G127); the hybrid -> hybrid_expand row can only move on those questions.

Categories with n <= 3 are in the JSON but not quoted here.
