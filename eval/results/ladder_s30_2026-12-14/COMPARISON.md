# S30 running-header stripping: before and after (2026-12-14)

Fix: repeated lines at the top of pages 2+ (paper title, authors, venue) are removed from body
text at chunk time (`app/core/page_furniture.py`). Rule: one of the first 3 lines of a page;
repeats on >= 3 pages and >= 30% of the paper's pages; >= 3 words; page 1 never touched; footers
never touched (owner decision). Removed lines are listed in `data/stripped_headers.jsonl`; the
dry run is `eval/results/header_audit_2026-12-14.md` (15 papers, 242 lines, 0.52% of body words,
0 of 254 golden quotes affected).

Why: on golden v2, 12 of the 13 served page misses were in the 15 papers with running headers
(12/33 items) against 1/57 elsewhere (Fisher exact p = 1.3e-5). Header papers also tend to be
longer, so that association alone did not prove cause; this before/after does.

Index: before 3,003 chunks (`data/baseline_pre_s30_2026-12-14/`, ladders in
`eval/results/ladder_s27_2026-12-13/`); after 3,001 chunks, 0 over 510 tokens. Golden v1 (68)
and v2 (101) validate with 0 errors. CI gate unchanged (7/7 PASS, identical numbers: the
synthetic papers have no running headers). No LLM calls.

## Served pipeline (hybrid + expansion + MiniLM rerank), page level

| | k | before | after | gained | lost | exact McNemar p | MRR change [95% CI] |
|---|---|---|---|---|---|---|---|
| golden v1 (n=60) | 6 | 48/60 | 51/60 | 3 (G11, G14, G57) | 0 | 0.250 | +0.018 [-0.012, +0.049] |
| golden v1 (n=60) | 20 | 57/60 | 56/60 | 0 | 1 (G36) | 1.000 | +0.011 [-0.016, +0.039] |
| golden v2 (n=90) | 6 | 77/90 | 80/90 | 3 (G11, G14, G57) | 0 | 0.250 | +0.012 [-0.008, +0.033] |
| golden v2 (n=90) | 20 | 84/90 | 83/90 | 0 | 1 (G36) | 1.000 | +0.007 [-0.011, +0.026] |

## Per retriever, page hits at k=6

| | v1 before -> after | v2 before -> after |
|---|---|---|
| vector | 41 -> 41 | 65 -> 65 |
| bm25 | 42 -> 44 (G48, G57 gained) | 66 -> 66 (G48, G57 gained; G115, G125 lost) |
| hybrid (RRF) | 50 -> 50 (G18 gained, G56 lost) | 76 -> 76 (G18, G45 gained; G115, G56 lost) |

## Reading

- The served top 6 gains 3 items on each set and loses none. G14 is the case the reranker
  diagnosis traced to the "SAHA et al." header; it is now found. Not statistically significant
  (p = 0.25 with 3 discordant items): a consistent direction, no harm measured.
- The gain comes mostly from the reranker: fusion alone is unchanged at k=6. With the header
  gone, the cross-encoder no longer scores every page of a paper as matching its title.
- One loss in the 20-candidate pool (G36), not in what the generator sees.
- The Fisher association predicted more than 3 fixes; most remaining misses in header papers
  have another cause (method/procedural questions, gap S31).

Reproduce: `python -m eval.header_audit`, then the rebuild order (chunking -> embeddings ->
bm25_index), then `python -m eval.run_ladder --dataset eval/golden_v2.json --out-dir <dir>`.
