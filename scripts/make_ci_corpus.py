"""Render the synthetic CI corpus: one YAML file per fictional paper -> one PDF (workstream 5E).

The CI retrieval gate cannot use the real papers (copyrighted, and data/ is not in git), so it
runs the real pipeline on these instead. The papers are written to look like research papers to
the extractor: title block, abstract, numbered sections, one- or two-column layout, captions in
"Table 1:" and IEEE "TABLE I:" styles, full-grid tables (PyMuPDF detects them) and booktabs tables
with horizontal rules only (PyMuPDF misses them, so their numbers survive only as body text),
figure boxes, equations, references and appendices. Every method, dataset and number is invented,
and every page says so in its footer.

    python scripts/make_ci_corpus.py            # render all papers
    python scripts/make_ci_corpus.py --check    # exit 1 if a committed PDF is out of date

The PDFs are committed, so the gate's input changes only when a PDF changes in a diff.
"""

from __future__ import annotations

import argparse
import html
import io
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

import pymupdf
import yaml

ROOT = Path("tests/fixtures/ci_corpus")
FOOTER = (
    "SYNTHETIC TEST DOCUMENT for the Cited CI gate. Fictional methods, datasets and results; not a real publication."
)
WIDTH, HEIGHT = pymupdf.paper_size("letter")
MARGIN, GUTTER = 54, 14
WORD = re.compile(r"[a-z0-9]+")
ROMAN = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]

CSS = """
* { font-family: serif; font-size: BASEpt; line-height: LH; }
h1 { font-size: 15pt; text-align: center; margin: 0 0 6pt 0; }
h2 { font-size: 11pt; margin: 8pt 0 3pt 0; }
h3 { font-size: 10pt; margin: 6pt 0 2pt 0; }
p { margin: 0 0 4pt 0; text-align: justify; }
.authors { text-align: center; font-size: 10pt; margin-bottom: 4pt; }
.abstract { margin: 4pt 24pt 6pt 24pt; font-size: 9pt; }
.equation { text-align: center; margin: 4pt 0; }
.caption { font-size: 8.5pt; margin: 4pt 0 2pt 0; }
.ref { font-size: 8.5pt; margin: 0 0 2pt 0; }
table { border-collapse: collapse; margin: 2pt 0 6pt 0; }
table.grid td, table.grid th { border: 0.6pt solid black; padding: 1.5pt 3pt; font-size: 8.5pt; }
table.booktabs td, table.booktabs th { padding: 1.5pt 4pt; font-size: 8.5pt; }
table.booktabs tr.top th { border-top: 1pt solid black; border-bottom: 0.5pt solid black; }
table.booktabs tr.last td { border-bottom: 1pt solid black; }
"""


def _e(text: object) -> str:
    return html.escape(str(text), quote=False)


def table_html(block: dict, number: int, roman: bool) -> str:
    label = f"TABLE {ROMAN[number]}:" if roman else f"Table {number}:"
    style = block.get("style", "grid")
    head = "".join(f"<th>{_e(cell)}</th>" for cell in block["header"])
    rows = block["rows"]
    body = "".join(
        f"<tr{' class="last"' if style == 'booktabs' and i == len(rows) - 1 else ''}>"
        + "".join(f"<td>{_e(cell)}</td>" for cell in row)
        + "</tr>"
        for i, row in enumerate(rows)
    )
    top = " class='top'" if style == "booktabs" else ""
    return f"<p class='caption'>{label} {_e(block['caption'])}</p><table class='{style}'><tr{top}>{head}</tr>{body}</table>"


def sections_html(sections: list[dict], counters: dict, roman: bool) -> str:
    out = []
    for section in sections:
        out.append(f"<h2>{_e(section['heading'])}</h2>")
        for block in section.get("blocks", []):
            if isinstance(block, str):
                out.append(f"<p>{_e(block)}</p>")
            elif "subheading" in block:
                out.append(f"<h3>{_e(block['subheading'])}</h3>")
            elif "equation" in block:
                out.append(f"<p class='equation'>{_e(block['equation'])}</p>")
            elif "table" in block:
                counters["table"] += 1
                out.append(table_html(block["table"], counters["table"], roman))
            elif "figure" in block:
                counters["figure"] += 1
                fig = block["figure"]
                # A real image: the layout engine moves it to the next column when it does not fit. A
                # fixed-height <div> was silently truncating everything after it.
                out.append(f"<img src='figure.png' width='100%' height='{int(fig.get('height', 80))}'/>")
                out.append(f"<p class='caption'>Figure {counters['figure']}: {_e(fig['caption'])}</p>")
            else:
                raise ValueError(f"unknown block: {block}")
    return "".join(out)


def source_words(paper: dict) -> Counter:
    """Every word the paper's YAML contains, for the self-check in render()."""
    found: list[str] = []

    def walk(value: object) -> None:
        if isinstance(value, str):
            found.extend(WORD.findall(value.lower()))
        elif isinstance(value, list):
            for item in value:
                walk(item)
        elif isinstance(value, dict):
            for key, item in value.items():
                if key not in ("layout", "caption_style", "style", "height"):
                    walk(item)

    walk(paper)
    return Counter(found)


