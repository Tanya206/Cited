"""CI retrieval gate: run the real pipeline on the synthetic corpus and fail if retrieval regresses.

The real papers cannot be in a public repository, so CI builds a fresh index from the synthetic
papers in tests/fixtures/ci_corpus (extraction -> chunking, with Docling sidecars -> bge-small
embeddings in Chroma -> BM25), asks the 40 questions through the served retrieval steps, and
compares the result with eval/ci_gate_baseline.json. No LLM calls; the same code and corpus give
the same ranking, so a drop below the threshold means a code or dependency change hurt retrieval.

    python -m eval.ci_gate                      # build, evaluate, compare (exit 1 on regression)
    python -m eval.ci_gate --write-baseline     # record the current numbers as the new baseline
    python -m eval.ci_gate --locate             # fill expected_pages in questions.json from the PDFs

What it proves: no regression on a corpus the author wrote. What it does not prove: retrieval
quality on real papers (that is the local evaluation on the 44-paper corpus).
"""

from __future__ import annotations

import argparse
import json
import platform
import re
import sys
import tempfile
import time
import unicodedata
from collections import defaultdict
from datetime import date
from pathlib import Path

CORPUS = Path("tests/fixtures/ci_corpus")
BASELINE = Path("eval/ci_gate_baseline.json")
COLLECTION = "ci_chunks"
KS = (6, 20)
SERVED = "hybrid_expand_rerank"  # what /answer sends to the generator (top 6)
POOL = "hybrid_expand"  # the candidate pool the reranker chooses from (top 20)

# A gate check: (step, k, metric). page_hits is a count of questions; page_reciprocal_rank is a mean.
CHECKS = (
    (SERVED, 6, "page_hits"),
    (SERVED, 6, "page_reciprocal_rank"),
    (POOL, 20, "page_hits"),
    # Each retriever on its own: fusion and reranking can hide a regression in one of them
    # (measured 2026-12-11: removing the bge query prefix took vector@6 from 31 to 27 page hits
    # while the served pipeline stayed at 33). A hidden regression is still a regression.
    ("vector", 6, "page_hits"),
    ("bm25", 6, "page_hits"),
)


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text)).strip().lower()


def locate(questions_path: Path, pdf_dir: Path) -> list[str]:
    """Fill each item's expected_pages with the pages its evidence quotes are on. Returns errors."""
    import pymupdf

    data = json.loads(questions_path.read_text(encoding="utf-8"))
    pages_cache: dict[str, list[str]] = {}
    errors = []
    for item in data["items"]:
        pages: set[int] = set()
        for evidence in item["evidence"]:
            doc_id = evidence["doc_id"]
            if doc_id not in pages_cache:
                with pymupdf.open(pdf_dir / f"{doc_id}.pdf") as doc:
                    pages_cache[doc_id] = [_normalise(page.get_text()) for page in doc]
            found = [n for n, text in enumerate(pages_cache[doc_id], 1) if _normalise(evidence["quote"]) in text]
            if len(found) != 1:
                errors.append(f"{item['id']}: quote {evidence['quote']!r} found on pages {found} of {doc_id}")
                continue
            evidence["page"] = found[0]
            pages.add(found[0])
        item["expected_pages"] = sorted(pages)
    questions_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return errors


def build_index(corpus: Path, work: Path) -> dict:
    """Run the offline pipeline on the corpus into ``work``. Returns build facts for the report."""
    from app.core.bm25_index import build_index as build_bm25
    from app.core.chunking import chunk_all
    from app.core.embeddings import embed_and_store
    from app.ingestion.extract import extract_all

    started = time.perf_counter()
    failures = extract_all(str(corpus / "pdf"), str(work / "structured"), str(work / "crops"))
    if failures:
        raise RuntimeError(f"extraction failed: {failures}")
    docling = corpus / "docling"
    chunk_all(
        str(work / "structured"), str(work / "chunks.jsonl"), docling_dir=str(docling) if docling.exists() else ""
    )
    embed_and_store(str(work / "chunks.jsonl"), str(work / "chroma"), COLLECTION)
    build_bm25(str(work / "chunks.jsonl"), str(work / "bm25"))
    chunks = [json.loads(line) for line in (work / "chunks.jsonl").read_text(encoding="utf-8").splitlines()]
    by_type: dict[str, int] = defaultdict(int)
    for chunk in chunks:
        by_type[chunk.get("table_source", "pymupdf") + ":" + chunk["chunk_type"]] += 1
    return {
        "chunks": len(chunks),
        "mean_chunk_tokens": round(sum(c["token_count"] for c in chunks) / len(chunks), 1),
        "by_type": dict(sorted(by_type.items())),
        "build_seconds": round(time.perf_counter() - started, 1),
    }


def evaluate(questions: list[dict], work: Path) -> list[dict]:
    """Every question through every ladder step; per-item scores at k = 6 and 20."""
    import chromadb
    from sentence_transformers import SentenceTransformer

    from app.core.bm25_index import load_index
    from app.core.reranker import Reranker
    from app.core.retrieval import MODEL_NAME
    from eval.ladder import STEP_NAMES, score_lists
    from eval.run_ladder import ranked_lists

    collection = chromadb.PersistentClient(path=str(work / "chroma")).get_collection(name=COLLECTION)
    embed_model = SentenceTransformer(MODEL_NAME)
    bm25, chunk_map = load_index(str(work / "bm25"))
    reranker = Reranker()
    rows = []
    for item in questions:
        lists = ranked_lists(item["question"], collection, embed_model, bm25, chunk_map, reranker)
        rows.append(
            {
                "id": item["id"],
                "category": item["category"],
                "scores": {s: score_lists(lists[s], item) for s in STEP_NAMES},
            }
        )
    return rows


