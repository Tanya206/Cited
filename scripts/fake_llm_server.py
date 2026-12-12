"""A stand-in OpenAI-compatible chat endpoint for load tests and failure drills. No LLM.

Why: the 1,000-request latency run must not spend the Groq quota (200K tokens/day), and the
incident drill needs a provider that fails on command. Pointing LLM_BASE_URL here keeps
every other part of the request real: the OpenAI client, JSON parsing, citation validation
and the support check all run as in production. Only the model is replaced.

Answer: the first sentence of the first evidence chunk in the prompt, citing that chunk.
Failure modes (FAKE_LLM_MODE): ok (default), 500 (server error), 429 (rate limit with
Retry-After), slow (sleep FAKE_LLM_DELAY_S, default 30 s, before answering).
FAKE_LLM_FAIL_RATE (0-1, default 1) applies the failure mode to that share of requests.

Run: python scripts/fake_llm_server.py --port 9999
Then start the API with LLM_BASE_URL=http://127.0.0.1:9999/v1 and any non-empty LLM_API_KEY.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

EVIDENCE = re.compile(r"\[chunk_id=([^;\]]+);[^\]]*\]\n(.+?)(?:\n\n---\n\n|\Z)", re.DOTALL)
FIRST_SENTENCE = re.compile(r"^(.{20,400}?[.!?])(?:\s|$)", re.DOTALL)


def answer_for(prompt: str) -> dict:
    evidence = prompt.split("Evidence:", 1)[-1]
    match = EVIDENCE.search(evidence)
    if not match:
        return {
            "answer": "I don't have enough evidence in the indexed papers to answer that reliably.",
            "citation_chunk_ids": [],
        }
    chunk_id, text = match.group(1).strip(), " ".join(match.group(2).split())
    sentence = FIRST_SENTENCE.match(text)
    return {"answer": sentence.group(1) if sentence else text[:300], "citation_chunk_ids": [chunk_id]}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_args):  # quiet: thousands of requests
        return

    def _send(self, status: int, body: dict, headers: dict | None = None) -> None:
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):  # noqa: N802 (http.server naming)
        request = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        mode = os.getenv("FAKE_LLM_MODE", "ok")
        failing = mode != "ok" and random.random() < float(os.getenv("FAKE_LLM_FAIL_RATE", "1"))
        if failing and mode == "500":
            return self._send(500, {"error": {"message": "fake provider: internal error"}})
        if failing and mode == "429":
            return self._send(
                429, {"error": {"message": "fake provider: rate limit, try again in 7s"}}, {"Retry-After": "7"}
            )
        if failing and mode == "slow":
            time.sleep(float(os.getenv("FAKE_LLM_DELAY_S", "30")))
        prompt = request["messages"][-1]["content"]
        content = json.dumps(answer_for(prompt))
        prompt_tokens = len(prompt) // 4  # rough; the real token counts come from Groq runs
        self._send(
            200,
            {
                "id": "fake",
                "object": "chat.completion",
                "created": int(time.time()),
                "model": request.get("model"),
                "choices": [
                    {"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": content}}
                ],
                "usage": {
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": len(content) // 4,
                    "total_tokens": prompt_tokens + len(content) // 4,
                },
            },
        )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=9999)
    args = parser.parse_args()
    print(f"fake LLM on http://127.0.0.1:{args.port}/v1 mode={os.getenv('FAKE_LLM_MODE', 'ok')}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
