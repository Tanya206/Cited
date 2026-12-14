"""Detect and remove running page headers from body text. Footers are never touched.

Gap S30: many papers print the title, the authors or the venue at the top of every page
("SAHA et al.: UNSUPERVISED SINGLE-SCENE SEMANTIC SEGMENTATION FOR EARTH OBSERVATION"). Every
chunk of that paper then contains the words a question about the paper uses, so retrieval and
the reranker cannot tell its pages apart.

A line is treated as furniture only if ALL of these hold, so unique text is never touched:

1. It is one of the first EDGE_LINES non-empty lines of a page (where running headers sit).
   The middle and the bottom of a page are never examined: footers can carry footnotes,
   references and page-specific notes, so they are kept (owner decision, 2026-12-14).
2. The same line, compared after lowercasing, collapsing spaces and replacing every number by
   '#' (so "IEEE TRANS., VOL. 39, 2017" matches on every page), appears at the top on at least MIN_PAGES
   pages AND on at least MIN_SHARE of the paper's pages. Footnotes, references, equation
   numbers and captions are different on every page, so they can never pass this test.
3. It has at least MIN_WORDS words. This keeps bare page numbers, equation numbers like "(3)",
   and short headings such as "Method" that may repeat by chance.
4. Page 1 is never stripped: it carries the real title and venue, which should stay findable.

Applied at chunk time, like ligature folding: the extraction JSON stays a faithful copy of the
PDF, and every removed line is reported (decision D4: never remove text silently).
"""

import re

EDGE_LINES = 3
MIN_PAGES = 3
MIN_SHARE = 0.3
MIN_WORDS = 3


def line_key(line: str) -> str:
    """Comparison key: lowercase, single spaces, every run of digits replaced by '#'."""
    return re.sub(r"\d+", "#", " ".join(line.split())).lower()


def _edge_indices(lines: list[str]) -> list[int]:
    """Positions of the first EDGE_LINES non-empty lines (the header band only)."""
    nonempty = [i for i, line in enumerate(lines) if line.strip()]
    return nonempty[:EDGE_LINES]


def find_running_lines(page_texts: list[str]) -> set[str]:
    """Return the keys of lines that repeat at the top of pages across this document."""
    counts: dict[str, int] = {}
    for text in page_texts:
        lines = text.split("\n")
        for key in {line_key(lines[i]) for i in _edge_indices(lines)}:
            counts[key] = counts.get(key, 0) + 1
    threshold = max(MIN_PAGES, MIN_SHARE * len(page_texts))
    return {key for key, n in counts.items() if n >= threshold and len(key.split()) >= MIN_WORDS}


def strip_running_lines(text: str, running: set[str], page_number: int) -> tuple[str, list[str]]:
    """Remove running-header lines from the top of one page. Returns (new text, removed lines)."""
    if page_number == 1 or not running:
        return text, []
    lines = text.split("\n")
    drop = {i for i in _edge_indices(lines) if line_key(lines[i]) in running}
    kept = [line for i, line in enumerate(lines) if i not in drop]
    return "\n".join(kept), [lines[i] for i in sorted(drop)]
