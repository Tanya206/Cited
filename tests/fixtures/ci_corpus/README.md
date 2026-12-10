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
| Full-grid tables (26) | PyMuPDF detects these as tables |
| Booktabs tables with horizontal rules only (6) | PyMuPDF misses these, as on real papers; their numbers survive only in body text, and Docling recovers them |
| `Table 1:` and IEEE `TABLE I:` captions | Guards the Roman-numeral caption fix |
| One- and two-column layouts | Exercises the column-ordering code |
| A 27-row table | Exercises table splitting at the embedding limit |
| Figure boxes with captions, equations, references, appendices | Real paper structure |

Papers are 2-4 pages (39 pages in total). The gate index has 156 chunks.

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

| Category | n | Tests |
|---|---|---|
| numeric_table | 10 | a number in a detected table |
| numeric_text | 6 | a number only in a booktabs table or prose |
| method | 8 | how a method works |
| definition | 6 | a defined term |
| cross_paper | 6 | a number several papers mention; the source paper must win |
| appendix | 4 | training details late in a paper |

## Changing the corpus

Edit a YAML file, then run `python scripts/make_ci_corpus.py`, the Docling command above,
`python -m eval.ci_gate --locate` and `python -m eval.ci_gate --write-baseline`, and commit all of
it in one pull request so the baseline change is visible in review.

## Known limits

- Circular: the same author wrote the papers and the questions, so the questions match the text
  more closely than real users' questions would.
- Easier than the real corpus: the served pipeline finds the right page for 38 of 40 questions here,
  against 48 of 60 on the real papers, so the gate has little room to show improvements. It is
  meant to catch drops.
- Short papers: 21 of the 40 answers are on page 1.
