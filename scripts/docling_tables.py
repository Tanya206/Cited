"""Export Docling tables as sidecar JSON, one file per paper (workstream 5F, decision D1).

Runs ONLY in the separate Docling venv (..\\docling_test); the project venv never imports
Docling. The main pipeline reads the sidecar files in app/core/chunking.py.

    ..\\docling_test\\Scripts\\python.exe scripts/docling_tables.py --pdfs data/raw_papers --out data/docling_tables

Each table gets flags for the failure modes found in the 2026-11 experiment; flagged tables
are kept in the sidecar for inspection but are not embedded:
- empty_header: no header cell has text (side-by-side tables merged with no header, MAE);
- duplicate_header: two header cells with the same text (side-by-side tables merged, BYOL);
- multi_value_cells: share of data cells holding two or more numbers (merged cells collapsed);
- pseudocode: algorithm boxes read as tables (keywords such as "for", "return", "end");
- tiny: fewer than 2 data rows or 2 columns (not a results table).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

NUMBER = re.compile(r"-?\d+(?:\.\d+)?")
PSEUDOCODE = re.compile(
    r"\b(for|end|return|while|until|repeat|if|then|else|input|output|algorithm)\b|←|:=", re.IGNORECASE
)
MULTI_VALUE_LIMIT = 0.2
PSEUDOCODE_LIMIT = 0.3


def table_flags(grid: list[list[str]]) -> dict:
    header, rows = (grid[0], grid[1:]) if grid else ([], [])
    names = [cell.strip().lower() for cell in header if cell.strip()]
    cells = [cell for row in rows for cell in row if cell.strip()]
    multi = sum(len(NUMBER.findall(cell)) >= 2 for cell in cells) / len(cells) if cells else 0.0
    code = sum(bool(PSEUDOCODE.search(cell)) for cell in cells) / len(cells) if cells else 0.0
    flags = {
        "empty_header": bool(grid) and not names,
        "duplicate_header": len(names) != len(set(names)),
        "multi_value_cells": round(multi, 3),
        "pseudocode": round(code, 3),
        "tiny": len(rows) < 2 or max((len(r) for r in grid), default=0) < 2,
    }
    flags["embed"] = not (
        flags["empty_header"]
        or flags["duplicate_header"]
        or multi > MULTI_VALUE_LIMIT
        or code > PSEUDOCODE_LIMIT
        or flags["tiny"]
    )
    return flags


def export(pdf: Path, converter) -> dict:
    doc = converter.convert(str(pdf)).document
    tables = []
    for number, table in enumerate(doc.tables, start=1):
        prov = table.prov[0] if table.prov else None
        frame = table.export_to_dataframe(doc=doc)
        grid = [[str(c) for c in frame.columns]] + [[str(c) for c in row] for row in frame.values.tolist()]
        try:
            caption = table.caption_text(doc)
        except Exception:
            caption = ""
        tables.append(
            {
                "table_index": number,
                "page_number": prov.page_no if prov else None,
                "bbox": list(prov.bbox.as_tuple()) if prov else None,
                "caption": caption,
                "markdown": table.export_to_markdown(doc=doc),
                "n_rows": len(grid) - 1,
                "n_cols": max((len(r) for r in grid), default=0),
                "flags": table_flags(grid),
            }
        )
    return {"doc_id": pdf.stem, "source": "docling", "tables": tables}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdfs", type=Path, default=Path("data/raw_papers"))
    parser.add_argument("--out", type=Path, default=Path("data/docling_tables"))
    parser.add_argument("--only", default="", help="comma-separated doc_ids (for a pilot)")
    args = parser.parse_args()

    from importlib.metadata import version

    from docling.document_converter import DocumentConverter

    converter = DocumentConverter()
    args.out.mkdir(parents=True, exist_ok=True)
    wanted = {d for d in args.only.split(",") if d}
    pdfs = sorted(p for p in args.pdfs.glob("*.pdf") if not wanted or p.stem in wanted)
    for pdf in pdfs:
        target = args.out / f"{pdf.stem}.json"
        if target.exists():
            print(f"skip {pdf.stem} (exists)")
            continue
        started = time.perf_counter()
        try:
            payload = export(pdf, converter)
        except Exception as error:  # one bad PDF must not stop the other 43
            print(f"FAILED {pdf.stem}: {type(error).__name__}: {error}", file=sys.stderr)
            continue
        payload["docling_version"] = version("docling")
        payload["seconds"] = round(time.perf_counter() - started, 1)
        target.write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
        kept = sum(t["flags"]["embed"] for t in payload["tables"])
        print(f"{pdf.stem}: {len(payload['tables'])} tables, {kept} embeddable, {payload['seconds']}s", flush=True)


if __name__ == "__main__":
    main()
