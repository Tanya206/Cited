"""Running-header stripping (gap S30) must remove only repeated lines at the top of pages."""

from app.core.page_furniture import find_running_lines, line_key, strip_running_lines

HEADER = "SAHA et al.: UNSUPERVISED SINGLE-SCENE SEMANTIC SEGMENTATION"


def make_pages(n: int = 6) -> list[str]:
    pages = [f"{HEADER}\nTitle page text.\nAbstract here.\n1"]
    words = ["alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta", "theta"]
    for i in range(2, n + 1):
        w = words[i]
        pages.append(
            f"{HEADER}\n{i}\nBody sentence about {w}.\n"
            f"More text on {w}.\n(3)\n1 Footnote citing the {w} paper.\nPage {i} of {n}"
        )
    return pages


def test_line_key_ignores_numbers_case_and_spacing():
    assert line_key("Page 3  of 23") == line_key("page 4 of 23") == "page # of #"


def test_repeated_header_is_found_but_repeated_footer_is_not():
    # Footers can carry footnotes and references, so the bottom of a page is never examined.
    running = find_running_lines(make_pages())
    assert line_key(HEADER) in running
    assert "page # of #" not in running


def test_unique_lines_numbers_and_short_lines_are_not_found():
    running = find_running_lines(make_pages())
    # Footnotes differ per page; "(3)" and bare page numbers are under 3 words.
    assert not any("footnote" in key for key in running)
    assert "(#)" not in running and "#" not in running


def test_strip_keeps_body_footnotes_and_equation_numbers():
    pages = make_pages()
    running = find_running_lines(pages)
    text, removed = strip_running_lines(pages[2], running, page_number=3)
    assert HEADER not in text
    assert removed == [HEADER]
    for kept in ("Body sentence about delta.", "(3)", "1 Footnote citing the delta paper.", "Page 3 of 6"):
        assert kept in text


def test_page_one_is_never_stripped():
    pages = make_pages()
    running = find_running_lines(pages)
    text, removed = strip_running_lines(pages[0], running, page_number=1)
    assert text == pages[0] and removed == []


def test_header_text_in_the_middle_of_a_page_is_kept():
    pages = make_pages()
    running = find_running_lines(pages)
    middle = "a\nb\nc\n" + HEADER + "\nd\ne\nf"
    text, removed = strip_running_lines(middle, running, page_number=4)
    assert HEADER in text and removed == []


def test_rare_repeats_are_not_furniture():
    # A line on only 2 of 10 pages is below both MIN_PAGES and MIN_SHARE.
    pages = [f"Some repeated line here\nbody {i}" if i < 2 else f"body {i}" for i in range(10)]
    assert find_running_lines(pages) == set()


def test_lines_differing_only_in_numbers_count_as_the_same_line():
    # Known behaviour, by design: "IEEE Trans. vol. 39, p. 3" and "... p. 4" are one header. The
    # dry run (python -m eval.header_audit) lists every removed line so this can be reviewed.
    pages = [f"IEEE Trans. vol. 39, p. {i}\ntext {w}" for i, w in enumerate(["a", "b", "c", "d"], start=1)]
    assert "ieee trans. vol. #, p. #" in find_running_lines(pages)


def test_chunk_document_strips_headers_from_body_chunks_and_logs_them(tmp_path):
    import json

    from app.core.chunking import chunk_document

    header = "Saha et al.: Unsupervised Single-Scene Segmentation"
    pages = [{"page_number": 1, "body_text": f"{header}\nAbstract text.", "tables": [], "captions": []}]
    topics = {2: "clustering", 3: "superpixels", 4: "contrastive loss", 5: "graph cuts"}
    for n, topic in topics.items():
        body = f"{header}\nMethod text about {topic}.\n1 Footnote citing a {topic} paper.\n{header}"
        pages.append({"page_number": n, "body_text": body, "tables": [], "captions": []})
    path = tmp_path / "doc.json"
    path.write_text(json.dumps({"doc_id": "doc", "pages": pages}), encoding="utf-8")

    log: list[dict] = []
    chunks, _ = chunk_document(str(path), log)
    by_page = {c["page_number"]: c["text"] for c in chunks}

    assert by_page[1].startswith(header)  # title page kept
    for n, topic in topics.items():
        assert not by_page[n].startswith(header)  # running header gone
        assert by_page[n].endswith(header)  # same text at the bottom of the page is kept
        assert f"1 Footnote citing a {topic} paper." in by_page[n]
    assert [(r["page_number"], r["line"]) for r in log] == [(n, header) for n in range(2, 6)]
