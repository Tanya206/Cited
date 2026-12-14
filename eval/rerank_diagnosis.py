"""Where and why the cross-encoder reranker helps or hurts (gap H4). No LLM calls.

For every answerable golden item, takes the served candidate pool (hybrid + expansion, 20
candidates) and compares three orderings of the same pool:

- fused: the RRF order the reranker receives;
- raw:   the cross-encoder score alone (MS MARCO MiniLM, no project rules);
- served: what /answer uses (raw score plus the table bonus and table-promotion rule).

It reports, per item, the best rank of a right-page chunk under each ordering, and for every
item where reranking pushed the right page out of the top 6, the chunk that took its place.
It also counts candidate pairs longer than the cross-encoder's input limit (they are truncated).

    python -m eval.rerank_diagnosis --dataset eval/golden_v2.json
    python -m eval.rerank_diagnosis --model BAAI/bge-reranker-base   # head-to-head (same pool)

Latency is the wall time of the served rerank call (20 pairs) per question, on this machine.
"""

import argparse
import json
import time
from collections import Counter
from datetime import date
from pathlib import Path
from statistics import median

import chromadb
from sentence_transformers import SentenceTransformer

from app.core.bm25_index import load_index
from app.core.reranker import MODEL_NAME as RERANK_MODEL
from app.core.reranker import Reranker
from app.core.retrieval import BM25_INDEX_DIR, CHROMA_PATH, COLLECTION_NAME, MODEL_NAME, hybrid_retrieve
from eval.golden import answerable_items

POOL = 20
TOP = 6


def is_right(chunk: dict, item: dict) -> bool:
    locations = item.get("expected_locations")
    doc, page = chunk.get("doc_id"), int(chunk.get("page_number", -1))
    if locations:
        return (doc, page) in {(str(loc["doc_id"]), int(loc["page_number"])) for loc in locations}
    return doc in set(item["expected_doc_ids"]) and page in set(item["expected_pages"])


def best_rank(ranked: list[dict], item: dict) -> int | None:
    return next((i for i, chunk in enumerate(ranked, 1) if is_right(chunk, item)), None)


