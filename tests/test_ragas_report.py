from eval.ragas_report import author_group, bootstrap_ci, build_report


def _record(item_id, metric, score):
    return {
        "id": item_id,
        "metric": metric,
        "score": score,
        "judge_model": "j",
        "prompt_version": "answer_v1",
        "generator_model": "g",
        "embedding_model": "e" if metric == "answer_relevancy" else None,
        "dataset_sha256": "h",
        "scored_on": "2026-11-24",
        "judge_calls": 2,
        "judge_prompt_tokens": 10,
        "judge_completion_tokens": 5,
    }


def test_author_groups():
    assert author_group({}) == "owner_written"  # unchanged v1 items carry no provenance
    assert (
        author_group({"provenance": {"authored_by": "claude-code", "reviewed_by_owner": True}})
        == "added_owner_reviewed"
    )
    assert (
        author_group({"provenance": {"authored_by": "claude-code", "reviewed_by_owner": False}}) == "added_not_reviewed"
    )


def test_bootstrap_ci_is_seeded_and_brackets_the_mean():
    values = [0.0, 0.5, 1.0, 1.0, 0.8]
    assert bootstrap_ci(values, samples=2000) == bootstrap_ci(values, samples=2000)
    low, high = bootstrap_ci(values, samples=2000)
    assert low <= sum(values) / len(values) <= high


def test_small_groups_are_not_quoted_and_refusals_are_listed():
    golden = {"items": [{"id": f"G{i}", "category": "method" if i < 5 else "numeric"} for i in range(7)]}
    records = [_record(f"G{i}", "answer_relevancy", 1.0 if i < 5 else 0.4) for i in range(7)]
    report = build_report(records, golden, [{"id": "G9", "refused": True}, {"id": "G1", "refused": False}])
    entry = report["metrics"]["answer_relevancy"]
    assert entry["overall"]["n"] == 7
    assert "method" in entry["by_category"] and entry["by_category_too_small"] == {"numeric": 2}
    assert entry["numeric_vs_other"]["numeric"]["mean"] == 0.4
    assert report["refused_not_scored"] == ["G9"]
