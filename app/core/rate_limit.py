"""Per-client rate limit and a daily cap for the public demo (workstream 5G).

Why: the answer generator runs on a free tier (Groq, 200K tokens per day for gpt-oss-20b,
docs/research/llm-providers.md), about 2,600 tokens per answer (eval/answer_runs_v2.jsonl,
measured). Without a cap, one visitor running a loop could use the whole day's quota in minutes
and the demo would return errors to everyone else.

Two limits, both off unless set (so local runs and evaluation are unaffected):
- RATE_LIMIT_PER_MINUTE: answers per client IP in any rolling 60 seconds.
- DAILY_ANSWER_CAP: answers for all clients together per UTC day.

The client is the IP that connects to the API. In the demo only the Streamlit UI is public and
it calls the API from its own server, so every visitor shares one IP: the per-minute limit then
works as a global throttle, not a per-visitor one. That still protects the quota (the daily cap is
the real guard); per-visitor limits would need the UI to forward the visitor's address.

The limiter is checked before retrieval, so a rejected request costs no CPU and no tokens. It
lives in process memory: correct for the single uvicorn worker the demo runs. More workers or
instances would each count separately and would need a shared store (for example Redis).
"""

import os
import threading
import time
from collections import deque
from datetime import UTC, datetime, timedelta


class RateLimiter:
    def __init__(self, per_minute: int, daily_cap: int, clock=time.time) -> None:
        self.per_minute = per_minute
        self.daily_cap = daily_cap
        self.clock = clock
        self._recent: dict[str, deque[float]] = {}
        self._day = ""
        self._today_count = 0
        self._lock = threading.Lock()

    @classmethod
    def from_env(cls) -> RateLimiter:
        return cls(
            per_minute=int(os.getenv("RATE_LIMIT_PER_MINUTE", "0")),
            daily_cap=int(os.getenv("DAILY_ANSWER_CAP", "0")),
        )

    def check(self, client: str) -> tuple[bool, int, str]:
        """Record one request. Returns (allowed, retry_after_seconds, reason)."""
        now = self.clock()
        with self._lock:
            day = datetime.fromtimestamp(now, UTC).strftime("%Y-%m-%d")
            if day != self._day:
                self._day, self._today_count = day, 0
            if self.daily_cap and self._today_count >= self.daily_cap:
                midnight = datetime.fromtimestamp(now, UTC).replace(hour=0, minute=0, second=0, microsecond=0)
                wait = int((midnight + timedelta(days=1)).timestamp() - now) + 1
                return False, wait, "daily_cap"
            if self.per_minute:
                window = self._recent.setdefault(client, deque())
                while window and window[0] <= now - 60:
                    window.popleft()
                if len(window) >= self.per_minute:
                    return False, int(window[0] + 60 - now) + 1, "per_minute"
                window.append(now)
            self._today_count += 1
            return True, 0, ""
