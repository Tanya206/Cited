"""Citation support check (gap S20): unsupported answers are refused, supported ones pass."""

import json
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import routes
from app.core.support import lexical_support, premise_windows, split_sentences

NERF_CHUNK = "We compare against PointNet on ScanNet semantic segmentation of indoor point clouds."
NERF_ANSWER = (
    "NeRF represents a 3D scene as a continuous volumetric function that maps 3D coordinates "
    "and viewing direction to color and density."
)


def test_answer_from_model_knowledge_scores_low():
    # The R08 failure: valid chunk IDs, but the chunk says nothing the answer says.
    assert lexical_support(NERF_ANSWER, [NERF_CHUNK])["score"] < 0.4


def test_a_number_missing_from_the_evidence_scores_zero():
    result = lexical_support("DINO ViT-B/8 reaches 86.5 mAP.", ["DINO | ViT-B/8 | 1536 | 85.5 mAP"])
    assert result["score"] == 0.0 and result["sentences"][0]["missing_numbers"] == ["86.5"]


def test_differences_of_stated_numbers_count_as_supported():
    evidence = ["STEGO accuracy 77.0 on Potsdam-3; IIC accuracy 65.1"]
    answer = "STEGO accuracy on Potsdam-3 is 11.9 points higher than IIC (77.0 vs. 65.1)."
    assert lexical_support(answer, evidence)["sentences"][0]["missing_numbers"] == []


def test_thousands_separators_and_k_suffix_match():
    evidence = ["The dataset has 2400 images and approximately 120k vehicles."]
    result = lexical_support("The dataset has 2,400 images and 120,000 vehicles.", evidence)
    assert result["sentences"][0]["missing_numbers"] == []


def test_splitting_keeps_decimals_and_abbreviations_and_drops_chunk_ids():
    sentences = split_sentences("It is 85.5 mAP (77.0 vs. 65.1), see 2304.09874v1_c0043. Next one.")
    assert len(sentences) == 2 and "85.5" in sentences[0] and "_c0043" not in sentences[0]


def test_a_leading_yes_is_skipped_but_a_bare_yes_is_unverifiable():
    evidence = ["W-Net PRI 0.81; Mean Shift PRI 0.78 on BSDS300"]
    assert lexical_support("Yes. W-Net PRI is 0.81 versus Mean Shift 0.78.", evidence)["score"] >= 0.4
    assert lexical_support("Yes.", evidence)["score"] == 0.0


def test_premise_windows_are_short():
    assert premise_windows("One. Two. Three.") == ["One. Two.", "Two. Three."]


def _app(monkeypatch, answer_text, chunk_text):
    chunk = {"chunk_id": "c1", "doc_id": "d", "page_number": 1, "chunk_type": "body", "text": chunk_text}
    monkeypatch.setattr(routes, "hybrid_retrieve", lambda *args, **kwargs: [chunk])
    monkeypatch.setattr(routes, "generate_cited_answer", lambda q, chunks, usage: (answer_text, ["c1"], False))
    app = FastAPI()
    app.include_router(routes.router)
    app.state.services = SimpleNamespace(
        collection=None,
        embed_model=None,
        bm25_retriever=None,
        chunk_id_map=[],
        reranker=SimpleNamespace(rerank=lambda query, candidates, top_k: candidates),
    )
    return TestClient(app)


