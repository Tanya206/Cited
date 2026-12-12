"""Summary of a Ragas results file (no LLM calls).

    python -m eval.ragas_report --results eval/results/ragas_full_nemotron-3-ultra_2026-11-24.jsonl

For each metric: n, mean with a seeded bootstrap 95% CI, median, minimum and the share of
perfect scores. Breakdowns: by golden category (only categories with n > 3), by who wrote the
question (owner-written items from v1 versus items Claude Code added in v2, and the added items
the owner reviewed), and answer relevancy on numeric questions separately (gap S14: the metric
regenerates a question from a bare number, which scores low even for a correct answer).

Items the generator refused have no answer to score, so they are listed and excluded. That makes
the scores conditional on the system answering.
"""

import argparse
import json
import random
from collections import defaultdict
from pathlib import Path
from statistics import mean, median

METRIC_ORDER = ("faithfulness", "llm_context_precision_without_reference", "answer_relevancy", "context_recall")
NUMERIC_CATEGORIES = {"numeric", "numeric_table", "numeric_table_text"}
MIN_GROUP_N = 4  # do not quote a group with n <= 3
BOOTSTRAP_SAMPLES = 10_000
SEED = 20261124


def bootstrap_ci(values: list[float], samples: int = BOOTSTRAP_SAMPLES, seed: int = SEED) -> list[float]:
    rng = random.Random(seed)
    means = sorted(mean(rng.choices(values, k=len(values))) for _ in range(samples))
    return [round(means[int(0.025 * samples)], 3), round(means[int(0.975 * samples) - 1], 3)]


def describe(values: list[float]) -> dict:
    return {
        "n": len(values),
        "mean": round(mean(values), 3),
        "ci95": bootstrap_ci(values),
        "median": round(median(values), 3),
        "min": round(min(values), 3),
        "share_perfect": round(sum(v >= 0.999 for v in values) / len(values), 3),
    }


def author_group(item: dict) -> str:
    provenance = item.get("provenance") or {}
    if provenance.get("authored_by", "owner") == "owner":
        return "owner_written"
    return "added_owner_reviewed" if provenance.get("reviewed_by_owner") else "added_not_reviewed"


def build_report(records: list[dict], golden: dict, answer_runs: list[dict]) -> dict:
    items = {item["id"]: item for item in golden["items"]}
    scores: dict[str, dict[str, float]] = defaultdict(dict)
    for record in records:
        scores[record["metric"]][record["id"]] = record["score"]

    report = {
        "judges": sorted({r["judge_model"] for r in records}),
        "prompt_versions": sorted({r["prompt_version"] for r in records}),
        "generator_models": sorted({r["generator_model"] for r in records}),
        "embedding_model": sorted({r["embedding_model"] for r in records if r["embedding_model"]}),
        "dataset_sha256": sorted({r["dataset_sha256"] for r in records}),
        "scored_on": sorted({r["scored_on"] for r in records}),
        "refused_not_scored": [row["id"] for row in answer_runs if row.get("refused")],
        "metrics": {},
    }
    for metric in METRIC_ORDER:
        by_id = scores.get(metric, {})
        if not by_id:
            continue
        groups: dict[str, dict[str, list[float]]] = {"category": defaultdict(list), "author": defaultdict(list)}
        for item_id, score in by_id.items():
            groups["category"][items[item_id]["category"]].append(score)
            groups["author"][author_group(items[item_id])].append(score)
        entry = {"overall": describe(list(by_id.values()))}
        for name, grouped in groups.items():
            entry[f"by_{name}"] = {
                key: describe(values) for key, values in sorted(grouped.items()) if len(values) >= MIN_GROUP_N
            }
            entry[f"by_{name}_too_small"] = {
                key: len(values) for key, values in sorted(grouped.items()) if len(values) < MIN_GROUP_N
            }
        if metric == "answer_relevancy":
            numeric = [s for i, s in by_id.items() if items[i]["category"] in NUMERIC_CATEGORIES]
            other = [s for i, s in by_id.items() if items[i]["category"] not in NUMERIC_CATEGORIES]
            entry["numeric_vs_other"] = {"numeric": describe(numeric), "other": describe(other)}
        entry["lowest"] = sorted(([i, round(s, 3)] for i, s in by_id.items()), key=lambda pair: pair[1])[:5]
        report["metrics"][metric] = entry

    calls = [r["judge_calls"] for r in records]
    report["judge_cost"] = {
        "records": len(records),
        "calls": sum(calls),
        "prompt_tokens": sum(r["judge_prompt_tokens"] for r in records),
        "completion_tokens": sum(r["judge_completion_tokens"] for r in records),
        "note": "records carried over from the pilot count their pilot calls",
    }
    report["caveats"] = [
        "Golden set written by the author and by Claude Code; scored by an LLM judge. Not an accuracy claim.",
        f"Scores are conditional on the system answering: {len(report['refused_not_scored'])} refused "
        "answerable items have no score.",
        "One judge, one run; LLM judges vary between runs and models (second-judge agreement check pending).",
        "Context recall depends on golden reference quality (see eval/GOLDEN_REVIEW.md).",
    ]
    return report


