import pytest

from eval.latency_report import P99_MIN_N, build_report, percentile, summarize


def test_nearest_rank_percentiles():
    values = list(range(1, 101))  # 1..100
    assert percentile(values, 50) == 50
    assert percentile(values, 95) == 95
    assert percentile([7.0], 95) == 7.0
    with pytest.raises(ValueError):
        percentile([], 50)


def test_p99_only_with_enough_requests():
    assert "p99" not in summarize([1.0] * (P99_MIN_N - 1))
    assert "p99" in summarize([1.0] * P99_MIN_N)


def _row(item_id, generate_ms, wait_s=0.0, timed=True):
    row = {
        "id": item_id,
        "generator_model": "m",
        "prompt_version": "answer_v1",
        "generator_usage": {
            "prompt_tokens": 2500,
            "completion_tokens": 300,
            "reasoning_tokens": 200,
            "total_tokens": 2800,
            "provider_calls": 1,
        },
        "load": {"pattern": "sequential"},
    }
    if timed:
        row["server_timings_ms"] = {
            "validate_ms": 0.1,
            "retrieve_ms": 80.0,
            "rerank_ms": 300.0,
            "generate_ms": generate_ms,
            "total_ms": generate_ms + 381,
        }
        row["client"] = {
            "attempts": 2 if wait_s else 1,
            "rate_limit_waits": 1 if wait_s else 0,
            "rate_limit_wait_s": wait_s,
            "error_retries": 0,
            "error_backoff_s": 0.0,
            "failed_attempts_s": 0.0,
            "successful_request_ms": generate_ms + 400,
        }
    return row


def test_waits_are_reported_apart_and_untimed_rows_are_listed():
    report = build_report([_row("G1", 900.0, wait_s=8), _row("G2", 1100.0), _row("G3", 0, timed=False)], "laptop")
    assert report["n_timed"] == 2
    assert report["excluded_without_timings"] == ["G3"]
    assert report["stages_ms"]["generate_ms"]["max"] == 1100.0  # the 8 s wait is not in it
    assert report["client_waits_and_retries"]["rate_limit_wait_s"] == 8
    assert "sequential load of 2 requests" in report["caveat"] and "laptop" in report["caveat"]
