"""Compare the two citation-support scorers (gap S20) before wiring one into the API.

Data, all already collected (no LLM calls):
- 80 answered golden v2 items (eval/answer_runs_v2.jsonl). These records do not store which
  chunks were cited, so the premise is all 6 reranked contexts. Cited chunks are a subset of
  those, so this is a LOWER bound on how often a cited-only check would flag a good answer.
- Their Ragas faithfulness (nemotron judge) as the reference label.
- Must-refuse probes that were answered, with the chunks they actually cited
  (eval/results/s20_probe_answers_2026-12-08.jsonl).

Usage: python -m eval.support_eval
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import date
from pathlib import Path

from app.core.support import NLI_MODEL_NAME, NliSupport, lexical_support

THRESHOLDS = (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)


def faithfulness_by_id(paths: list[Path]) -> dict[str, float]:
    """Later files override earlier ones (a re-scored item replaces its old score)."""
    scores: dict[str, float] = {}
    for path in paths:
        for line in path.read_text(encoding="utf-8").splitlines():
            record = json.loads(line)
            if record["metric"] == "faithfulness":
                scores[record["id"]] = record["score"]
    return scores


def group_of(faithfulness: float | None) -> str:
    if faithfulness is None:
        return "unscored"
    if faithfulness >= 0.999:
        return "faithfulness_1"
    if faithfulness <= 0.5:
        return "faithfulness_le_0.5"
    return "faithfulness_mid"


def sweep(rows: list[dict], scorer: str) -> list[dict]:
    """For each threshold: how many answers in each group the scorer would flag."""
    groups = sorted({row["group"] for row in rows})
    table = []
    for threshold in THRESHOLDS:
        entry = {"threshold": threshold}
        for group in groups:
            members = [row for row in rows if row["group"] == group]
            flagged = [row["id"] for row in members if row[scorer] < threshold]
            entry[group] = {"flagged": len(flagged), "n": len(members), "ids": flagged}
        table.append(entry)
    return table


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--answers", type=Path, default=Path("eval/answer_runs_v2.jsonl"))
    parser.add_argument(
        "--ragas",
        type=Path,
        nargs="+",
        default=[
            Path("eval/results/ragas_full_nemotron-3-ultra_2026-11-24.jsonl"),
            Path("eval/results/ragas_g63_rescore_2026-12-08.jsonl"),
        ],
    )
    parser.add_argument("--probes", type=Path, default=Path("eval/results/s20_probe_answers_2026-12-08.jsonl"))
    parser.add_argument("--chunks", type=Path, default=Path("data/chunks.jsonl"))
    parser.add_argument("--out", type=Path, default=Path(f"eval/results/support_eval_{date.today().isoformat()}.json"))
    parser.add_argument("--no-nli", action="store_true", help="lexical scorer only (NLI was rejected)")
    args = parser.parse_args()

    faithfulness = faithfulness_by_id([path for path in args.ragas if path.exists()])
    chunk_text = {}
    for line in args.chunks.read_text(encoding="utf-8").splitlines():
        chunk = json.loads(line)
        chunk_text[chunk["chunk_id"]] = chunk["text"]

    cases = []
    for line in args.answers.read_text(encoding="utf-8").splitlines():
        run = json.loads(line)
        if run.get("refused"):
            continue
        cases.append(
            {
                "id": run["id"],
                "answer": run["response"],
                "premises": run["retrieved_contexts"],
                "premise_source": "all 6 reranked contexts",
                "group": group_of(faithfulness.get(run["id"])),
            }
        )
    for line in args.probes.read_text(encoding="utf-8").splitlines():
        probe = json.loads(line)
        if probe["refused"]:
            continue
        cases.append(
            {
                "id": probe["id"],
                "answer": probe["answer"],
                "premises": [chunk_text[cid] for cid in probe["cited_chunk_ids"]],
                "premise_source": "cited chunks",
                "group": f"probe_{probe['id']}",
            }
        )

    nli = None if args.no_nli else NliSupport()
    rows, nli_seconds = [], []
    for case in cases:
        lexical = lexical_support(case["answer"], case["premises"])
        started = time.perf_counter()
        entail = nli.score(case["answer"], case["premises"]) if nli else {"score": float("nan"), "sentences": []}
        nli_seconds.append(time.perf_counter() - started)
        rows.append(
            {
                "id": case["id"],
                "group": case["group"],
                "premise_source": case["premise_source"],
                "faithfulness": faithfulness.get(case["id"]),
                "lexical": lexical["score"],
                "nli": entail["score"],
                "lexical_sentences": lexical["sentences"],
                "nli_sentences": entail["sentences"],
            }
        )

    ordered = sorted(nli_seconds)
    report = {
        "run_on": date.today().isoformat(),
        "nli_model": None if args.no_nli else NLI_MODEL_NAME,
        "caveats": [
            "Golden answers are scored against all 6 reranked contexts (cited IDs were not stored), "
            "so flags on good answers are a lower bound for a cited-only check.",
            "The reference label is one LLM judge's faithfulness, not a human label.",
            "Only 2 must-refuse probes were answered in this run (R08, R10); n is tiny.",
        ],
        "n_by_group": {
            group: sum(row["group"] == group for row in rows) for group in sorted({r["group"] for r in rows})
        },
        "nli_seconds_per_answer": {
            "p50": round(ordered[len(ordered) // 2], 3),
            "max": round(ordered[-1], 3),
            "hardware": "owner laptop CPU, single process",
        },
        "sweep_lexical": sweep(rows, "lexical"),
        "sweep_nli": None if args.no_nli else sweep(rows, "nli"),
        "rows": rows,
    }
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {args.out}; groups {report['n_by_group']}; NLI s/answer {report['nli_seconds_per_answer']}")
    for name in ("lexical",) if args.no_nli else ("lexical", "nli"):
        print(f"\n{name}: threshold -> flagged/n per group")
        for entry in report[f"sweep_{name}"]:
            cells = "  ".join(f"{g}={v['flagged']}/{v['n']}" for g, v in entry.items() if g != "threshold")
            print(f"  <{entry['threshold']}: {cells}")
    print("\nprobes and low-faithfulness items:")
    for row in rows:
        if row["group"].startswith("probe") or row["group"] == "faithfulness_le_0.5":
            print(f"  {row['id']:5} faith={row['faithfulness']} lexical={row['lexical']} nli={row['nli']:.3f}")


if __name__ == "__main__":
    main()