def to_markdown(report: dict, source: str) -> str:
    lines = [
        f"# Ragas results ({', '.join(report['scored_on'])})",
        "",
        f"Source: `{source}`. Judge: {', '.join(report['judges'])}. Generator: "
        f"{', '.join(report['generator_models'])}, prompt {', '.join(report['prompt_versions'])}. "
        f"Answer-relevancy embeddings: {', '.join(report['embedding_model'])}.",
        "",
        "| metric | n | mean | 95% CI (bootstrap) | median | min | share = 1.0 |",
        "|---|---|---|---|---|---|---|",
    ]
    for metric, entry in report["metrics"].items():
        o = entry["overall"]
        lines.append(
            f"| {metric} | {o['n']} | {o['mean']} | {o['ci95'][0]} to {o['ci95'][1]} | "
            f"{o['median']} | {o['min']} | {o['share_perfect']} |"
        )
    for group in ("by_author", "by_category"):
        lines += [
            "",
            f"## {group.replace('_', ' ')} (mean, n)",
            "",
            "| group | " + " | ".join(report["metrics"]) + " |",
            "|---|" + "---|" * len(report["metrics"]),
        ]
        keys = sorted({k for e in report["metrics"].values() for k in e[group]})
        for key in keys:
            cells = [
                f"{e[group][key]['mean']} (n={e[group][key]['n']})" if key in e[group] else "n<=3"
                for e in report["metrics"].values()
            ]
            lines.append(f"| {key} | " + " | ".join(cells) + " |")
        small = {k: v for e in report["metrics"].values() for k, v in e[f"{group}_too_small"].items()}
        if small:
            lines.append(f"\nNot quoted (n <= 3): {', '.join(f'{k} (n={v})' for k, v in small.items())}.")
    if "answer_relevancy" in report["metrics"]:
        nv = report["metrics"]["answer_relevancy"]["numeric_vs_other"]
        lines += [
            "",
            "## Answer relevancy: numeric questions apart (gap S14)",
            "",
            f"- numeric: mean {nv['numeric']['mean']} (n={nv['numeric']['n']})",
            f"- other: mean {nv['other']['mean']} (n={nv['other']['n']})",
        ]
    lines += ["", "## Lowest scores", ""]
    for metric, entry in report["metrics"].items():
        lines.append(f"- {metric}: " + ", ".join(f"{i} {s}" for i, s in entry["lowest"]))
    cost = report["judge_cost"]
    lines += [
        "",
        f"Judge usage: {cost['calls']} calls, {cost['prompt_tokens']} prompt + "
        f"{cost['completion_tokens']} completion tokens over {cost['records']} records "
        f"({cost['note']}).",
        "",
        f"Refused, not scored: {', '.join(report['refused_not_scored'])}.",
        "",
        "## Caveats",
        "",
    ]
    lines += [f"- {c}" for c in report["caveats"]]
    return "\n".join(lines) + "\n"


def _read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--golden", type=Path, default=Path("eval/golden_v2.json"))
    parser.add_argument("--answer-runs", type=Path, default=Path("eval/answer_runs_v2.jsonl"))
    args = parser.parse_args()
    report = build_report(
        _read_jsonl(args.results), json.loads(args.golden.read_text(encoding="utf-8")), _read_jsonl(args.answer_runs)
    )
    report["source"] = args.results.as_posix()
    args.results.with_suffix(".summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    markdown = to_markdown(report, args.results.as_posix())
    args.results.with_suffix(".summary.md").write_text(markdown, encoding="utf-8")
    print(markdown)


if __name__ == "__main__":
    main()
