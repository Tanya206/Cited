# Ragas results (2026-12-15, 2026-12-16)

Source: `eval/results/ragas_final_2026-12-15.jsonl`. Judge: nvidia/nemotron-3-ultra-550b-a55b. Generator: openai/gpt-oss-20b, prompt answer_v1. Answer-relevancy embeddings: BAAI/bge-small-en-v1.5.

| metric | n | mean | 95% CI (bootstrap) | median | min | share = 1.0 |
|---|---|---|---|---|---|---|
| faithfulness | 73 | 0.917 | 0.859 to 0.964 | 1.0 | 0.0 | 0.822 |
| llm_context_precision_without_reference | 73 | 0.754 | 0.696 to 0.809 | 0.81 | 0.0 | 0.301 |
| answer_relevancy | 73 | 0.884 | 0.852 to 0.914 | 0.941 | 0.422 | 0.096 |
| context_recall | 73 | 0.925 | 0.863 to 0.979 | 1.0 | 0.0 | 0.918 |

## by author (mean, n)

| group | faithfulness | llm_context_precision_without_reference | answer_relevancy | context_recall |
|---|---|---|---|---|
| added_not_reviewed | 0.868 (n=19) | 0.673 (n=19) | 0.806 (n=19) | 0.947 (n=19) |
| added_owner_reviewed | 0.8 (n=5) | 0.8 (n=5) | 0.846 (n=5) | 1.0 (n=5) |
| owner_written | 0.948 (n=49) | 0.781 (n=49) | 0.919 (n=49) | 0.908 (n=49) |

## by category (mean, n)

| group | faithfulness | llm_context_precision_without_reference | answer_relevancy | context_recall |
|---|---|---|---|---|
| application | 0.926 (n=8) | 0.838 (n=8) | 0.916 (n=8) | 0.875 (n=8) |
| method | 0.935 (n=30) | 0.756 (n=30) | 0.913 (n=30) | 0.9 (n=30) |
| numeric_table | 0.794 (n=17) | 0.718 (n=17) | 0.823 (n=17) | 0.941 (n=17) |
| numeric_table_text | 1.0 (n=5) | 0.608 (n=5) | 0.991 (n=5) | 1.0 (n=5) |
| unnamed_target | 1.0 (n=6) | 0.904 (n=6) | 0.688 (n=6) | 1.0 (n=6) |

Not quoted (n <= 3): benchmark (n=1), comparison (n=2), definition (n=3), numeric (n=1).

## Answer relevancy: numeric questions apart (gap S14)

- numeric: mean 0.862 (n=23)
- other: mean 0.894 (n=50)

## Lowest scores

- faithfulness: G103 0.0, G106 0.0, G107 0.0, G24 0.333, G101 0.5
- llm_context_precision_without_reference: G41 0.0, G24 0.167, G107 0.2, G20 0.25, G11 0.333
- answer_relevancy: G133 0.422, G131 0.502, G59 0.515, G102 0.538, G106 0.542
- context_recall: G24 0.0, G36 0.0, G52 0.0, G53 0.0, G114 0.0

Judge usage: 730 calls, 1027560 prompt + 462890 completion tokens over 292 records (records carried over from the pilot count their pilot calls).

Refused, not scored: G07, G12, G28, G32, G34, G42, G43, G45, G46, G48, G62, G105, G110, G120, G124, G125, G126.

## Caveats

- Golden set written by the author and by Claude Code; scored by an LLM judge. Not an accuracy claim.
- Scores are conditional on the system answering: 17 refused answerable items have no score.
- One judge, one run; LLM judges vary between runs and models (second-judge agreement check pending).
- Context recall depends on golden reference quality (see eval/GOLDEN_REVIEW.md).
