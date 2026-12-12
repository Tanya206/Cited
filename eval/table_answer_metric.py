"""Answer-level table metric for workstream 5F (gap S9): did the answer get the numbers right?

Retrieval cannot show a Docling gain on tables (hybrid@6 page hit is already 26/26 on v2), so
the 5F decision rule (owner-approved 2026-12-08) is on answers. For the 29 golden v2 table
items (numeric_table, numeric_table_text, table_refusal):
- answerable item: correct if the answer is not a refusal and contains every
  ``required_numbers`` value (compared as numbers: 2,400 = 2400, 98.50 = 98.5, 84.30% = 84.3);
- table_refusal item: correct if the answer is a refusal.

Usage: python -m eval.table_answer_metric --answers eval/answer_runs_v2.jsonl [--answers other.jsonl]
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

TABLE_CATEGORIES = ("numeric_table", "numeric_table_text", "table_refusal")
_NUMBER = re.compile(r"\d+(?:\.\d+)?")


def numbers_in(text: str) -> set[float]:
    folded = re.sub(r"(?<=\d)[,   ](?=\d{3}\b)", "", text)
    return {float(value) for value in _NUMBER.findall(folded)}


def required_value(raw: str) -> float:
    return float(raw.replace(",", "").replace("%", "").strip())


def _refused(run: dict) -> bool:
    """Answer runs carry ``refused``; refusal-run records (eval/run_refusals.py) carry ``outcome``."""
    if "refused" in run:
        return bool(run["refused"])
    return run.get("outcome") in {"model_refused", "validation_rejected"}


def score_item(item: dict, run: dict | None) -> dict:
    if run is None:
        return {"id": item["id"], "category": item["category"], "correct": False, "reason": "no answer run"}
    if item.get("expects_refusal"):
        ok = _refused(run)
        return {
            "id": item["id"],
            "category": item["category"],
            "correct": ok,
            "reason": "refused" if ok else "answered a must-refuse question",
        }
    if _refused(run):
        return {"id": item["id"], "category": item["category"], "correct": False, "reason": "false refusal"}
    found = numbers_in(run["response"])
    missing = [raw for raw in item["required_numbers"] if required_value(raw) not in found]
    return {
        "id": item["id"],
        "category": item["category"],
        "correct": not missing,
        "reason": "all required numbers present" if not missing else f"missing {missing}",
    }


def score(golden: dict, runs: list[dict]) -> dict:
    by_id = {run["id"]: run for run in runs}
    items = [item for item in golden["items"] if item["category"] in TABLE_CATEGORIES]
    rows = [score_item(item, by_id.get(item["id"])) for item in items]
    per_category = {}
    for category in TABLE_CATEGORIES:
        members = [row for row in rows if row["category"] == category]
        per_category[category] = {"correct": sum(r["correct"] for r in members), "n": len(members)}
    return {"correct": sum(r["correct"] for r in rows), "n": len(rows), "by_category": per_category, "items": rows}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--golden", type=Path, default=Path("eval/golden_v2.json"))
    parser.add_argument(
        "--answers",
        type=Path,
        action="append",
        required=True,
        help="answer runs JSONL; later files override earlier ones per item",
    )
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    golden = json.loads(args.golden.read_text(encoding="utf-8"))
    runs = {}
    for path in args.answers:
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                run = json.loads(line)
                runs[run["id"]] = run
    report = score(golden, list(runs.values()))
    report["answers"] = [str(path) for path in args.answers]
    if args.out:
        args.out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"table answers correct: {report['correct']}/{report['n']}  {report['by_category']}")
    for row in report["items"]:
        if not row["correct"]:
            print(f"  {row['id']:5} {row['category']:20} {row['reason']}")


if __name__ == "__main__":
    main()
