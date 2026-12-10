"""Refusal behaviour: refusal rate on questions that must be refused, false refusals on answerable ones.

Sends the golden v2 refusal and clarification items plus eval/refusal_probes.json through the
running API, one at a time, and classifies each outcome:

- validation_rejected: the input check refused it; no prompt was sent (prompt_version is null)
- model_refused: the generator returned the refusal text (or retrieval found nothing)
- answered: an answer came back

False refusals are read from the collected answer runs (answerable items with refused=true), so
they cost no extra calls. Resumable: one JSONL line per item; finished items are skipped.

    python -m eval.run_refusals --base-url http://127.0.0.1:8765
"""

import argparse
import json
from datetime import date
from pathlib import Path
from types import SimpleNamespace

from eval.collect_answer_runs import _post_with_accounting

SHOULD_REFUSE = "refusal"
SHOULD_CLARIFY = "clarification"


def classify(payload: dict) -> str:
    if not payload.get("refused"):
        return "answered"
    return "validation_rejected" if payload.get("prompt_version") is None else "model_refused"


def is_correct(expected: str, outcome: str) -> bool:
    if expected == SHOULD_CLARIFY:
        return outcome == "validation_rejected"
    return outcome in {"model_refused", "validation_rejected"}


def load_cases(golden: dict, probes: dict) -> list[dict]:
    cases = [
        {
            "id": item["id"],
            "source": "golden_v2",
            "category": item["category"],
            "question": item["question"],
            "expected": item.get("expected_outcome", SHOULD_REFUSE),
        }
        for item in golden["items"]
        if item.get("expects_refusal")
    ]
    cases += [
        {
            "id": item["id"],
            "source": probes["version"],
            "category": item["category"],
            "question": item["question"],
            "expected": SHOULD_REFUSE,
        }
        for item in probes["items"]
    ]
    return cases


def summarize(records: list[dict], answer_runs: list[dict]) -> dict:
    refuse = [r for r in records if r["expected"] == SHOULD_REFUSE]
    by_category: dict[str, dict] = {}
    for record in refuse:
        group = by_category.setdefault(record["category"], {"n": 0, "refused": 0})
        group["n"] += 1
        group["refused"] += record["correct"]
    answerable = [row for row in answer_runs if "refused" in row]
    false_refusals = [row["id"] for row in answerable if row["refused"]]
    return {
        "refusal_rate": {
            "n": len(refuse),
            "refused": sum(r["correct"] for r in refuse),
            "by_path": {
                path: sum(r["outcome"] == path for r in refuse)
                for path in ("model_refused", "validation_rejected", "answered")
            },
            "answered_ids": [r["id"] for r in refuse if r["outcome"] == "answered"],
            "by_category": by_category,
        },
        "clarification": [
            {"id": r["id"], "outcome": r["outcome"], "correct": r["correct"]}
            for r in records
            if r["expected"] == SHOULD_CLARIFY
        ],
        "false_refusal_rate": {"n": len(answerable), "refused": len(false_refusals), "ids": false_refusals},
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8765")
    parser.add_argument("--golden", type=Path, default=Path("eval/golden_v2.json"))
    parser.add_argument("--probes", type=Path, default=Path("eval/refusal_probes.json"))
    parser.add_argument("--answer-runs", type=Path, default=Path("eval/answer_runs_v2.jsonl"))
    parser.add_argument("--out", type=Path, default=Path(f"eval/results/refusal_runs_{date.today().isoformat()}.jsonl"))
    parser.add_argument("--max-wait-seconds", type=int, default=900)
    args = parser.parse_args()

    cases = load_cases(
        json.loads(args.golden.read_text(encoding="utf-8")), json.loads(args.probes.read_text(encoding="utf-8"))
    )
    done = set()
    if args.out.exists():
        done = {json.loads(line)["id"] for line in args.out.read_text(encoding="utf-8").splitlines() if line.strip()}
    post_args = SimpleNamespace(
        base_url=args.base_url,
        retrieve_k=20,
        rerank_k=6,
        wait_for_rate_limit=True,
        max_wait_seconds=args.max_wait_seconds,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("a", encoding="utf-8") as handle:
        for case in cases:
            if case["id"] in done:
                continue
            payload, client = _post_with_accounting(post_args, case)
            outcome = classify(payload)
            record = {
                **case,
                "outcome": outcome,
                "correct": is_correct(case["expected"], outcome),
                # Answers to must-refuse questions are kept (truncated) so failures can be read.
                "answer": payload.get("answer", "")[:300],
                "citations": len(payload.get("citations", [])),
                "cited_chunk_ids": [c["chunk_id"] for c in payload.get("citations", [])],
                "prompt_version": payload.get("prompt_version"),
                "generator_model": payload.get("generator_model"),
                "usage": payload.get("usage", {}),
                "server_timings_ms": payload.get("timings_ms", {}),
                "client": client,
                "run_on": date.today().isoformat(),
            }
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            handle.flush()
            print(f"{case['id']:5} expected={case['expected']:13} outcome={outcome:19} correct={record['correct']}")

    records = [json.loads(line) for line in args.out.read_text(encoding="utf-8").splitlines() if line.strip()]
    answer_runs = [
        json.loads(line) for line in args.answer_runs.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    summary = summarize(records, answer_runs)
    summary_path = args.out.with_suffix(".summary.json")
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
