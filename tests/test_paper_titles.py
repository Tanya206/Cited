"""Display titles for papers (gap S37): the doc ID stays the key, the title is what people see."""

import json
from pathlib import Path

from app.core.paper_links import paper_title
from frontend.render import answer_card_html, humanise, load_titles

ROOT = Path(__file__).resolve().parents[1]


def _golden_doc_ids() -> set[str]:
    data = json.loads((ROOT / "eval" / "golden_dataset.json").read_text(encoding="utf-8"))
    ids: set[str] = set()

    def walk(node):
        if isinstance(node, dict):
            if isinstance(node.get("doc_id"), str):
                ids.add(node["doc_id"])
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(data)
    return ids


def test_every_corpus_paper_has_a_title_and_no_unknown_ids():
    # The golden set references all 44 corpus papers, so it works on a clean checkout (no data/).
    titles = load_titles()
    golden = _golden_doc_ids()
    assert len(golden) == 44
    assert set(titles) == golden
    assert all(title.strip() and title not in titles for title in titles.values())


def test_api_title_falls_back_to_the_doc_id():
    assert paper_title("Reference 7 SimCLR Contrastive learning") == (
        "A Simple Framework for Contrastive Learning of Visual Representations"
    )
    assert paper_title("not-a-paper") == "not-a-paper"


TITLES = {
    "Reference 1  Long_Fully_Convolutional_Networks_2015_CVPR_paper": "Fully Convolutional Networks",
    "Reference 13 Unsupervised_Single-Scene_Semantic_Segmentation_fo (1)": "Single-Scene Segmentation",
    "macqueen": "Some Methods for Classification",
    "1210.5644v1": "Fully Connected CRFs",
}


def test_humanise_replaces_ids_in_prose_longest_first():
    answer = (
        "Reference 13 Unsupervised_Single-Scene_Semantic_Segmentation_fo (1) builds on "
        "Reference 1  Long_Fully_Convolutional_Networks_2015_CVPR_paper, and 1210.5644v1 adds a CRF."
    )
    assert humanise(answer, TITLES) == (
        "Single-Scene Segmentation builds on Fully Convolutional Networks, and Fully Connected CRFs adds a CRF."
    )


def test_humanise_leaves_partial_matches_and_plain_answers_alone():
    plain = "SimCLR uses two augmented views and a contrastive loss."
    assert humanise(plain, TITLES) == plain
    assert humanise("macqueenish and x1210.5644v1 and 1210.5644v12", TITLES) == (
        "macqueenish and x1210.5644v1 and 1210.5644v12"
    )
    assert humanise("As macqueen showed.", TITLES) == "As Some Methods for Classification showed."


def test_answer_card_shows_titles_and_still_escapes():
    html = answer_card_html("<b>macqueen</b>", {"macqueen": "K-means & friends"})
    assert "K-means &amp; friends" in html
    assert "<b>" not in html
