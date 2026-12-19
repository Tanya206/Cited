"""RRF constant: k=10 (served) against the common default k=60, paired on identical inputs (ADR 007).

Separate ladder runs are not comparable item by item: Chroma's approximate (HNSW) vector search
returned different lists for 2 of 60 v1 items across runs on the same index (2026-12-18). So the
vector and BM25 lists are fetched once per question and the same pair is fused with each k, then
reranked to 6 as served. Query expansion on, as served. No LLM calls.

    python -m eval.rrf_k_compare --dataset eval/golden_v2.json
"""

import argparse
import json
from datetime import date
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

from app.core.bm25_index import bm25_search, load_index
from app.core.reranker import Reranker
from app.core.retrieval import (
    BM25_INDEX_DIR,
    CHROMA_PATH,
    COLLECTION_NAME,
    MODEL_NAME,
    expand_query,
    reciprocal_rank_fusion,
    vector_search,
)
from eval.golden import answerable_items, content_sha256
from eval.ladder import aggregate, compare, score_lists

POOL = 20
KS = (6, 20)
RRF_KS = (10, 60)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    items = answerable_items(json.loads(args.dataset.read_text(encoding="utf-8")))
    collection = chromadb.PersistentClient(path=CHROMA_PATH).get_collection(name=COLLECTION_NAME)
    embed_model = SentenceTransformer(MODEL_NAME)
    bm25, chunk_map = load_index(BM25_INDEX_DIR)
    reranker = Reranker()

    per_item = []
    for item in items:
        query = expand_query(item["question"])
        vector = vector_search(collection, embed_model, query, k=POOL)
        lexical = bm25_search(bm25, chunk_map, query, k=POOL)
        scores = {}
        for rrf_k in RRF_KS:
            fused = reciprocal_rank_fusion([vector, lexical], k=rrf_k)[:POOL]
            scores[f"fused_k{rrf_k}"] = score_lists({k: fused[:k] for k in KS}, item)
            scores[f"served_k{rrf_k}"] = score_lists({k: reranker.rerank(item["question"], fused, k) for k in KS}, item)
        per_item.append({"id": item["id"], "category": item["category"], "scores": scores})

    steps = [f"{stage}_k{rrf_k}" for stage in ("fused", "served") for rrf_k in RRF_KS]
    report = {
        "meta": {
            "date": date.today().isoformat(),
            "dataset": str(args.dataset).replace("\\", "/"),
            "dataset_sha256": content_sha256(args.dataset),
            "n_items": len(per_item),
            "pool_per_retriever": POOL,
            "chunks": collection.count(),
            "llm_calls": 0,
        },
        "overall": {s: {str(k): aggregate([r["scores"][s][k] for r in per_item]) for k in KS} for s in steps},
        "comparisons": [
            compare(per_item, f"{stage}_k10", f"{stage}_k60", k) for stage in ("fused", "served") for k in KS
        ],
    }
    for step in steps:
        for k in KS:
            o = report["overall"][step][str(k)]
            print(f"{step:12} @{k:<2} page hits {o['page_hits']}/{o['n']}  page MRR {o['page_reciprocal_rank']:.3f}")
    for c in report["comparisons"]:
        print(
            f"{c['before']} -> {c['after']} @{c['k']}: gained {c['page_hit_gained']} lost {c['page_hit_lost']} "
            f"p={c['page_hit_mcnemar_p']:.3f} MRR {c['page_mrr_change']:+.3f} CI {c['page_mrr_change_ci95']}"
        )
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps({**report, "items": per_item}, indent=2, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
