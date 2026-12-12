"""Ask golden items (including must-refuse ones the collector skips) and save a minimal record.

Usage: python scripts/ask_ids.py --ids G121,G122,G123 --out eval/results/....jsonl
"""

import argparse
import json
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ids", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, default=Path("eval/golden_v2.json"))
    parser.add_argument("--base-url", default="http://127.0.0.1:8765")
    args = parser.parse_args()
    items = {i["id"]: i for i in json.loads(args.dataset.read_text(encoding="utf-8"))["items"]}
    with args.out.open("a", encoding="utf-8") as handle:
        for item_id in args.ids.split(","):
            body = json.dumps({"query": items[item_id]["question"]}).encode()
            for _attempt in range(6):
                try:
                    request = urllib.request.Request(
                        f"{args.base_url}/answer", data=body, headers={"Content-Type": "application/json"}
                    )
                    payload = json.load(urllib.request.urlopen(request, timeout=120))
                    break
                except urllib.error.HTTPError as error:
                    if error.code != 503:
                        raise
                    time.sleep(int(error.headers.get("Retry-After") or 15))
            else:  # six 503s in a row: stop rather than save the previous item's payload
                raise SystemExit(f"{item_id}: still rate limited after 6 attempts")
            record = {
                "id": item_id,
                "response": payload["answer"],
                "refused": payload["refused"],
                "refusal_reason": payload.get("refusal_reason"),
                "support_score": payload.get("support_score"),
                "cited_chunk_ids": [c["chunk_id"] for c in payload["citations"]],
                "generator_model": payload.get("generator_model"),
                "prompt_version": payload.get("prompt_version"),
                "usage": payload.get("usage"),
                "collected_on": date.today().isoformat(),
            }
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            print(item_id, record["refused"], record["refusal_reason"], record["response"][:100])


if __name__ == "__main__":
    main()
