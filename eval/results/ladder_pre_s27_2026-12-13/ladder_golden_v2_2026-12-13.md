# Retrieval comparison ladder, golden_v2 (2026-12-13)

n=90 answerable items; pool 20 per retriever; RRF k=10; commit 3a5cc81; no LLM calls.

| Step | k | doc hit | page hit | doc MRR | page MRR |
|---|---|---|---|---|---|
| vector | 6 | 0.989 (89/90) | 0.689 (62/90) | 0.918 | 0.468 |
| vector | 20 | 1.000 (90/90) | 0.911 (82/90) | 0.920 | 0.488 |
| bm25 | 6 | 0.967 (87/90) | 0.733 (66/90) | 0.884 | 0.482 |
| bm25 | 20 | 0.989 (89/90) | 0.889 (80/90) | 0.885 | 0.500 |
| hybrid | 6 | 0.989 (89/90) | 0.811 (73/90) | 0.922 | 0.529 |
| hybrid | 20 | 1.000 (90/90) | 0.922 (83/90) | 0.924 | 0.540 |
| hybrid_expand | 6 | 0.989 (89/90) | 0.811 (73/90) | 0.918 | 0.538 |
| hybrid_expand | 20 | 1.000 (90/90) | 0.922 (83/90) | 0.920 | 0.549 |
| hybrid_expand_rerank | 6 | 0.978 (88/90) | 0.833 (75/90) | 0.890 | 0.574 |
| hybrid_expand_rerank | 20 | 1.000 (90/90) | 0.922 (83/90) | 0.883 | 0.583 |

## Paired comparisons (page level)

| Before -> after | k | page hits gained | lost | exact McNemar p | page MRR change [95% CI] |
|---|---|---|---|---|---|
| vector -> bm25 | 6 | 14 | 10 | 0.541 | +0.014 [-0.086, +0.113] |
| vector -> bm25 | 20 | 4 | 6 | 0.754 | +0.012 [-0.083, +0.106] |
| vector -> hybrid | 6 | 13 | 2 | 0.007 | +0.061 [-0.002, +0.125] |
| vector -> hybrid | 20 | 4 | 3 | 1.000 | +0.052 [-0.009, +0.113] |
| bm25 -> hybrid | 6 | 9 | 2 | 0.065 | +0.047 [-0.023, +0.118] |
| bm25 -> hybrid | 20 | 3 | 0 | 0.250 | +0.040 [-0.028, +0.107] |
| hybrid -> hybrid_expand | 6 | 0 | 0 | 1.000 | +0.009 [+0.000, +0.026] |
| hybrid -> hybrid_expand | 20 | 0 | 0 | 1.000 | +0.009 [+0.000, +0.026] |
| hybrid_expand -> hybrid_expand_rerank | 6 | 5 | 3 | 0.727 | +0.036 [-0.043, +0.118] |
| hybrid_expand -> hybrid_expand_rerank | 20 | 0 | 0 | 1.000 | +0.034 [-0.043, +0.115] |

Query expansion changed 5 of 90 questions (G07, G124, G125, G126, G127); the hybrid -> hybrid_expand row can only move on those questions.

Categories with n <= 3 are in the JSON but not quoted here.
