# 003: Docling tables become default, as additional chunks

Date: 2026-12-08. Status: accepted. Decision D1, workstream 5F, gaps S9, M10.

## Context

PyMuPDF `find_tables()` detected 178 tables and passed only 23 as reliable; 16 of 44 papers
had none detected (booktabs tables). Table answers were the weakest part of the system:
faithfulness 0.765 on `numeric_table` (n=17), and three table misreads (G108, G109, G121).
Docling was excellent on clean results tables in a 3-paper experiment (2026-11) but merged
side-by-side tables, collapsed merged cells and read a pseudocode box as a table.

## Decision rule (owner-approved 2026-12-08, before any run)

Docling becomes the default only if exact-number answers on the 29 golden v2 table items
improve by at least 3, and v1 page hit at the served configuration drops by no more than 1 of 60.
Retrieval alone could not decide it: table questions already had 26/26 page hits (gap S9).

## Design

- Docling runs only in its own venv (`scripts/docling_tables.py`), writing one sidecar JSON per
  paper with page, bbox, caption, markdown and flags. The project venv never imports Docling.
- Each table is flagged for the failure modes seen in the experiment: duplicate header names
  (side-by-side merge), more than 20% of cells holding two or more numbers (collapsed merged
  cells), more than 30% pseudocode keywords, fewer than 2 data rows. Flagged tables are kept in
  the sidecar, not embedded.
- Unflagged tables become ADDITIONAL chunks (`chunk_type: table`, `table_source: docling`) with
  their own ID series `{doc_id}_d###`. No body text and no PyMuPDF chunk is removed, and every
  existing chunk ID is unchanged (checked: all 2,771 baseline IDs present).

## Result (2026-12-08, same day, same code, same model `openai/gpt-oss-20b`, prompt `answer_v1`)

| | PyMuPDF only | with Docling |
|---|---|---|
| tables detected / embedded | 178 / 23 | + 308 / 229 (362 chunks) |
| index chunks | 2,771 | 3,133 |
| table answers correct (n=29) | 15 | **21** |
| numeric_table (n=20) | 9 | 13 |
| numeric_table_text (n=6) | 4 | 5 |
| table_refusal (n=3) | 2 | 3 |
| v1 page hit, hybrid + expansion + rerank @6 (n=60) | 48 | **48** |

Paired: 8 items gained (G59, G61, G108, G109, G111, G112, G118, G121), 2 lost (G105, G106, both
false refusals). Exact McNemar p = 0.109.

Commands: `python -m eval.table_answer_metric --answers eval/results/table_answers_{pymupdf,docling}_2026-12-08.jsonl`;
`python -m eval.run_ladder --dataset eval/golden_v1.json --out-dir eval/results/ladder_{pymupdf,docling}_2026-12-08`.

Both parts of the rule are met, so Docling is the default (`DOCLING_TABLES_DIR`, empty value
turns it off).

## Consequences and caveats

- **Not statistically significant** at n=29 (p = 0.109). The rule was set before the run so the
  result could not be bent; it is reported as "+6 of 29, not significant", never as "Docling
  improves table accuracy by 21%".
- The generator is not fully deterministic at temperature 0 (G121 answered on 2026-12-07 and
  refused on 2026-12-08 on the same index), so some of the 10 flips are noise.
- ~~49 of 362 Docling chunks exceed bge-small's 512 tokens and are truncated when embedded.~~
  Fixed 2026-12-09, see the addendum below.
- Selection bias (S10): 20 of the table questions were written from tables PyMuPDF detected.
- Index build now needs the sidecar files (about 60 min of Docling on CPU, once) for the default
  index; without them the build silently falls back to PyMuPDF only for those papers.
- The 5D latency baselines were measured on the 2,771-chunk index.

## Addendum 2026-12-09: chunks fit the embedding limit (gap S25 closed)

**Problem.** 49 of 362 Docling chunks were longer than bge-small's 512-token input, so the
vector search never saw their ends (BM25 and the generator still got the full text). Measured
with the bge tokenizer on `data/chunks.jsonl`: median 25 tokens cut, 11,398 in total, most of
them from one table. Three causes:

1. Docling pads the markdown separator row (`|------|`) to the column width, and the tokenizer
   counts every dash. Separator rows were 25,037 of the 74,200 tokens in embeddable Docling
   tables (34%), and each split piece repeated them.
2. The caption (up to 166 tokens) was added after the 440-token row budget.
3. MAE Table 1 is six side-by-side ablation tables that Docling merged under a header row with
   no text. The duplicate-header flag could not fire (no names to compare), so 13 chunks of
   1,200-1,529 tokens, one giant row each, were embedded.

**Options.** (a) A long-context embedder (8K tokens): re-embeds all chunks, makes the image
larger, and does not touch the reranker's own 512 limit or the junk table. (b) Fix the chunker.
Chose (b): the overflow was our own sizing bug, not a model limit.

**Change** (`app/core/chunking.py`, `scripts/docling_tables.py`): separator rows compacted to
`|---|`; the caption counts against a 510-token limit (512 minus `[CLS]`/`[SEP]`) and is
shortened to 100 tokens if longer (its full text stays in the PyMuPDF caption chunk); tables
with an empty header row are flagged (`empty_header`) and not embedded. A header with numbers
but no words is still allowed (IIC Table 1 lists lambda values in its header and is valid).

**Verification** (rebuilt chunks -> embeddings -> BM25; previous index kept in
`data/baseline_docling_v1_2026-12-08/`):

| | 2026-12-08 | 2026-12-09 |
|---|---|---|
| index chunks / Docling chunks | 3,133 / 362 | 3,031 / 260 |
| Docling chunks over 510 tokens | 49 | 0 (largest 505) |
| PyMuPDF chunk IDs and texts unchanged | 2,771 / 2,771 | 2,771 / 2,771 |
| v1 page hit, hybrid + expansion + rerank @6 (n=60) | 48 | 48 |
| table answers correct (n=29) | 21 | 21 |

Versus PyMuPDF only: 8 gained (G59, G61, G102, G104, G109, G111, G118, G121), 2 lost (G105,
G106); exact McNemar p = 0.109, the same as before. Versus the 2026-12-08 Docling run, four items
flipped (gained G102, G104; lost G108, G112). In all four the required numbers were in the
retrieved context on both days, so the flips come from generation, not from the index: G104 from
the support-check "Yes." fix made after the 12-08 run, the others from generator variation
(G108 named 99.35 on 12-08 and not on 12-09; G112 quoted other rows of the same table).
The rule's outcome is unchanged.

Commands: `python -m eval.run_ladder --dataset eval/golden_v1.json --out-dir eval/results/ladder_docling_fix_2026-12-09`;
`python -m eval.table_answer_metric --answers eval/results/table_answers_docling_fix_2026-12-09.jsonl`.