def describe(chunk: dict, score: float) -> dict:
    return {
        "chunk_id": chunk["chunk_id"],
        "doc_id": chunk["doc_id"],
        "page": chunk.get("page_number"),
        "type": chunk.get("chunk_type"),
        "source": chunk.get("table_source", "pymupdf"),
        "tokens": chunk.get("token_count"),
        "ce_score": round(score, 3),
        "head": " ".join(chunk["text"].split())[:110],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=Path("eval/golden_v2.json"))
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--model", default=RERANK_MODEL, help="cross-encoder to test (default: served)")
    args = parser.parse_args()

    items = answerable_items(json.loads(args.dataset.read_text(encoding="utf-8")))
    collection = chromadb.PersistentClient(path=CHROMA_PATH).get_collection(name=COLLECTION_NAME)
    embed_model = SentenceTransformer(MODEL_NAME)
    bm25, chunk_map = load_index(BM25_INDEX_DIR)
    reranker = Reranker(args.model)
    reranker.rerank("warm up", [{"text": "warm up", "chunk_type": "body_text"}], 1)
    latencies = []
    ce_tokenizer = reranker.model.tokenizer
    ce_limit = reranker.model.max_seq_length or ce_tokenizer.model_max_length

    rows, pairs_total, pairs_truncated = [], 0, 0
    for item in items:
        question = item["question"]
        pool = hybrid_retrieve(
            question,
            collection,
            embed_model,
            bm25,
            chunk_map,
            expand=True,
            k_per_retriever=POOL,
            k_final=POOL,
            rrf_k=10,
        )
        scores = [
            float(s) for s in reranker.model.predict([(question, c["text"]) for c in pool], show_progress_bar=False)
        ]
        score_of = {c["chunk_id"]: s for c, s in zip(pool, scores, strict=True)}
        raw = [c for c, _ in sorted(zip(pool, scores, strict=True), key=lambda pair: pair[1], reverse=True)]
        started = time.perf_counter()
        served = reranker.rerank(question, pool, TOP)
        latencies.append(time.perf_counter() - started)
        for c in pool:
            pairs_total += 1
            n_tokens = len(ce_tokenizer(question, c["text"], truncation=False)["input_ids"])
            pairs_truncated += n_tokens > ce_limit

        row = {
            "id": item["id"],
            "category": item["category"],
            "question": question,
            "fused_rank": best_rank(pool, item),
            "raw_rank": best_rank(raw, item),
            "served_rank": best_rank(served, item),
            "right_chunks": [describe(c, score_of[c["chunk_id"]]) for c in pool if is_right(c, item)],
        }
        fused_hit = row["fused_rank"] is not None and row["fused_rank"] <= TOP
        if fused_hit and row["served_rank"] is None:
            # Which chunks now occupy the top 6 instead of the right page?
            row["displaced_by"] = [describe(c, score_of[c["chunk_id"]]) for c in served]
        rows.append(row)

    def within(rank):
        return rank is not None and rank <= TOP

    def mrr(key):
        return round(sum(1 / r[key] for r in rows if within(r[key])) / len(rows), 4)

    latencies.sort()
    summary = {
        "model": args.model,
        "n": len(rows),
        "mrr6_fused": mrr("fused_rank"),
        "mrr6_raw_cross_encoder": mrr("raw_rank"),
        "mrr6_served": mrr("served_rank"),
        "rerank_seconds_p50": round(latencies[len(latencies) // 2], 3),
        "rerank_seconds_p95": round(latencies[int(0.95 * (len(latencies) - 1))], 3),
        "right_page_in_pool": sum(r["fused_rank"] is not None for r in rows),
        "top6_fused": sum(within(r["fused_rank"]) for r in rows),
        "top6_raw_cross_encoder": sum(within(r["raw_rank"]) for r in rows),
        "top6_served": sum(within(r["served_rank"]) for r in rows),
        "served_gained": [r["id"] for r in rows if within(r["served_rank"]) and not within(r["fused_rank"])],
        "served_lost": [r["id"] for r in rows if within(r["fused_rank"]) and not within(r["served_rank"])],
        "raw_vs_fused_rank_up_down_same": [
            sum(1 for r in rows if r["fused_rank"] and r["raw_rank"] < r["fused_rank"]),
            sum(1 for r in rows if r["fused_rank"] and r["raw_rank"] > r["fused_rank"]),
            sum(1 for r in rows if r["fused_rank"] and r["raw_rank"] == r["fused_rank"]),
        ],
        "pairs_total": pairs_total,
        "pairs_over_cross_encoder_limit": pairs_truncated,
        "cross_encoder_limit_tokens": ce_limit,
    }
    winners = Counter(f"{c['type']}:{c['source']}" for r in rows if r["served_rank"] for c in r["right_chunks"][:1])
    displacers = [c for r in rows for c in r.get("displaced_by", []) if not is_right_chunk(c, r)]
    summary["displacing_chunk_types"] = dict(Counter(f"{c['type']}:{c['source']}" for c in displacers))
    summary["displacing_chunk_median_tokens"] = median([c["tokens"] for c in displacers]) if displacers else None
    summary["right_chunk_types_when_found"] = dict(winners)

    report = {
        "meta": {
            "date": date.today().isoformat(),
            "dataset": str(args.dataset),
            "pool": POOL,
            "top": TOP,
            "llm_calls": 0,
            "reranker": args.model,
        },
        "summary": summary,
        "items": rows,
    }
    slug = "" if args.model == RERANK_MODEL else "_" + args.model.split("/")[-1]
    out = args.out or Path(f"eval/results/rerank_diagnosis_{args.dataset.stem}{slug}_{date.today().isoformat()}.json")
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"wrote {out}")


def is_right_chunk(chunk: dict, row: dict) -> bool:
    return chunk["chunk_id"] in {c["chunk_id"] for c in row["right_chunks"]}


if __name__ == "__main__":
    main()
