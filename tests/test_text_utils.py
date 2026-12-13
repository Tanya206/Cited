from app.core.text_utils import fold_ligatures, match_key, normalize


def test_fold_ligatures_replaces_all_seven() -> None:
    # Strings from the real index (S27): "Efﬁcient", "Inﬂuence", "oﬀers", "suﬃciently", "shuﬄed".
    assert fold_ligatures("Efﬁcient Inﬂuence oﬀers suﬃciently shuﬄed") == (
        "Efficient Influence offers sufficiently shuffled"
    )
    assert fold_ligatures("ﬅﬆ") == "stst"


def test_fold_ligatures_leaves_other_compatibility_characters_alone() -> None:
    # Full NFKC would turn 280² into 2802, insert spaces into Kr¨ahenb¨uhl and change ℓ and µ.
    # The ligature map must touch none of them.
    for text in ["280² 140²", "Kr¨ahenb¨uhl", "Ladick´y", "ℓ(µ : I(n))", "𝑃(𝑧|𝑥)", "x y", "Krähenbühl"]:
        assert fold_ligatures(text) == text


def test_fold_ligatures_walks_nested_json() -> None:
    doc = {"doc_id": "p1", "pages": [{"body_text": "ﬁne", "tables": [{"markdown": "| eﬀect |"}], "n": 3}]}
    assert fold_ligatures(doc) == {
        "doc_id": "p1",
        "pages": [{"body_text": "fine", "tables": [{"markdown": "| effect |"}], "n": 3}],
    }


def test_normalize_folds_pdf_ligatures_and_whitespace() -> None:
    assert normalize("  classiﬁers\n  use   dense\toutputs ") == "classifiers use dense outputs"


def test_match_key_tolerates_line_break_hyphenation() -> None:
    # G09: the PDF hyphenates "correlated" across a line break, but the
    # reviewer copies the quote as it reads on the page. Evidence matching is
    # a containment test of the quote inside the indexed chunk, so assert that.
    quote = match_key("resulting in two correlated views")
    chunk = match_key("resulting in two cor- related views of the same example")
    assert quote in chunk


def test_match_key_is_case_and_punctuation_insensitive() -> None:
    assert match_key("SimCLR's projection head g(·)") == match_key("simclr s projection head g")


def test_match_key_keeps_digits_distinct() -> None:
    # Alphanumeric folding must not let near-identical numbers match.
    assert match_key("mIoU is 0.999") != match_key("mIoU is 0.99")
    assert match_key("m 0.999") != match_key("m 0.9")
