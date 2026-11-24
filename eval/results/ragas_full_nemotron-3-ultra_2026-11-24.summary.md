# Ragas results (2026-11-19, 2026-11-24)

Source: `eval/results/ragas_full_nemotron-3-ultra_2026-11-24.jsonl`. Judge: nvidia/nemotron-3-ultra-550b-a55b. Generator: openai/gpt-oss-20b, prompt answer_v1. Answer-relevancy embeddings: BAAI/bge-small-en-v1.5.

| metric | n | mean | 95% CI (bootstrap) | median | min | share = 1.0 |
|---|---|---|---|---|---|---|
| faithfulness | 72 | 0.893 | 0.832 to 0.945 | 1.0 | 0.0 | 0.722 |
| llm_context_precision_without_reference | 72 | 0.697 | 0.626 to 0.765 | 0.808 | 0.0 | 0.25 |
| answer_relevancy | 72 | 0.907 | 0.878 to 0.933 | 0.95 | 0.493 | 0.111 |
| context_recall | 72 | 0.875 | 0.792 to 0.944 | 1.0 | 0.0 | 0.875 |

## by author (mean, n)

| group | faithfulness | llm_context_precision_without_reference | answer_relevancy | context_recall |
|---|---|---|---|---|
| added_not_reviewed | 0.829 (n=12) | 0.52 (n=12) | 0.853 (n=12) | 0.667 (n=12) |
| added_owner_reviewed | 0.8 (n=5) | 0.84 (n=5) | 0.907 (n=5) | 0.8 (n=5) |
| owner_written | 0.915 (n=55) | 0.722 (n=55) | 0.918 (n=55) | 0.927 (n=55) |

## by category (mean, n)

| group | faithfulness | llm_context_precision_without_reference | answer_relevancy | context_recall |
|---|---|---|---|---|
| application | 0.927 (n=8) | 0.707 (n=8) | 0.899 (n=8) | 1.0 (n=8) |
| comparison | 0.95 (n=4) | 0.261 (n=4) | 0.94 (n=4) | 1.0 (n=4) |
| definition | 0.938 (n=4) | 0.68 (n=4) | 0.998 (n=4) | 0.75 (n=4) |
| method | 0.937 (n=32) | 0.759 (n=32) | 0.912 (n=32) | 0.938 (n=32) |
| numeric_table | 0.765 (n=17) | 0.688 (n=17) | 0.839 (n=17) | 0.706 (n=17) |
| numeric_table_text | 1.0 (n=4) | 0.665 (n=4) | 0.995 (n=4) | 1.0 (n=4) |

Not quoted (n <= 3): benchmark (n=1), numeric (n=2).

## Answer relevancy: numeric questions apart (gap S14)

- numeric: mean 0.877 (n=23)
- other: mean 0.92 (n=49)

## Lowest scores

- faithfulness: G63 0.0, G107 0.0, G108 0.0, G109 0.0, G46 0.333
- llm_context_precision_without_reference: G41 0.0, G45 0.0, G109 0.0, G46 0.167, G124 0.167
- answer_relevancy: G106 0.493, G102 0.51, G107 0.557, G59 0.561, G27 0.719
- context_recall: G34 0.0, G46 0.0, G52 0.0, G59 0.0, G102 0.0

Judge usage: 720 calls, 1011246 prompt + 478655 completion tokens over 288 records (records carried over from the pilot count their pilot calls).

Refused, not scored: G07, G24, G43, G48, G61, G104, G111, G118, G120.

## Caveats

- Golden set written by the author and by Claude Code; scored by an LLM judge. Not an accuracy claim.
- Scores are conditional on the system answering: 9 refused answerable items have no score.
- One judge, one run; LLM judges vary between runs and models (second-judge agreement check pending).
- Context recall depends on golden reference quality (see eval/GOLDEN_REVIEW.md).
