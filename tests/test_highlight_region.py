"""The evidence highlight marks the cited chunk's region, not every query keyword (gap S38).

Builds a one-page PDF in memory, so it needs no corpus files and runs on a clean checkout.
"""

import pymupdf

from app.api.routes import highlight_rectangles

CITED = (
    "SimCLR learns representations by maximizing agreement between differently augmented "
    "views of the same data example via a contrastive loss in the latent space."
)
OTHER = "Unrelated sentence that mentions SimCLR only in passing as a baseline method here."


def _page() -> tuple[pymupdf.Document, pymupdf.Page]:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_textbox(pymupdf.Rect(50, 50, 550, 150), OTHER, fontsize=11)
    page.insert_textbox(pymupdf.Rect(50, 400, 550, 520), CITED, fontsize=11)
    return document, page


def test_highlights_the_cited_region_not_the_keyword_elsewhere():
    document, page = _page()
    rectangles = highlight_rectangles(page, CITED, query="What is SimCLR?")
    document.close()
    assert rectangles
    # Every highlight lies in the cited paragraph's box (y 400-520); none on the line at the top
    # that merely mentions the query word.
    assert all(rectangle.y0 >= 395 and rectangle.y1 <= 525 for rectangle in rectangles)


def test_falls_back_to_query_words_when_the_chunk_is_not_on_the_page():
    document, page = _page()
    rectangles = highlight_rectangles(page, "4325", query="What is SimCLR?")
    document.close()
    assert rectangles  # the query fallback still marks something
