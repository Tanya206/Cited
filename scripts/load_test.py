"""Send a fixed number of /answer requests and record client-side latency and status.

Questions cycle through golden v2 and the refusal probes in a seeded shuffle, so two runs
with the same arguments send the same sequence. Server-side stage timings land in the
API's request log (REQUEST_LOG_PATH); summarise both with eval/request_report.py.

Usage: python scripts/load_test.py --requests 1000 --concurrency 4 --out eval/results/load_....jsonl
"""

from __future__ import annotations

import argparse
import json
import platform
import random
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def questions(golden: Path, probes: Path, seed: int) -> list[str]:
    pool = [item["question"] for item in json.loads(golden.read_text(encoding="utf-8"))["items"]]
    pool += [item["question"] for item in json.loads(probes.read_text(encoding="utf-8"))["items"]]
    random.Random(seed).shuffle(pool)
    return pool


def send(base_url: str, query: str, timeout: float) -> dict:
    started = time.perf_counter()
    request = urllib.request.Request(
        f"{base_url}/answer", data=json.dumps({"query": query}).encode(), headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status, body = response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        status, body = error.code, {}
    except (urllib.error.URLError, TimeoutError) as error:
        status, body = 0, {"client_error": type(error).__name__}
    return {
        "status": status,
        "client_ms": round((time.perf_counter() - started) * 1000, 1),
        "refused": body.get("refused"),
        "refusal_reason": body.get("refusal_reason"),
        "citations": len(body.get("citations", [])),
        "server_ms": body.get("timings_ms", {}).get("total_ms"),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8765")
    parser.add_argument("--requests", type=int, default=1000)
    parser.add_argument("--concurrency", type=int, default=1)
    parser.add_argument("--timeout", type=float, default=120)
    parser.add_argument("--seed", type=int, default=20261208)
    parser.add_argument("--golden", type=Path, default=Path("eval/golden_v2.json"))
    parser.add_argument("--probes", type=Path, default=Path("eval/refusal_probes.json"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    pool = questions(args.golden, args.probes, args.seed)
    sequence = [pool[i % len(pool)] for i in range(args.requests)]
    meta = {
        "requests": args.requests,
        "concurrency": args.concurrency,
        "seed": args.seed,
        "distinct_questions": len(pool),
        "platform": platform.platform(),
        "processor": platform.processor(),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    with args.out.open("w", encoding="utf-8") as handle, ThreadPoolExecutor(args.concurrency) as pool_exec:
        handle.write(json.dumps({"meta": meta}) + "\n")
        for index, result in enumerate(pool_exec.map(lambda q: send(args.base_url, q, args.timeout), sequence)):
            handle.write(json.dumps({"i": index, **result}) + "\n")
            if (index + 1) % 100 == 0:
                print(f"{index + 1}/{args.requests} done, {time.perf_counter() - started:.0f}s", flush=True)
    print(f"wall time {time.perf_counter() - started:.1f}s -> {args.out}")


if __name__ == "__main__":
    main()
