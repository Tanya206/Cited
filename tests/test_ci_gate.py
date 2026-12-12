"""The CI retrieval gate: its pass/fail rule, and that the committed fixture is consistent."""

import json
import subprocess
import sys
from pathlib import Path

import pymupdf

from eval.ci_gate import CHECKS, CORPUS, _normalise, compare_to_baseline


def _summary(served_hits, served_mrr, pool_hits):
    return {
        "overall": {
            "hybrid_expand_rerank": {"6": {"page_hits": served_hits, "page_reciprocal_rank": served_mrr}},
            "hybrid_expand": {"20": {"page_hits": pool_hits, "page_reciprocal_rank": 0.0}},
            "vector": {"6": {"page_hits": 30}},
            "bm25": {"6": {"page_hits": 30}},
        }
    }


BASELINE = {**_summary(30, 0.60, 36), "tolerance": {"page_hits": 1, "page_reciprocal_rank": 0.03}}


def test_gate_passes_on_the_baseline_and_within_tolerance():
    assert all(r["passed"] for r in compare_to_baseline(_summary(30, 0.60, 36), BASELINE))
    assert all(r["passed"] for r in compare_to_baseline(_summary(29, 0.571, 35), BASELINE))


def test_gate_fails_one_question_beyond_tolerance():
    results = {r["check"]: r["passed"] for r in compare_to_baseline(_summary(28, 0.60, 36), BASELINE)}
    assert results == {
        "hybrid_expand_rerank@6 page_hits": False,
        "hybrid_expand_rerank@6 page_reciprocal_rank": True,
        "hybrid_expand@20 page_hits": True,
        "vector@6 page_hits": True,
        "bm25@6 page_hits": True,
    }


def test_gate_fails_on_an_mrr_drop_alone():
    results = compare_to_baseline(_summary(30, 0.56, 36), BASELINE)
    assert [r["passed"] for r in results] == [True, False, True, True, True]


def test_gate_checks_cover_the_served_pipeline():
    assert ("hybrid_expand_rerank", 6, "page_hits") in CHECKS


def test_committed_baseline_has_every_gate_metric():
    baseline = json.loads(Path("eval/ci_gate_baseline.json").read_text(encoding="utf-8"))
    for step, k, metric in CHECKS:
        assert metric in baseline["overall"][step][str(k)]
        assert metric in baseline["tolerance"]


def test_every_question_quote_is_on_its_expected_page():
    data = json.loads((CORPUS / "questions.json").read_text(encoding="utf-8"))
    assert len(data["items"]) == 40
    for item in data["items"]:
        for evidence in item["evidence"]:
            with pymupdf.open(CORPUS / "pdf" / f"{evidence['doc_id']}.pdf") as doc:
                text = _normalise(doc[evidence["page"] - 1].get_text())
            assert _normalise(evidence["quote"]) in text, item["id"]
            assert evidence["page"] in item["expected_pages"]


def test_committed_pdfs_match_their_yaml_sources():
    result = subprocess.run([sys.executable, "scripts/make_ci_corpus.py", "--check"], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def test_index_shape_check_catches_a_chunk_size_change():
    from eval.ci_gate import compare_index_shape

    baseline = {"chunks": 156, "mean_chunk_tokens": 150.0}
    assert all(r["passed"] for r in compare_index_shape({"chunks": 160, "mean_chunk_tokens": 145.0}, baseline))
    tiny = compare_index_shape({"chunks": 420, "mean_chunk_tokens": 48.0}, baseline)
    assert not any(r["passed"] for r in tiny)


def test_gate_fails_when_one_retriever_regresses_behind_fusion():
    current = _summary(30, 0.60, 36)
    current["overall"]["vector"]["6"]["page_hits"] = 26
    results = {r["check"]: r["passed"] for r in compare_to_baseline(current, BASELINE)}
    assert results["vector@6 page_hits"] is False
    assert results["hybrid_expand_rerank@6 page_hits"] is True
