import requests

from eval.collect_answer_runs import _rate_limit_wait_seconds, _single_line


def _response(body: str) -> requests.Response:
    response = requests.Response()
    response.status_code = 502
    response._content = body.encode("utf-8")
    return response


def test_rate_limit_delay_is_parsed() -> None:
    response = _response(
        "rate_limit_exceeded: Please try again in 2m31.632s."
    )

    # 151.632 s rounds up: waiting less than the provider asked for just earns another 429.
    assert _rate_limit_wait_seconds(response) == 152


def test_non_rate_limit_response_returns_none() -> None:
    assert _rate_limit_wait_seconds(_response("upstream failed")) is None


def test_jsonl_records_normalize_nested_line_breaks() -> None:
    value = {"contexts": ["first line\nsecond line"]}

    assert _single_line(value) == {"contexts": ["first line second line"]}


def test_milliseconds_are_not_read_as_minutes() -> None:
    # Real Groq tokens-per-minute message seen in the 2026-11-19 pilot.
    body = "rate_limit_exceeded: ... on tokens per minute (TPM): Limit 8000. Please try again in 60ms."
    assert _rate_limit_wait_seconds(_response(body)) == 1


def test_seconds_hours_and_retry_after_header() -> None:
    assert _rate_limit_wait_seconds(_response("Rate limit reached. Please try again in 7.5s.")) == 8
    assert _rate_limit_wait_seconds(_response("rate_limit_exceeded: try again in 1h2m3s")) == 3723
    response = _response("rate_limit_exceeded: try again in 60ms")
    response.headers["Retry-After"] = "12"
    assert _rate_limit_wait_seconds(response) == 12


# --- Request accounting: waits and retries are recorded, never hidden ----------------------

from types import SimpleNamespace  # noqa: E402

import pytest  # noqa: E402

import eval.collect_answer_runs as collector  # noqa: E402


def _http(status, body="{}", headers=None):
    response = requests.Response()
    response.status_code = status
    response._content = body.encode("utf-8")
    response.headers.update(headers or {})
    return response


def _run(monkeypatch, responses, wait=True, max_wait=900):
    queue = list(responses)
    slept = []
    monkeypatch.setattr(collector.requests, "post", lambda *a, **k: queue.pop(0))
    monkeypatch.setattr(collector.time, "sleep", slept.append)
    args = SimpleNamespace(base_url="http://x", retrieve_k=20, rerank_k=6,
                           wait_for_rate_limit=wait, max_wait_seconds=max_wait)
    payload, client = collector._post_with_accounting(args, {"id": "G1", "question": "q?"})
    return payload, client, slept


def test_rate_limit_wait_is_recorded_separately(monkeypatch):
    limited = _http(503, '{"detail": "rate_limit_exceeded: try again in 7.5s"}')
    payload, client, slept = _run(monkeypatch, [limited, _http(200, '{"answer": "A"}')])
    assert payload == {"answer": "A"}
    assert slept == [8]
    assert client["attempts"] == 2 and client["rate_limit_waits"] == 1 and client["rate_limit_wait_s"] == 8
    assert client["error_retries"] == 0 and "successful_request_ms" in client


def test_transient_errors_back_off_and_are_counted(monkeypatch):
    _, client, slept = _run(monkeypatch, [_http(502), _http(503), _http(200, "{}")])
    assert slept == [1, 2]
    assert client["error_retries"] == 2 and client["error_backoff_s"] == 3


def test_daily_cap_stops_instead_of_waiting_hours(monkeypatch):
    capped = _http(503, '{"detail": "rate_limit_exceeded: try again in 2h13m"}')
    with pytest.raises(RuntimeError, match="daily token cap"):
        _run(monkeypatch, [capped])


def test_client_error_is_not_retried(monkeypatch):
    with pytest.raises(RuntimeError, match="failed"):
        _run(monkeypatch, [_http(422, '{"detail": "bad query"}')])