def figure_png() -> bytes:
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 40, 20), 0)
    pixmap.set_rect(pixmap.irect, (221, 221, 221))
    return pixmap.tobytes("png")


def paper_html(paper: dict) -> tuple[str, str]:
    """(title block, body) as HTML."""
    head = (
        f"<h1>{_e(paper['title'])}</h1><p class='authors'>{_e(paper.get('authors', 'Anonymous Authors'))}</p>"
        f"<p class='abstract'><b>Abstract.</b> {_e(paper['abstract'])}</p>"
    )
    counters = {"table": 0, "figure": 0}
    roman = paper.get("caption_style") == "roman"
    body = sections_html(paper["sections"], counters, roman)
    if paper.get("references"):
        body += "<h2>References</h2>" + "".join(
            f"<p class='ref'>[{i}] {_e(ref)}</p>" for i, ref in enumerate(paper["references"], 1)
        )
    if paper.get("appendix"):
        body += sections_html(paper["appendix"], counters, roman)
    return head, body


def render(paper: dict) -> tuple[bytes, int]:
    """Lay the paper out with PyMuPDF's Story engine, add footers; return (PDF bytes, pages).

    Rendered in memory, and saved without a fresh document ID, so the same YAML and the same
    PyMuPDF version give byte-identical PDFs (checked by --check)."""
    head, body = paper_html(paper)
    columns = 2 if paper.get("layout") == "twocol" else 1
    buffer = io.BytesIO()
    writer = pymupdf.DocumentWriter(buffer)
    # One-column papers look like arXiv preprints (12pt, 1.5 spacing, wide margins); two-column like
    # conference papers (10pt).
    css = CSS.replace("BASE", "10" if columns == 2 else "12").replace("LH", "1.35" if columns == 2 else "1.5")
    margin = MARGIN if columns == 2 else 72
    archive = pymupdf.Archive()
    archive.add(figure_png(), "figure.png")
    head_story = pymupdf.Story(html=head, user_css=css)
    body_story = pymupdf.Story(html=body, user_css=css, archive=archive)
    first, more = True, True
    while more:
        device = writer.begin_page(pymupdf.Rect(0, 0, WIDTH, HEIGHT))
        top = margin
        if first:
            _, filled = head_story.place(pymupdf.Rect(margin, margin, WIDTH - margin, HEIGHT - margin))
            head_story.draw(device)
            top, first = pymupdf.Rect(filled).y1 + 8, False
        width = (WIDTH - 2 * margin - GUTTER * (columns - 1)) / columns
        for column in range(columns):
            if more:
                x0 = margin + column * (width + GUTTER)
                more, _ = body_story.place(pymupdf.Rect(x0, top, x0 + width, HEIGHT - margin))
                body_story.draw(device)
        writer.end_page()
    writer.close()
    doc = pymupdf.open("pdf", buffer.getvalue())
    for page in doc:
        page.insert_text((margin, HEIGHT - 26), f"{FOOTER}  Page {page.number + 1}", fontsize=6.5)
    doc.set_metadata({"title": paper["title"], "producer": "Cited CI corpus", "creator": "make_ci_corpus.py"})
    # Self-check: every word of the source must be in the PDF. The layout engine can drop content
    # without an error (it did, after an oversized figure); this turns that into a failure.
    # NFKC turns ligature glyphs (U+FB01 for "fi") back into letters before comparing.
    pdf_text = unicodedata.normalize("NFKC", " ".join(page.get_text() for page in doc)).lower()
    missing = source_words(paper) - Counter(WORD.findall(pdf_text))
    if missing:
        raise RuntimeError(
            f"{paper['title'][:40]}: {sum(missing.values())} words missing from the PDF, e.g. {list(missing)[:8]}"
        )
    data, pages = doc.tobytes(garbage=4, deflate=True, no_new_id=True), len(doc)
    doc.close()
    return data, pages


def page_texts(pdf: bytes) -> list[str]:
    """Text of each page. --check compares this, not bytes, so it holds across operating systems."""
    with pymupdf.open("pdf", pdf) as doc:
        return [page.get_text() for page in doc]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument(
        "--check", action="store_true", help="fail if a committed PDF's text differs from a fresh render"
    )
    args = parser.parse_args()
    stale = []
    for source in sorted((args.root / "papers").glob("*.yaml")):
        paper = yaml.safe_load(source.read_text(encoding="utf-8"))
        target = args.root / "pdf" / f"{source.stem}.pdf"
        data, pages = render(paper)
        if args.check:
            if not target.exists() or page_texts(target.read_bytes()) != page_texts(data):
                stale.append(source.stem)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        print(f"{source.stem}: {pages} pages")
    if stale:
        print("out of date (run scripts/make_ci_corpus.py):", ", ".join(stale))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