def summarise(rows: list[dict]) -> dict:
    from eval.ladder import STEP_NAMES, aggregate

    overall = {s: {str(k): aggregate([r["scores"][s][k] for r in rows]) for k in KS} for s in STEP_NAMES}
    by_category: dict = {}
    for category in sorted({r["category"] for r in rows}):
        subset = [r for r in rows if r["category"] == category]
        by_category[category] = {str(k): aggregate([r["scores"][SERVED][k] for r in subset]) for k in KS}
    return {"overall": overall, "by_category": by_category}


def compare_to_baseline(current: dict, baseline: dict) -> list[dict]:
    """Pure: one result per gate check. A check fails when current < baseline - tolerance."""
    results = []
    for step, k, metric in CHECKS:
        before = baseline["overall"][step][str(k)][metric]
        now = current["overall"][step][str(k)][metric]
        tolerance = baseline["tolerance"][metric]
        results.append(
            {
                "check": f"{step}@{k} {metric}",
                "baseline": before,
                "current": now,
                "threshold": round(before - tolerance, 4),
                "passed": now >= before - tolerance,
            }
        )
    return results


SHAPE_TOLERANCE = 0.15  # relative change in chunk count or mean chunk length that fails the gate


def compare_index_shape(current: dict, baseline: dict) -> list[dict]:
    """Pure: fail when the index changed shape by more than SHAPE_TOLERANCE.

    Page-level retrieval cannot see some harmful changes: with 50-token chunks the right page is
    still found, but the generator gets a fraction of the context (measured 2026-12-10: page hits
    unchanged). This snapshot check makes any such change visible; an intended one is accepted by
    re-running --write-baseline in the same pull request, so the new numbers show in the diff."""
    results = []
    for key in ("chunks", "mean_chunk_tokens"):
        before, now = baseline[key], current[key]
        change = (now - before) / before
        results.append(
            {
                "check": f"index {key} (within {SHAPE_TOLERANCE:.0%})",
                "baseline": before,
                "current": now,
                "threshold": f"{before * (1 - SHAPE_TOLERANCE):.1f}-{before * (1 + SHAPE_TOLERANCE):.1f}",
                "passed": abs(change) <= SHAPE_TOLERANCE,
            }
        )
    return results


def print_report(summary: dict, results: list[dict] | None, n: int) -> None:
    from eval.ladder import STEP_NAMES

    print(f"\nRetrieval on the synthetic CI corpus (n={n} questions)")
    print(f"{'step':<22}{'k':>3}  {'page hits':>10}  {'page MRR':>8}  {'doc hits':>8}")
    for step in STEP_NAMES:
        for k in KS:
            agg = summary["overall"][step][str(k)]
            print(
                f"{step:<22}{k:>3}  {agg['page_hits']:>6}/{n:<3}  {agg['page_reciprocal_rank']:>8.3f}  {agg['doc_hits']:>5}/{n}"
            )
    if results is not None:
        print("\nGate (retrieval fails when current < baseline - tolerance; index shape fails outside its range):")
        for r in results:
            status = "PASS" if r["passed"] else "FAIL"
            print(
                f"  {status}  {r['check']:<40} current {r['current']}  baseline {r['baseline']}  threshold {r['threshold']}"
            )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus", type=Path, default=CORPUS)
    parser.add_argument("--baseline", type=Path, default=BASELINE)
    parser.add_argument("--out", type=Path, default=None, help="write the full report JSON here")
    parser.add_argument("--write-baseline", action="store_true")
    parser.add_argument("--locate", action="store_true")
    args = parser.parse_args()
    questions_path = args.corpus / "questions.json"

    if args.locate:
        errors = locate(questions_path, args.corpus / "pdf")
        print("\n".join(errors) or "all evidence quotes located on exactly one page")
        return 1 if errors else 0

    questions = json.loads(questions_path.read_text(encoding="utf-8"))["items"]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        work = Path(tmp)
        build = build_index(args.corpus, work)
        rows = evaluate(questions, work)
    summary = summarise(rows)
    report = {
        "meta": {
            "date": date.today().isoformat(),
            "n_items": len(rows),
            "python": platform.python_version(),
            "platform": platform.platform(),
            "build": build,
            "llm_calls": 0,
        },
        **summary,
        "items": [
            {**r, "scores": {s: {str(k): v for k, v in by_k.items()} for s, by_k in r["scores"].items()}} for r in rows
        ],
    }

    results = None
    if args.write_baseline:
        old = json.loads(args.baseline.read_text(encoding="utf-8")) if args.baseline.exists() else {}
        tolerance = old.get("tolerance", {"page_hits": 1, "page_reciprocal_rank": 0.03})
        args.baseline.write_text(json.dumps({**report, "tolerance": tolerance}, indent=2) + "\n", encoding="utf-8")
        print(f"baseline written to {args.baseline}")
    else:
        baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
        results = compare_to_baseline(summary, baseline) + compare_index_shape(build, baseline["meta"]["build"])
        report["gate"] = results
    if args.out:
        args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print_report(summary, results, len(rows))
    print(f"\nindex: {build['chunks']} chunks {build['by_type']}, built in {build['build_seconds']} s")
    if results is not None and not all(r["passed"] for r in results):
        print(
            "\nRETRIEVAL GATE FAILED: retrieval on the CI corpus got worse than the baseline allows, or the index"
            " changed shape. If the change is intended, run `python -m eval.ci_gate --write-baseline` and commit"
            " eval/ci_gate_baseline.json in the same pull request."
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
