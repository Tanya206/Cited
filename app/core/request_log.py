"""One JSON line per /answer request: the local, account-free record of what the service did.

Langfuse tracing (observability.py) is optional and needs an account. This log is always
available and is what ``eval/request_report.py`` turns into latency percentiles, refusal,
citation-coverage and failure rates, and what the runbook greps during an incident.

Set REQUEST_LOG_PATH to change the file, or to an empty value to turn the log off. The query
is stored truncated to 200 characters; nothing else from the user is stored.
"""

from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_PATH = "logs/requests.jsonl"
QUERY_CHARS = 200
_lock = threading.Lock()


def log_path() -> Path | None:
    value = os.getenv("REQUEST_LOG_PATH", DEFAULT_PATH)
    return Path(value) if value else None


def log_request(record: dict) -> None:
    """Append ``record`` with a UTC timestamp. Logging must never fail a request."""
    path = log_path()
    if path is None:
        return
    entry = {"ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"), **record}
    if isinstance(entry.get("query"), str):
        entry["query"] = entry["query"][:QUERY_CHARS]
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(entry, ensure_ascii=False)
        with _lock, path.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except OSError:
        return