def test_api_refuses_an_unsupported_answer_and_logs_why(monkeypatch, tmp_path):
    body = _app(monkeypatch, NERF_ANSWER, NERF_CHUNK).post("/answer", json={"query": "How does NeRF work?"}).json()
    assert body["refused"] is True and body["citations"] == []
    assert body["refusal_reason"] == "unsupported" and body["support_score"] < 0.4
    record = json.loads((tmp_path / "requests.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    assert record["refusal_reason"] == "unsupported" and record["status"] == 200
    assert record["withheld_answer"].startswith("NeRF") and record["withheld_citation_ids"] == ["c1"]


def test_api_keeps_a_supported_answer(monkeypatch):
    chunk = "SimCLR uses a contrastive loss between two augmented views of the same image."
    body = (
        _app(monkeypatch, "SimCLR uses a contrastive loss between two augmented views.", chunk)
        .post("/answer", json={"query": "What loss does SimCLR use?"})
        .json()
    )
    assert body["refused"] is False and body["refusal_reason"] is None and body["support_score"] >= 0.4


def test_support_check_can_be_turned_off(monkeypatch):
    monkeypatch.setenv("SUPPORT_MIN_SCORE", "0")
    body = _app(monkeypatch, NERF_ANSWER, NERF_CHUNK).post("/answer", json={"query": "How does NeRF work?"}).json()
    assert body["refused"] is False


def test_failures_are_logged_with_status(monkeypatch, tmp_path):
    from app.core.generation import GenerationError

    client = _app(monkeypatch, "", "")

    def fail(*_args, **_kwargs):
        raise GenerationError("provider down")

    monkeypatch.setattr(routes, "generate_cited_answer", fail)
    assert client.post("/answer", json={"query": "What does SimCLR use?"}).status_code == 502
    record = json.loads((tmp_path / "requests.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    assert record["status"] == 502 and record["error"] == "generation"


def test_numbered_list_markers_are_not_claims():
    # G09 (2026-12-15): a correct four-item answer scored 0 because "1." and "4." were read as
    # numbers missing from the evidence.
    from app.core.support import lexical_support

    evidence = "SimCLR has a data augmentation module, a base encoder, a projection head and a contrastive loss."
    answer = (
        "SimCLR has four components:\n1. A data augmentation module. 2. A base encoder. "
        "3. A projection head. 4. A contrastive loss."
    )
    assert lexical_support(answer, [evidence])["score"] > 0.4


def test_a_sentence_ending_in_an_integer_still_checks_that_number():
    from app.core.support import lexical_support

    evidence = "The model reached an accuracy of 76 on the benchmark."
    assert lexical_support("The model reached 85. The benchmark was hard.", [evidence])["score"] == 0.0


def test_inline_parenthesised_step_markers_are_not_claims():
    # G124 (2026-12-16): "(1) ... (3) ... (4)" in a correct SLIC answer were read as numbers.
    from app.core.support import lexical_support

    evidence = (
        "SLIC initialises cluster centres on a grid, assigns pixels to the nearest centre and updates the centres."
    )
    answer = (
        "SLIC proceeds in steps: (1) initialises cluster centres on a grid; "
        "(2) assigns pixels to the nearest centre; (3) updates the centres."
    )
    assert lexical_support(answer, [evidence])["score"] > 0.4


def test_markdown_bold_list_items_are_still_list_markers():
    # G124 re-collected (2026-12-16): "1. **Initialize** ..." kept "1" and "2" as claims.
    from app.core.support import strip_list_markers

    text = "Steps:\n1. **Initialize** centres. 2. **Assign** pixels. 3. Update."
    assert strip_list_markers(text) == "Steps:\n **Initialize** centres.  **Assign** pixels.  Update."


AUTHOR_CHUNK = (
    "Tanya Sharma1, Ichchhit Baranwal2, Neeraj Badal2, Dr. Bhavana Bansal1, Anuja Sharma2\n"
    "1Jaypee Institute of Information Technology, Noida, India"
)


def test_paper_id_in_the_answer_is_not_a_missing_number():
    # Gap S39 (2026-12-18): the model named the paper by its doc ID; "2025362135" was read as
    # a number missing from the evidence and a correct answer scored 0.
    answer = "The paper written by Tanya Sharma is paper 2025362135."
    assert lexical_support(answer, [AUTHOR_CHUNK])["score"] >= 0.4


def test_affiliation_digit_glued_to_a_name_still_matches():
    assert lexical_support("Anuja Sharma is an author.", [AUTHOR_CHUNK])["score"] >= 0.4


def test_numbers_that_are_not_paper_ids_are_still_checked():
    assert lexical_support("Tanya Sharma reported 93.4 accuracy.", [AUTHOR_CHUNK])["score"] == 0.0
