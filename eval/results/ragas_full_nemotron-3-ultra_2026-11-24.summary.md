# Ragas results (2026-11-19, 2026-11-24, 2026-12-07)

Source: `eval/results/ragas_full_nemotron-3-ultra_2026-11-24.jsonl`. Judge: nvidia/nemotron-3-ultra-550b-a55b. Generator: openai/gpt-oss-20b, prompt answer_v1. Answer-relevancy embeddings: BAAI/bge-small-en-v1.5.

| metric | n | mean | 95% CI (bootstrap) | median | min | share = 1.0 |
|---|---|---|---|---|---|---|
| faithfulness | 80 | 0.904 | 0.847 to 0.951 | 1.0 | 0.0 | 0.75 |
| llm_context_precision_without_reference | 80 | 0.699 | 0.631 to 0.764 | 0.808 | 0.0 | 0.25 |
| answer_relevancy | 80 | 0.897 | 0.867 to 0.923 | 0.948 | 0.477 | 0.1 |
| context_recall | 80 | 0.887 | 0.812 to 0.95 | 1.0 | 0.0 | 0.887 |

## by author (mean, n)

| group | faithfulness | llm_context_precision_without_reference | answer_relevancy | context_recall |
|---|---|---|---|---|
| added_not_reviewed | 0.892 (n=19) | 0.579 (n=19) | 0.839 (n=19) | 0.789 (n=19) |
| added_owner_reviewed | 0.833 (n=6) | 0.867 (n=6) | 0.883 (n=6) | 0.833 (n=6) |
| owner_written | 0.915 (n=55) | 0.722 (n=55) | 0.918 (n=55) | 0.927 (n=55) |

## by category (mean, n)

| group | faithfulness | llm_context_precision_without_reference | answer_relevancy | context_recall |
|---|---|---|---|---|
| application | 0.927 (n=8) | 0.707 (n=8) | 0.899 (n=8) | 1.0 (n=8) |
| comparison | 0.95 (n=4) | 0.261 (n=4) | 0.94 (n=4) | 1.0 (n=4) |
| definition | 0.938 (n=4) | 0.68 (n=4) | 0.998 (n=4) | 0.75 (n=4) |
| method | 0.941 (n=34) | 0.732 (n=34) | 0.912 (n=34) | 0.941 (n=34) |
| numeric_table | 0.765 (n=17) | 0.688 (n=17) | 0.839 (n=17) | 0.706 (n=17) |
| numeric_table_text | 1.0 (n=4) | 0.665 (n=4) | 0.995 (n=4) | 1.0 (n=4) |
| unnamed_target | 1.0 (n=6) | 0.862 (n=6) | 0.768 (n=6) | 1.0 (n=6) |

Not quoted (n <= 3): benchmark (n=1), numeric (n=2).

## Answer relevancy: numeric questions apart (gap S14)

- numeric: mean 0.877 (n=23)
- other: mean 0.905 (n=57)

## Lowest scores

- faithfulness: G63 0.0, G107 0.0, G108 0.0, G109 0.0, G46 0.333
- llm_context_precision_without_reference: G41 0.0, G45 0.0, G109 0.0, G46 0.167, G124 0.167
- answer_relevancy: G133 0.477, G106 0.493, G102 0.51, G107 0.557, G59 0.561
- context_recall: G34 0.0, G46 0.0, G52 0.0, G59 0.0, G102 0.0

Judge usage: 800 calls, 1122615 prompt + 521831 completion tokens over 320 records (records carried over from the pilot count their pilot calls).

Refused, not scored: G07, G24, G43, G48, G61, G104, G111, G118, G120, G126.

## Caveats

- Golden set written by the author and by Claude Code; scored by an LLM judge. Not an accuracy claim.
- Scores are conditional on the system answering: 10 refused answerable items have no score.
- One judge, one run; LLM judges vary between runs and models (second-judge agreement check pending).
- Context recall depends on golden reference quality (see eval/GOLDEN_REVIEW.md).
