# S27 ligature fix: before and after (2026-12-13)

Fix: the 7 Latin ligature characters (U+FB00-FB06) are replaced by their letters where text
enters the index (`fold_ligatures`, `app/core/chunking.py`). Not full NFKC: over the real index
it would also have changed 1,122 other characters, including `280²` -> `2802` and loose accents
in author names (`Kr¨ahenb¨uhl`).

Why it mattered: 4,324 ligatures in 1,450+ of 3,031 chunks. The bge tokenizer read `eﬃciently`
as `[UNK]` and `classiﬁcation` as 4 pieces (`class ##i ##ﬁ ##cation`), and BM25 could not match the
plain spelling a user types.

Index: before 3,031 chunks (`data/baseline_pre_s27_2026-12-13/`, ladders in
`eval/results/ladder_pre_s27_2026-12-13/`, identical to 2026-12-09); after 3,003 chunks, 0
ligatures, 0 chunks over 510 tokens (ladders in this folder). Golden v1 (68) and v2 (101) validate
with 0 errors. No LLM calls.

## Served pipeline (hybrid + expansion + rerank), page level

| | k | before | after | gained | lost | exact McNemar p |
|---|---|---|---|---|---|---|
| golden v1 (n=60) | 6 | 48/60, MRR 0.537 | 48/60, MRR 0.536 | 0 | 0 | 1.000 |
| golden v1 (n=60) | 20 | 56/60 | 57/60 | 1 (G36) | 0 | 1.000 |
| golden v2 (n=90) | 6 | 75/90, MRR 0.574 | 77/90, MRR 0.580 | 2 (G01, G03) | 0 | 0.500 |
| golden v2 (n=90) | 20 | 83/90 | 84/90 | 1 (G36) | 0 | 1.000 |

## Per retriever, page hits

    == golden v1 (n=60)
    vector@6: gained 1 ['G15']  lost 1 ['G46']  p=1.000
    vector@20: gained 1 ['G21']  lost 0 []  p=1.000
    bm25@6: gained 0 []  lost 0 []  p=1.000
    bm25@20: gained 0 []  lost 0 []  p=1.000
    hybrid_expand@6: gained 1 ['G34']  lost 0 []  p=1.000
    hybrid_expand@20: gained 1 ['G36']  lost 0 []  p=1.000
    hybrid_expand_rerank@6: gained 0 []  lost 0 []  p=1.000
    hybrid_expand_rerank@20: gained 1 ['G36']  lost 0 []  p=1.000
    == golden v2 (n=90)
    vector@6: gained 4 ['G01', 'G15', 'G114', 'G129']  lost 1 ['G46']  p=0.375
    vector@20: gained 3 ['G102', 'G114', 'G124']  lost 0 []  p=0.250
    bm25@6: gained 0 []  lost 0 []  p=1.000
    bm25@20: gained 0 []  lost 0 []  p=1.000
    hybrid_expand@6: gained 3 ['G34', 'G102', 'G114']  lost 0 []  p=0.250
    hybrid_expand@20: gained 1 ['G36']  lost 0 []  p=1.000
    hybrid_expand_rerank@6: gained 2 ['G01', 'G03']  lost 0 []  p=0.500
    hybrid_expand_rerank@20: gained 1 ['G36']  lost 0 []  p=1.000

## Reading

- No served-pipeline question was lost on either golden set; the gains are small and not
  statistically significant. The change is kept as a correctness fix with no measured harm, not
  as a measured improvement.
- Vector search gains most (v2 @6: 4 gained, 1 lost), as expected from the `[UNK]` finding.
- BM25 page hits did not move on either set: the questions that BM25 misses are not the ones
  whose words contained ligatures.
- v1 page MRR fell at the vector (0.462 -> 0.429) and hybrid (0.513 -> 0.489) steps while hits
  held; the served MRR is unchanged (0.537 -> 0.536), because the reranker reorders the pool.
- Chunk IDs are positional (gap M2), so the 3,003 IDs differ from the 3,031 before. Old answer
  runs and traces refer to the old IDs.
- CI corpus (316 ligatures in the rendered PDFs): served @6 33 -> 32, pool @20 36 -> 37,
  vector @6 31 -> 29, BM25 @6 34 -> 34; T02 ("refinement") went from missed to rank 1. Baseline
  re-recorded in `eval/ci_gate_baseline.json` (ADR 004: an intended change re-records in the same PR).
