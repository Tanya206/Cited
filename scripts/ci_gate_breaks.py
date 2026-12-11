"""Red-build proof: break retrieval on purpose and check that the CI gate fails.

Each break is applied in memory to the real functions (no source file changes), then the unchanged
gate runs against the committed baseline. Run one break per process, because the patches are global:

    python scripts/ci_gate_breaks.py shuffled_fusion
    python scripts/ci_gate_breaks.py bm25_dropped
    python scripts/ci_gate_breaks.py tiny_chunks
    python scripts/ci_gate_breaks.py no_query_prefix

Exit code 1 means the gate caught the break. Results are recorded in eval/results/.
"""

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import app.core.chunking as chunking  # noqa: E402
import app.core.retrieval as retrieval  # noqa: E402

BREAKS = {
    "shuffled_fusion": "RRF output shuffled (fusion ranking ignored)",
    "bm25_dropped": "BM25 results dropped from fusion",
    "tiny_chunks": "chunks of 50 tokens with 10 overlap instead of 400 and 70",
    "no_query_prefix": "bge query instruction removed from vector search",
}


def apply(name: str) -> None:
    if name == "shuffled_fusion":
        original = retrieval.reciprocal_rank_fusion

        def shuffled(lists, k=10):
            fused = original(lists, k=k)
            random.Random(0).shuffle(fused)
            return fused

        retrieval.reciprocal_rank_fusion = shuffled
    elif name == "bm25_dropped":
        retrieval.bm25_search = lambda *args, **kwargs: []
    elif name == "tiny_chunks":
        chunking.CHUNK_SIZE_TOKENS, chunking.CHUNK_OVERLAP_TOKENS = 50, 10
    elif name == "no_query_prefix":
        retrieval.QUERY_INSTRUCTION = ""


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] not in BREAKS:
        print("usage: python scripts/ci_gate_breaks.py {" + ",".join(BREAKS) + "} [--out report.json]")
        return 2
    name = sys.argv[1]
    apply(name)
    print(f"Deliberate break: {BREAKS[name]}")
    from eval.ci_gate import main as gate_main

    sys.argv = ["ci_gate", *sys.argv[2:]]
    return gate_main()


if __name__ == "__main__":
    sys.exit(main())
