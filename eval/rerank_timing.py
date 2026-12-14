"""Time one rerank call (20 real chunks) for a cross-encoder: python eval/rerank_timing.py <model>.
Used for the ADR 005 addendum latency column. No LLM calls."""

import json
import sys
import time

sys.path.insert(0, ".")
from sentence_transformers import CrossEncoder

d = json.load(open("eval/results/rerank_diagnosis_golden_v2_s30_MiniLM_2026-12-14.json", encoding="utf-8"))
chunks = {json.loads(row)["chunk_id"]: json.loads(row)["text"] for row in open("data/chunks.jsonl", encoding="utf-8")}
texts = list(chunks.values())[100:120]  # 20 real chunks = one rerank call
q = d["items"][0]["question"]
m = CrossEncoder(sys.argv[1])
m.predict([(q, texts[0])])
for _ in range(3):
    t = time.perf_counter()
    m.predict([(q, x) for x in texts], show_progress_bar=False)
    print(sys.argv[1].split("/")[-1], "20 pairs:", round(time.perf_counter() - t, 2), "s", flush=True)
