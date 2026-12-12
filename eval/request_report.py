"""Service metrics from the API request log (REQUEST_LOG_PATH, one JSON line per request).

Reports, with n for each: latency p50/p95/p99 per stage and end to end; failure rate (HTTP
5xx, split by error type); refusal rate by reason; citation coverage (answered requests with
at least one citation); tokens per request; and an ESTIMATED cost per request from tokens
times a price you pass in (the price and its source date are recorded; free-tier usage
costs nothing, so this is what the same traffic would cost on the paid tier).

Usage:
  python -m eval.request_report --log logs/requests.jsonl
  python -m eval.request_report --log ... --since 2026-12-08T10:00 \
      --price-in 0.075 --price-out 0.30 --price-source "groq.com/pricing, read 2026-12-08"
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

STAGES = ("validate_ms", "retrieve_ms", "rerank_ms", "generate_ms", "support_ms", "total_ms")


def percentile(values: list[float], q: float) -> float | None:
    """Nearest-rank percentile: the smallest value with at least q% of values at or below it."""
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, -(-len(ordered) * q // 100))  # ceil(n * q / 100)
    return ordered[int(rank) - 1]


def summarize(records: list[dict], price_in: float | None = None, price_out: float | None = None) -> dict:
    n = len(records)
    statuses = Counter(record.get("status") for record in records)
    failures = [record for record in records if (record.get("status") or 0) >= 500]
    ok = [record for record in records if record.get("status") == 200]
    answered = [record for record in ok if not record.get("refused")]
    latency = {}
    for stage in STAGES:
        values = [record["timings_ms"][stage] for record in ok if stage in record.get("timings_ms", {})]
        latency[stage] = {
            "n": len(values),
            "p50": percentile(values, 50),
            "p95": percentile(values, 95),
            "p99": percentile(values, 99),
            "max": max(values) if values else None,
        }
    calls = [record["usage"] for record in ok if record.get("usage", {}).get("provider_calls")]
    tokens = {
        "n_requests_with_provider_calls": len(calls),
        "prompt_mean": round(sum(u.get("prompt_tokens", 0) for u in calls) / len(calls), 1) if calls else None,
        "completion_mean": round(sum(u.get("completion_tokens", 0) for u in calls) / len(calls), 1) if calls else None,
    }
    cost = None
    if price_in is not None and price_out is not None and calls:
        per_request = [
            (u.get("prompt_tokens", 0) * price_in + u.get("completion_tokens", 0) * price_out) / 1e6 for u in calls
        ]
        cost = {
            "usd_per_request_mean": round(sum(per_request) / len(per_request), 6),
            "usd_per_1000_requests": round(1000 * sum(per_request) / len(per_request), 4),
            "price_in_usd_per_million": price_in,
            "price_out_usd_per_million": price_out,
        }
    return {
        "n_requests": n,
        "status_counts": dict(sorted(statuses.items(), key=lambda kv: str(kv[0]))),
        "failure_rate": round(len(failures) / n, 4) if n else None,
        "failures_by_error": dict(Counter(record.get("error") for record in failures)),
        "refusal_rate": round(sum(bool(r.get("refused")) for r in ok) / len(ok), 4) if ok else None,
        "refusals_by_reason": dict(Counter(r.get("refusal_reason") for r in ok if r.get("refused"))),
        "citation_coverage": round(sum((r.get("citations") or 0) > 0 for r in answered) / len(answered), 4)
        if answered
        else None,
        "n_answered": len(answered),
        "latency_ms": latency,
        "tokens": tokens,
        "estimated_cost": cost,
        "generator_models": dict(Counter(r.get("generator_model") for r in ok)),
        "prompt_versions": dict(Counter(r.get("prompt_version") for r in ok)),
    }


def load(path: Path, since: str | None = None, until: str | None = None) -> list[dict]:
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [r for r in records if (not since or r["ts"] >= since) and (not until or r["ts"] < until)]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", type=Path, default=Path("logs/requests.jsonl"))
    parser.add_argument("--since", help="ISO timestamp (UTC), inclusive")
    parser.add_argument("--until", help="ISO timestamp (UTC), exclusive")
    parser.add_argument("--price-in", type=float, help="USD per million input tokens")
    parser.add_argument("--price-out", type=float, help="USD per million output tokens")
    parser.add_argument("--price-source", default=None)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    report = summarize(load(args.log, args.since, args.until), args.price_in, args.price_out)
    report["source"] = {
        "log": str(args.log),
        "since": args.since,
        "until": args.until,
        "price_source": args.price_source,
    }
    text = json.dumps(report, indent=2)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
