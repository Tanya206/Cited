from eval.request_report import percentile, summarize


def test_nearest_rank_percentiles():
    values = list(range(1, 101))
    assert percentile(values, 50) == 50 and percentile(values, 95) == 95 and percentile(values, 99) == 99
    assert percentile([7.0], 99) == 7.0 and percentile([], 50) is None


def _rec(status=200, refused=False, reason=None, citations=1, total=100.0, usage=None, error=None):
    return {
        "ts": "2026-12-08T00:00:00",
        "status": status,
        "refused": refused,
        "refusal_reason": reason,
        "citations": citations,
        "timings_ms": {"total_ms": total},
        "usage": usage or {},
        "error": error,
    }


def test_rates_are_computed_over_the_right_denominators():
    records = [
        _rec(usage={"provider_calls": 1, "prompt_tokens": 2000, "completion_tokens": 400}),
        _rec(refused=True, reason="unsupported", citations=0),
        _rec(citations=0),
        _rec(status=502, error="generation"),
    ]
    report = summarize(records, price_in=0.17, price_out=0.36)
    assert report["failure_rate"] == 0.25 and report["failures_by_error"] == {"generation": 1}
    assert report["refusal_rate"] == round(1 / 3, 4) and report["refusals_by_reason"] == {"unsupported": 1}
    assert report["citation_coverage"] == 0.5  # 1 of the 2 answered requests cites something
    assert report["estimated_cost"]["usd_per_request_mean"] == round((2000 * 0.17 + 400 * 0.36) / 1e6, 6)
