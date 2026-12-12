# Synthetic CI corpus

**Everything in this folder is fictional.** The 16 "papers", their methods (Corvid, Thistle, Quill,
...), datasets (Kestrel-6, Cobblestone-19, Meridian-27, Tidewater-4), authors and numbers were
invented for testing. Every PDF page says so in its footer. Do not cite them.

## Why it exists

CI cannot use the real corpus: the papers are copyrighted and `data/` is not in git. The retrieval
gate (`python -m eval.ci_gate`) therefore runs the real pipeline on this corpus: PyMuPDF extraction,
chunking with the committed Docling sidecars, bge-small embeddings in Chroma, BM25, fusion,
expansion and reranking. It fails the build when retrieval drops below
`eval/ci_gate_baseline.json` minus the approved tolerance.

It detects regressions. It does not measure retrieval quality on real papers; those numbers come
from the local evaluation on the 44-paper corpus.

## What the papers contain, and why

| Feature | Why it is there |
|---|---|
| One shared topic (unsupervised segmentation) and four shared benchmarks | Papers compete for the same questions, as real papers do |
| Related Work sections that quote other papers' numbers | The right answer is the source paper's table, not the sentence that cites it |
| Full-grid tables (57) | PyMuPDF detects these as tables |
| Booktabs tables with horizontal rules only (9) | PyMuPDF misses these, as on real papers; their numbers survive only in body text, and Docling recovers them |
| `Table 1:` and IEEE `TABLE I:` captions | Guards the Roman-numeral caption fix |
| One- and two-column layouts | Exercises the column-ordering code |
| A 27-row table | Exercises table splitting at the embedding limit |
| Ablations, per-class tables, analysis and discussion sections, appendices with hyperparameter tables | Answers sit deep in a paper, among many similar tables, as in real papers |
| Reference lists of 14-36 entries (378 in total) | Reference chunks mention method names without answering anything, as in real papers |
| Figures (26) with captions, equations | Real paper structure |

Papers are 4-5 pages (65 pages, about 22,800 words of source). The gate index has 332 chunks.

Where the 40 answers are:

| Page | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Answers | 7 | 13 | 9 | 9 | 2 |

## Files

- `papers/*.yaml`: the source of each paper.
- `pdf/*.pdf`: rendered by `python scripts/make_ci_corpus.py`. The renderer fails if any word of a
  paper is missing from its PDF, and `--check` fails when a committed PDF's text no longer matches
  its YAML (run by `tests/test_ci_gate.py`).
- `docling/*.json`: Docling table sidecars, made once in the separate Docling venv with
  `..\docling_test\Scripts\python.exe scripts/docling_tables.py --pdfs tests/fixtures/ci_corpus/pdf --out tests/fixtures/ci_corpus/docling`.
- `questions.json`: 40 retrieval questions written by claude-code from the YAML (no LLM call). Each
  has an evidence quote; `python -m eval.ci_gate --locate` finds the page of each quote in the PDF and
  fills `expected_pages`, so pages are never typed by hand.
  Several questions avoid the paper's name or wording ("the vehicle class" for car, "the
  training-free superpixel method" for Quill), and several have a trap: the same number also appears
  in another paper that cites or re-evaluates it.

| Category | n | Tests |
|---|---|---|
| numeric_table | 10 | a number in a detected table |
| numeric_text | 6 | a number only in prose or a booktabs table |
| method | 8 | how a method works |
| definition | 6 | a defined term |
| cross_paper | 6 | a number several papers mention; the source paper must win |
| appendix | 4 | training details late in a paper |

## Changing the corpus

Edit a YAML file, then run `python scripts/make_ci_corpus.py`, the Docling command above,
`python -m eval.ci_gate --locate` and `python -m eval.ci_gate --write-baseline`, and commit all of
it in one pull request so the baseline change is visible in review.

To check that the gate still catches regressions, run the deliberate breaks:
`python scripts/ci_gate_breaks.py bm25_dropped` (also `shuffled_fusion`, `tiny_chunks`,
`no_query_prefix`). Exit code 1 means the gate failed, as it should.

## Known limits

- Circular: the same author wrote the papers and the questions, so the questions match the text
  more closely than real users' questions would.
- Shorter than real papers: 4-5 pages and about 1,400 words each, against 8-20 pages and 5,000+
  words for the real corpus.
- Similar difficulty, by measurement only: the served pipeline finds the right page for 33 of 40
  questions here (83%), against 48 of 60 (80%) on the real papers. This was not tuned towards a
  target; it is what the longer papers and reworded questions gave.
- The renderer can split a table across a page break, which LaTeX would not. No question's answer
  is on the far side of a split (checked when the questions were written).
