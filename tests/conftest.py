"""Shared test setup."""

import pytest


@pytest.fixture(autouse=True)
def _request_log_in_tmp(tmp_path, monkeypatch):
    """Route the per-request log to a temp file so tests never touch logs/requests.jsonl."""
    monkeypatch.setenv("REQUEST_LOG_PATH", str(tmp_path / "requests.jsonl"))
