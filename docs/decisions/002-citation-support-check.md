# 002: Check that cited chunks support the answer (lexical, not NLI)

Date: 2026-12-08. Status: accepted. Gap: S20.

## Context

Citation validation checked only that each cited chunk ID exists among the reranked chunks.
On 2026-12-07 probe R08 ("How does NeRF represent a 3D scene?", nothing on NeRF in the corpus)
was answered from the model's own knowledge with two valid IDs pointing at unrelated chunks.
A valid ID is not evidence. This is the main credibility gap of a "cited answers" system.

## Options measured

Script: `python -m eval.support_eval`. Data: 80 answered golden v2 items (premise: their 6
reranked contexts, because cited IDs were not stored then), labelled by Ragas faithfulness
(nemotron judge); R08 and R10 with the chunks they actually cited. No LLM calls.

| Scorer | Threshold | Good answers flagged (faithfulness 1, n=61) | Faithfulness <= 0.5 flagged (n=4) | R08 | CPU per answer |
|---|---|---|---|---|---|
| NLI `cross-encoder/nli-deberta-v3-xsmall`, whole chunk as premise | 0.4 | 59 | 4 | caught | p50 1.2 s |
| Same NLI, premises of 2 sentences | 0.4 | 46 | 4 | caught | p50 3.8 s |
| Lexical: content-word coverage, every number must appear | 0.4 | 0 | 2 (G108, G109) | caught | under 1 ms |

Result files: `eval/results/support_eval_2026-12-08_run{1_wholechunk,2_windows,3_lexical}.json`.

The NLI model fails on this corpus's answers: terse numeric and table answers, and paper text,
are far from its training pairs. A larger NLI model might do better but costs seconds per answer
on CPU and another download; it is not justified by these numbers.

## Decision

Lexical support at 0.4, computed against the cited chunks only, in `app/core/support.py`.
An answer below the threshold becomes the standard refusal with `refusal_reason: "unsupported"`;
`support_score` is returned and logged either way. `SUPPORT_MIN_SCORE=0` turns it off.

Rules, each added for a measured false flag, not tuned to a score:
- a number in the answer must appear in the cited text, unless it is the difference of two
  numbers stated in the same sentence (G39: "11.9 points higher, 77.0 vs 65.1");
- `2,400` = `2400`, `120k` = `120000` (G60, G114);
- "vs." and "e.g." do not end a sentence; chunk IDs pasted into the prose are ignored (G108).

## Consequences

- R08 is now refused live (support 0.0; the check adds 0.8 ms).
- It catches invented numbers and answers from outside knowledge. It does not catch an answer
  that reuses the chunk's words with the wrong meaning: G107 and G46 (judge faithfulness 0.0
  and 0.33) score 1.0. Semantic support stays the judge's job offline.
- **In-sample caveat.** The three rules were written after looking at these 80 answers, so 0 of
  61 is optimistic. Out-of-sample check: the table answers re-collected in 5F, with cited IDs.
- Golden premises were all 6 contexts; a cited-only check sees less text, so false flags in
  production can only be higher than measured here.
