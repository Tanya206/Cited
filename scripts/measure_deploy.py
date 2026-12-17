"""Measure latency and peak memory of the running API container with real questions (5G).

Runs INSIDE the api container (it reads the container's own cgroup memory files):

    Get-Content scripts/measure_deploy.py -Raw |
        docker compose -f docker-compose.yml -f docker-compose.demo.yml exec -T api python -

Each question is a real /answer request, so it spends LLM tokens (about 3,000 each, measured
2026-12-17). Five questions stay within the 5-item pilot rule. Groq's free tier allows about
8K tokens per minute, so the requests are spaced out (SPACING_SECONDS).

memory.peak is the highest memory the container has used since it started (cgroup v2), which
is what decides whether it fits in the instance's RAM; docker stats shows only the current value.
"""

import json
import os
import time
import urllib.request

import torch

SPACING_SECONDS = 35
QUESTIONS = {
    "G09": "What are the key components of the SimCLR framework?",
    "G14": "What does unsupervised single-scene semantic segmentation aim to do for Earth observation?",
    "G42": "How do SimCLR and BYOL differ in their use of negative pairs?",
    "G57": "What kinds of prompts can SAM use in remote-sensing applications?",
    "G108": (
        "In the domain-adaptation study's comparison for 21-class UC Merced, which previously "
        "published method reports the highest accuracy, and does the paper's own result exceed it?"
    ),
}


def mib(name: str) -> float:
    with open(f"/sys/fs/cgroup/{name}") as handle:
        return int(handle.read()) / 2**20


def ask(question: str) -> dict:
    request = urllib.request.Request(
        "http://127.0.0.1:8000/answer",
        data=json.dumps({"query": question}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=300) as response:
        return json.load(response)


def main() -> None:
    print(f"torch threads: {torch.get_num_threads()} | visible cpus: {len(os.sched_getaffinity(0))}")
    print(f"before: current {mib('memory.current'):.0f} MiB, peak {mib('memory.peak'):.0f} MiB")
    for number, (item_id, question) in enumerate(QUESTIONS.items()):
        if number:
            time.sleep(SPACING_SECONDS)
        start = time.time()
        try:
            result = ask(question)
        except Exception as error:  # report and continue: one failure should not hide the rest
            print(f"{item_id}: ERROR {error}")
            continue
        timings = result.get("timings_ms", {})
        print(
            f"{item_id}: {time.time() - start:.1f}s total | rerank {timings.get('rerank_ms', 0) / 1000:.1f}s "
            f"generate {timings.get('generate_ms', 0) / 1000:.1f}s | refused={result.get('refused')} "
            f"tokens={result.get('usage', {}).get('total_tokens')} | peak {mib('memory.peak'):.0f} MiB"
        )
    print(f"after: current {mib('memory.current'):.0f} MiB, peak {mib('memory.peak'):.0f} MiB")


main()
