"""Latency and token report from collected answer runs (no model or LLM calls).

    python -m eval.latency_report --hardware "AMD Ryzen 7 7735U, 16 GB RAM, no GPU"

Uses server-side stage timings (one provider attempt per call, so rate-limit waits are not
inside them) and reports client-side waits and retries separately. Percentiles use the
nearest-rank method. p99 is reported only when n >= 1000; below that it would be close to the
single slowest request.
"""

import argparse
import json
import math
from datetime import date
from pathlib import Path
from statistics import mean

STAGES = ("validate_ms", "retrieve_ms", "rerank_ms", "generate_ms", "total_ms")
P99_MIN_N = 1000


def percentile(values: list[float], q: float) -> float:
    """Nearest-rank percentile: the smallest value with at least q% of values at or below it."""
    if not values:
        raise ValueError("no values")
    ordered = sorted(values)
    rank = max(1, math.ceil(q / 100 * len(ordered)))
    return ordered[rank - 1]


def summarize(values: list[float]) -> dict:
    summary = {
        "n": len(values),
        "mean": round(mean(values), 1),
        "p50": percentile(values, 50),
        "p95": percentile(values, 95),
        "max": max(values),
    }
    if len(values) >= P99_MIN_N:
        summary["p99"] = percentile(values, 99)
    return summary


def build_report(rows: list[dict], hardware: str) -> dict:
    timed = [row for row in rows if row.get("server_timings_ms")]
    untimed = [row["id"] for row in rows if not row.get("server_timings_ms")]
    stages = {
        stage: summarize([row["server_timings_ms"][stage] for row in timed if stage in row["server_timings_ms"]])
        for stage in STAGES
        if any(stage in row["server_timings_ms"] for row in timed)
    }
    usage_rows = [row["generator_usage"] for row in timed if row.get("generator_usage")]
    tokens = (
        {
            field: summarize([float(usage.get(field, 0)) for usage in usage_rows])
            for field in ("prompt_tokens", "completion_tokens", "reasoning_tokens", "total_tokens", "provider_calls")
        }
        if usage_rows
        else {}
    )
    clients = [row["client"] for row in timed if row.get("client")]
    waits = {
        "requests": len(clients),
        "rate_limit_waits": sum(c["rate_limit_waits"] for c in clients),
        "rate_limit_wait_s": round(sum(c["rate_limit_wait_s"] for c in clients), 1),
        "error_retries": sum(c["error_retries"] for c in clients),
        "error_backoff_s": round(sum(c["error_backoff_s"] for c in clients), 1),
        "failed_attempts_s": round(sum(c["failed_attempts_s"] for c in clients), 1),
    }
    profiles = {json.dumps(row.get("load", {}), sort_keys=True) for row in timed}
    return {
        "date": date.today().isoformat(),
        "n_timed": len(timed),
        "excluded_without_timings": untimed,
        "generator_models": sorted({row.get("generator_model") for row in timed}),
        "prompt_versions": sorted({row.get("prompt_version") for row in timed}),
        "hardware": hardware,
        "load_profiles": [json.loads(p) for p in profiles],
        "stages_ms": stages,
        "tokens_per_request": tokens,
        "client_waits_and_retries": waits,
        "caveat": (
            f"Measured on a sequential load of {len(timed)} requests (one at a time, local single-process "
            f"server) on {hardware}. Server-side stage timings exclude rate-limit waits and retries, which "
            "are reported separately. Generate latency includes network time to the provider and its queue. "
            f"p99 is not reported below n={P99_MIN_N}. This is not a concurrency or throughput test."
        ),
    }


def to_markdown(report: dict) -> str:
    lines = [
        f"# Latency and tokens per request ({report['date']})",
        "",
        f"**Caveat.** {report['caveat']}",
        "",
        f"Generator: {', '.join(report['generator_models'])}; prompt: {', '.join(report['prompt_versions'])}.",
        "",
    ]
    if report["excluded_without_timings"]:
        lines += [f"Excluded (collected before timing existed): {', '.join(report['excluded_without_timings'])}.", ""]
    lines += [
        "## Server-side stage latency (ms, nearest-rank percentiles)",
        "",
        "| Stage | n | mean | p50 | p95 | max |",
        "|---|---|---|---|---|---|",
    ]
    for stage, s in report["stages_ms"].items():
        lines.append(f"| {stage} | {s['n']} | {s['mean']} | {s['p50']} | {s['p95']} | {s['max']} |")
    if report["tokens_per_request"]:
        lines += [
            "",
            "## Generator tokens per request (provider-reported)",
            "",
            "| Field | mean | p50 | p95 | max |",
            "|---|---|---|---|---|",
        ]
        for field, s in report["tokens_per_request"].items():
            lines.append(f"| {field} | {s['mean']} | {s['p50']} | {s['p95']} | {s['max']} |")
    w = report["client_waits_and_retries"]
    lines += [
        "",
        "## Client-side waits and retries (not in the latencies above)",
        "",
        f"- Rate-limit waits: {w['rate_limit_waits']} ({w['rate_limit_wait_s']} s in total)",
        f"- Error retries: {w['error_retries']} ({w['error_backoff_s']} s of backoff)",
        f"- Time spent on failed attempts: {w['failed_attempts_s']} s",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=Path("eval/answer_runs_v2.jsonl"))
    parser.add_argument("--out-dir", type=Path, default=Path("eval/results"))
    parser.add_argument("--hardware", required=True, help="CPU, RAM and GPU of the machine that served the requests")
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.input.read_text(encoding="utf-8").splitlines() if line.strip()]
    report = build_report(rows, args.hardware)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"latency_generation_{report['date']}"
    (args.out_dir / f"{stem}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    markdown = to_markdown(report)
    (args.out_dir / f"{stem}.md").write_text(markdown, encoding="utf-8")
    print(markdown)


if __name__ == "__main__":
    main()
