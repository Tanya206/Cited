import json
from pathlib import Path

from app.core.query_validation import is_actionable_question
from eval.run_refusals import classify, is_correct, load_cases, summarize


def test_outcomes_separate_validation_from_model_refusals():
    assert classify({"refused": True, "prompt_version": None}) == "validation_rejected"
    assert classify({"refused": True, "prompt_version": "answer_v1"}) == "model_refused"
    assert classify({"refused": False, "prompt_version": "answer_v1"}) == "answered"


def test_clarification_must_come_from_validation():
    assert is_correct("clarification", "validation_rejected")
    assert not is_correct("clarification", "model_refused")
    assert is_correct("refusal", "model_refused") and not is_correct("refusal", "answered")


def test_cases_cover_golden_refusals_and_all_probes():
    golden = json.loads(Path("eval/golden_v2.json").read_text(encoding="utf-8"))
    probes = json.loads(Path("eval/refusal_probes.json").read_text(encoding="utf-8"))
    cases = load_cases(golden, probes)
    assert len(probes["items"]) == 15
    assert sum(c["expected"] == "clarification" for c in cases) == 1
    assert len(cases) == sum(1 for i in golden["items"] if i.get("expects_refusal")) + 15
    assert all(is_actionable_question(p["question"]) for p in probes["items"])  # they reach the model


def test_summary_counts_false_refusals_from_answer_runs():
    records = [
        {"id": "R01", "category": "off_topic", "expected": "refusal", "outcome": "model_refused", "correct": True},
        {"id": "R06", "category": "adjacent_topic", "expected": "refusal", "outcome": "answered", "correct": False},
        {
            "id": "G50",
            "category": "clarification",
            "expected": "clarification",
            "outcome": "validation_rejected",
            "correct": True,
        },
    ]
    runs = [{"id": "G01", "refused": False}, {"id": "G24", "refused": True}]
    summary = summarize(records, runs)
    assert summary["refusal_rate"]["n"] == 2 and summary["refusal_rate"]["refused"] == 1
    assert summary["refusal_rate"]["answered_ids"] == ["R06"]
    assert summary["false_refusal_rate"] == {"n": 2, "refused": 1, "ids": ["G24"]}
