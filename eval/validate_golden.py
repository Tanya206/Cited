"""Validate the golden dataset.

Full mode checks provenance against the indexed JSONL chunks (needs local data/).
`--structure-only` checks the file alone, so CI can run it without the corpus:
unique IDs, refusal fields, expected docs, evidence pages within expected pages,
and required numbers present in the quotes.
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from app.core.text_utils import match_key


def load_chunks(path: Path) -> dict[str, dict]:
    chunks: dict[str, dict] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        chunk = json.loads(line)
        chunks[chunk["chunk_id"]] = chunk
    return chunks


def validate(dataset_path: Path, chunks_path: Path | None, strict: bool) -> int:
    """Return a process exit code. ``chunks_path=None`` skips index-dependent checks."""
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    check_index = chunks_path is not None
    chunks = load_chunks(chunks_path) if check_index else {}
    pages_by_doc: dict[str, set[int]] = defaultdict(set)
    chunks_by_page: dict[tuple[str, int], list[dict]] = defaultdict(list)
    for chunk in chunks.values():
        pages_by_doc[chunk["doc_id"]].add(chunk["page_number"])
        chunks_by_page[(chunk["doc_id"], chunk["page_number"])].append(chunk)

    errors: list[str] = []
    pending = 0
    seen_ids: set[str] = set()
    for item in dataset["items"]:
        item_id = item["id"]
        if item_id in seen_ids:
            errors.append(f"{item_id}: duplicate ID")
        seen_ids.add(item_id)

        if item["expects_refusal"]:
            if item.get("expected_outcome") not in {"refusal", "clarification"}:
                errors.append(f"{item_id}: refusal item needs expected_outcome")
        elif not item["expected_doc_ids"]:
            errors.append(f"{item_id}: answerable item has no expected_doc_ids")

        for doc_id in item["expected_doc_ids"] if check_index else []:
            if doc_id not in pages_by_doc:
                errors.append(f'{item_id}: unknown doc_id "{doc_id}"')
                continue
            for page in item["expected_pages"]:
                if page not in pages_by_doc[doc_id]:
                    errors.append(f"{item_id}: {doc_id} has no indexed chunk on page {page}")

        # Golden v2: (doc_id, page) pairs, so a page of the wrong paper cannot count.
        locations = item.get("expected_locations")
        if locations is not None:
            pairs = set()
            for location in locations:
                doc_id, page = location.get("doc_id"), location.get("page_number")
                if doc_id not in item["expected_doc_ids"] or page not in item["expected_pages"]:
                    errors.append(f"{item_id}: expected location {doc_id} p.{page} is outside expected docs/pages")
                pairs.add((doc_id, page))
            for source in item.get("evidence", []):
                if (source.get("doc_id"), source.get("page_number")) not in pairs:
                    errors.append(
                        f"{item_id}: evidence {source.get('doc_id')} p.{source.get('page_number')} "
                        "is not an expected location"
                    )
        provenance = item.get("provenance")
        if provenance is not None:
            if provenance.get("authored_by") not in {"owner", "claude-code"}:
                errors.append(f"{item_id}: provenance.authored_by must be owner or claude-code")
            if not isinstance(provenance.get("reviewed_by_owner"), bool):
                errors.append(f"{item_id}: provenance.reviewed_by_owner must be true or false")

        evidence = item.get("evidence", [])
        if not item["expects_refusal"] and not evidence:
            pending += 1
            continue
        evidence_docs: set[str] = set()
        required_numbers = item.get("required_numbers", [])
        if required_numbers and not isinstance(required_numbers, list):
            errors.append(f"{item_id}: required_numbers must be a list")
        for source in evidence:
            doc_id = source.get("doc_id")
            page_number = source.get("page_number")
            evidence_docs.add(doc_id)
            if doc_id not in item["expected_doc_ids"]:
                errors.append(f"{item_id}: evidence doc is not expected: {doc_id}")
            if page_number not in item["expected_pages"]:
                errors.append(f"{item_id}: evidence page is not expected: {page_number}")
            quote = match_key(source.get("quote", ""))
            if not quote:
                errors.append(f"{item_id}: empty evidence quote")
            if not check_index:
                continue
            hits = [
                chunk
                for chunk in chunks_by_page.get((doc_id, page_number), [])
                if quote and quote in match_key(chunk["text"])
            ]
            if not hits:
                errors.append(f"{item_id}: quote not found on {doc_id} p.{page_number}")
        if required_numbers:
            evidence_text = " ".join(source.get("quote", "") for source in evidence)
            normalized_evidence = match_key(evidence_text)
            missing_numbers = [
                number for number in required_numbers if match_key(str(number)) not in normalized_evidence
            ]
            if missing_numbers:
                errors.append(f"{item_id}: required numbers missing from evidence: {missing_numbers}")
        if evidence:
            missing_docs = set(item["expected_doc_ids"]) - evidence_docs
            if missing_docs:
                errors.append(f"{item_id}: no evidence for {sorted(missing_docs)}")

    for error in errors:
        print(f"ERROR: {error}")
    mode = "full (against index)" if check_index else "structure only (no index)"
    print(f"Mode: {mode}")
    print(f"Items: {len(dataset['items'])}; structural errors: {len(errors)}; pending evidence review: {pending}")
    return 1 if errors or (strict and pending) else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=Path("eval/golden_dataset.json"))
    parser.add_argument("--chunks", type=Path, default=Path("data/chunks.jsonl"))
    parser.add_argument(
        "--strict", action="store_true", help="Fail until all answerable items contain verified evidence."
    )
    parser.add_argument(
        "--structure-only",
        action="store_true",
        help="Check the dataset file alone, without data/chunks.jsonl (used in CI).",
    )
    args = parser.parse_args()
    raise SystemExit(validate(args.dataset, None if args.structure_only else args.chunks, args.strict))
