# 5E walkthrough: CI that fails when retrieval gets worse

## What changed, in plain language

Before 5E, CI ran the unit tests. A change that made retrieval worse could still get a green tick.
Now every push also:

1. **Lints the code** (`ruff check`, `ruff format --check`), in a separate job that fails in seconds.
2. **Builds a small search index from 16 fictional papers** and asks 40 questions. The build fails
   when the right page is found for fewer questions than the recorded baseline allows, or when the
   index suddenly has a very different number or size of chunks.

The papers are fake because the real ones cannot go in a public repository. They are built to
look like real papers to the extractor:
- two-column pages;
- tables with full grid lines, and booktabs tables that PyMuPDF misses;
- IEEE "TABLE I" captions;
- Related Work sections that quote other papers' numbers.

Every page says it is fictional.

## Why each piece exists

| Piece | Reason |
|---|---|
| YAML source, rendered PDF | Reviewable text; the PDF is what the pipeline really reads |
| Renderer self-check (every word must be in the PDF) | The layout engine silently dropped text after an oversized figure |
| Pages located from quotes | Expected pages come from the PDF, never from memory |
| Docling sidecars committed | Docling cannot run in CI (separate venv), but its chunks are the production default |
| Index-shape check | 50-token chunks still find the right page, so the hit metric could not see that break |
| Tolerance (1 question, 0.03 MRR, 15% shape) | Absorbs tiny float differences between machines; still catches the breaks we tried |

## See it yourself

Run the gate (about one minute after the models are cached):

```powershell
.\venv\Scripts\python.exe -m eval.ci_gate
```

Expect the per-step table and five PASS lines. Then read a paper the gate uses:

```powershell
start tests\fixtures\ci_corpus\pdf\ci02_thistle.pdf
```

Check that every committed PDF still matches its YAML:

```powershell
.\venv\Scripts\python.exe scripts\make_ci_corpus.py --check
```

Run the lint the way CI does:

```powershell
.\venv\Scripts\python.exe -m ruff check .
```

Read the red-build evidence: `eval/results/ci_gate_red_build_2026-12-10.md`.

## Numbers (2026-12-10)

| Run | Served page hits | Served page MRR | Gate |
|---|---|---|---|
| baseline | 38/40 | 0.709 | — |
| RRF shuffled | 36/40 | — | fails |
| BM25 dropped | 35/40 | — | fails |
| 50-token chunks | — (index 517 chunks) | — | fails on index shape |
| bge prefix removed | 38/40 | 0.709 | passes (documented limit) |

## Found along the way

- **Ligatures (S27, High).** 1,520 of the 3,031 real chunks contain characters such as `ﬁ` (one
  glyph for "fi"). BM25 cannot match "classification" against "classiﬁcation". The fix is NFKC
  normalisation in extraction; it needs a rebuild, so it is the next proposal.
- **Abstract order (S28, Low).** On two-column first pages with a short title, the abstract is
  read after both columns. It affects reading order within a page, not which page is found.
- **`scripts/ask_ids.py`.** After six rate-limit errors it saved the previous question's answer
  under the current ID. Found because the linter flagged an unused loop variable. Fixed.

## Interview points

- "CI can't hold my corpus, so it runs my real pipeline on a synthetic corpus I can publish, and
  fails the build if retrieval drops below a baseline. It catches regressions; quality numbers come
  from the full local evaluation."
- "I tested the test: I broke retrieval four ways. It caught three. The fourth, removing the
  embedding prompt, moved only one retriever and fusion absorbed it. That's below the gate's
  resolution of one question in forty, and I document it rather than tune the gate to it."
- "Page hit rate couldn't see a chunk-size regression, so I added an index-shape snapshot check.
  Intended changes update the baseline in the same PR, where the reviewer sees the numbers move."
- "I'd build this gate earlier next time. I checked every change by hand with the evaluation
  script, which worked, but depended on me remembering to run it."
