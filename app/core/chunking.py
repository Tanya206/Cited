"""
Element-aware chunking for Cited.

Consumes the structured extraction JSON, not flat text. Body text gets
recursive token-based splitting; tables and captions each become exactly
one chunk (never split). Suspicious tables (flagged as unreliable during
extraction) are excluded from embeddable chunks entirely — preserved in
the source JSON and crop for manual inspection, but never cited as
answer evidence.
"""

import json
import os

from langchain_text_splitters import RecursiveCharacterTextSplitter
from transformers import AutoTokenizer

from app.core.page_furniture import find_running_lines, strip_running_lines
from app.core.text_utils import fold_ligatures

TOKENIZER = AutoTokenizer.from_pretrained("BAAI/bge-small-en-v1.5")

CHUNK_SIZE_TOKENS = 400
CHUNK_OVERLAP_TOKENS = 70  # ~17% of chunk size, within bge-small's 512-token limit
DEFAULT_DOCLING_DIR = "data/docling_tables"  # written by scripts/docling_tables.py (Docling venv)


def token_len(text: str) -> int:
    """Count real tokens using the embedding model's own tokenizer —
    not characters, since that's what the 512-token limit is measured in."""
    return len(TOKENIZER.encode(text, add_special_tokens=False))


def chunk_body_text(page_text: str, doc_id: str, page_number: int, start_idx: int) -> tuple[list[dict], int]:
    """Recursive token-aware splitting for ordinary body text."""
    if not page_text.strip():
        return [], start_idx

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE_TOKENS,
        chunk_overlap=CHUNK_OVERLAP_TOKENS,
        length_function=token_len,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    chunks = []
    idx = start_idx
    for chunk_text in splitter.split_text(page_text):
        chunks.append(
            {
                "chunk_id": f"{doc_id}_c{idx:04d}",
                "doc_id": doc_id,
                "page_number": page_number,
                "chunk_type": "body_text",
                "text": chunk_text,
                "token_count": token_len(chunk_text),
            }
        )
        idx += 1
    return chunks, idx


def split_large_table(markdown: str, max_tokens: int = 480) -> list[str]:
    """Split a table's markdown by rows, repeating the header + separator
    row in every piece, so each piece stays independently readable and
    citable without truncation. A single row wider than max_tokens can
    still produce an oversized piece — the downstream oversized-chunk
    filter in chunk_all catches that rare case, so no special handling
    is needed here."""
    lines = markdown.split("\n")
    header, separator, rows = lines[0], lines[1], lines[2:]

    pieces, current = [], [header, separator]
    for row in rows:
        candidate = "\n".join(current + [row])
        if token_len(candidate) > max_tokens and len(current) > 2:
            pieces.append("\n".join(current))
            current = [header, separator, row]
        else:
            current.append(row)
    pieces.append("\n".join(current))
    return pieces


def chunk_tables(tables: list[dict], doc_id: str, page_number: int, start_idx: int) -> tuple[list[dict], int, int]:
    """One chunk per confident table, split into row-based pieces if it
    exceeds the embedding limit. Suspicious tables are skipped entirely —
    not embedded, not citable — per the reliability policy."""
    chunks = []
    idx = start_idx
    skipped = 0

    for table in tables:
        if table["is_suspicious"]:
            skipped += 1
            continue

        full_token_count = token_len(table["markdown"])

        if full_token_count <= 512:
            pieces = [table["markdown"]]
        else:
            pieces = split_large_table(table["markdown"])

        for part_num, piece_text in enumerate(pieces, start=1):
            chunks.append(
                {
                    "chunk_id": f"{doc_id}_c{idx:04d}",
                    "doc_id": doc_id,
                    "page_number": page_number,
                    "chunk_type": "table",
                    "text": piece_text,
                    "token_count": token_len(piece_text),
                    "source_image_path": table["source_image_path"],
                    "empty_cell_ratio": table["empty_cell_ratio"],
                    "table_part": part_num,
                    "table_part_total": len(pieces),
                }
            )
            idx += 1

    return chunks, idx, skipped


def chunk_captions(captions: list[dict], doc_id: str, page_number: int, start_idx: int) -> tuple[list[dict], int]:
    """One chunk per caption."""
    chunks = []
    idx = start_idx
    for caption in captions:
        chunks.append(
            {
                "chunk_id": f"{doc_id}_c{idx:04d}",
                "doc_id": doc_id,
                "page_number": page_number,
                "chunk_type": "caption",
                "text": caption["text"],
                "token_count": token_len(caption["text"]),
                "refers_to": caption["refers_to"],
                "number": caption["number"],
            }
        )
        idx += 1
    return chunks, idx


def chunk_document(structured_path: str, removed_log: list[dict] | None = None) -> tuple[list[dict], int]:
    """Chunk one paper's structured JSON into embeddable chunks.
    Returns (chunks, suspicious_tables_skipped). Running headers removed from body text are
    appended to ``removed_log`` (doc_id, page_number, line) when a list is given."""
    # Ligatures are folded here, where text enters the index, so BM25 and the embedder see
    # "fine", not "ﬁne". The extraction JSON stays a faithful copy of the PDF (gap S27).
    with open(structured_path, encoding="utf-8") as f:
        doc = fold_ligatures(json.load(f))

    doc_id = doc["doc_id"]
    all_chunks = []
    idx = 0
    total_skipped = 0
    # Running headers (title, authors, venue repeated at the top of every page) make every chunk
    # of a paper match a question that names it, so retrieval cannot tell its pages apart.
    # Only repeated lines at the top of pages 2+ are removed; footers are kept (gap S30,
    # app/core/page_furniture.py). Captions and tables are separate fields and are not touched.
    running = find_running_lines([page["body_text"] for page in doc["pages"]])

    for page in doc["pages"]:
        page_number = page["page_number"]

        body_text, removed = strip_running_lines(page["body_text"], running, page_number)
        if removed_log is not None:
            removed_log.extend({"doc_id": doc_id, "page_number": page_number, "line": line} for line in removed)
        body_chunks, idx = chunk_body_text(body_text, doc_id, page_number, idx)
        all_chunks.extend(body_chunks)

        table_chunks, idx, skipped = chunk_tables(page["tables"], doc_id, page_number, idx)
        all_chunks.extend(table_chunks)
        total_skipped += skipped

        caption_chunks, idx = chunk_captions(page["captions"], doc_id, page_number, idx)
        all_chunks.extend(caption_chunks)

    return all_chunks, total_skipped


EMBED_LIMIT = 510  # bge-small reads 512 tokens including [CLS] and [SEP]
CAPTION_LIMIT = 100  # longest caption prefix carried into a Docling chunk


def _head(text: str, max_tokens: int) -> str:
    """The longest prefix of ``text`` that fits in ``max_tokens`` tokens, cut at a token
    boundary in the original text (decoding would lowercase it; bge is uncased)."""
    enc = TOKENIZER(text, add_special_tokens=False, return_offsets_mapping=True)
    if len(enc["input_ids"]) <= max_tokens:
        return text
    return text[: enc["offset_mapping"][max_tokens - 1][1]].rstrip() + " ..."


def compact_separator(line: str) -> str:
    """Docling pads the markdown separator row with one dash per character of column width,
    and the tokenizer counts every dash: separators were 25,037 of 74,200 Docling table tokens
    (2026-12-09). Three dashes per column is still valid markdown."""
    columns = line.strip().strip("|").split("|")
    return "|" + "|".join("---" for _ in columns) + "|"


def header_is_empty(rows: list[str]) -> bool:
    """True when the table's header row has no text in any cell. Docling produces this when it
    merges several side-by-side tables into one grid (MAE Table 1: six ablation tables), and
    the duplicate-header flag cannot fire because there are no names to compare."""
    return not any(cell.strip() for cell in rows[0].strip().strip("|").split("|"))


def chunk_docling_tables(sidecar_path: str) -> tuple[list[dict], int]:
    """Docling tables as ADDITIONAL chunks (decision D1; workstream 5F).

    Read from the sidecar JSON written by scripts/docling_tables.py in the separate Docling
    venv. Body text and PyMuPDF chunks are untouched. IDs use a separate ``_d`` series so the
    positional PyMuPDF IDs (``_c``) do not shift. Tables flagged by the sidecar (merged
    side-by-side tables, collapsed merged cells, pseudocode, tiny) are not embedded.
    Returns (chunks, flagged_tables_skipped).
    """
    with open(sidecar_path, encoding="utf-8") as f:
        sidecar = fold_ligatures(json.load(f))
    doc_id = sidecar["doc_id"]
    chunks, skipped, idx = [], 0, 0
    for table in sidecar["tables"]:
        if not table["flags"]["embed"] or not table["page_number"]:
            skipped += 1
            continue
        # Docling's markdown starts with the caption; keep only the table rows and put the
        # caption in front once, so a split piece still starts with its header row.
        lines = [line for line in table["markdown"].split("\n") if line.startswith("|")]
        # The empty-header check runs here as well as in the exporter, so sidecars written
        # before it existed need no Docling re-run.
        if len(lines) < 3 or header_is_empty(lines):
            skipped += 1
            continue
        lines[1] = compact_separator(lines[1])
        rows = "\n".join(lines)
        # The caption counts against the embedding limit. A long caption is shortened here;
        # its full text stays searchable in the PyMuPDF caption chunk.
        caption = _head(table["caption"], CAPTION_LIMIT) if table["caption"] else ""
        prefix = f"{caption}\n\n" if caption else ""
        text = prefix + rows
        pieces = (
            [text]
            if token_len(text) <= EMBED_LIMIT
            else [prefix + piece for piece in split_large_table(rows, max_tokens=EMBED_LIMIT - token_len(prefix) - 4)]
        )
        for part_num, piece_text in enumerate(pieces, start=1):
            chunks.append(
                {
                    "chunk_id": f"{doc_id}_d{idx:03d}",
                    "doc_id": doc_id,
                    "page_number": table["page_number"],
                    "chunk_type": "table",
                    "table_source": "docling",
                    "text": piece_text,
                    "token_count": token_len(piece_text),
                    "table_part": part_num,
                    "table_part_total": len(pieces),
                }
            )
            idx += 1
    return chunks, skipped


def chunk_all(structured_dir: str, output_path: str, docling_dir: str | None = None) -> None:
    """Chunk every paper, write all chunks to one JSONL file, print a
    per-type summary for a sanity check before embedding.

    ``docling_dir`` (or env DOCLING_TABLES_DIR) adds Docling table chunks from sidecar files.
    On by default since 2026-12-08: the 5F rule was met (table answers 15/29 -> 21/29, v1 page
    hit unchanged at 48/60; docs/decisions/003-docling-tables.md). Set DOCLING_TABLES_DIR to an
    empty value to build the PyMuPDF-only index. Missing sidecar files are skipped."""
    all_chunks = []
    total_skipped = 0
    removed_headers: list[dict] = []
    if docling_dir is None:
        docling_dir = os.getenv("DOCLING_TABLES_DIR", DEFAULT_DOCLING_DIR) or None
    files = [f for f in os.listdir(structured_dir) if f.endswith(".json")]

    for fname in sorted(files):
        path = os.path.join(structured_dir, fname)
        chunks, skipped = chunk_document(path, removed_headers)
        all_chunks.extend(chunks)
        total_skipped += skipped
        print(f"{fname[:-5]}: {len(chunks)} chunks ({skipped} suspicious tables skipped)")
        sidecar = os.path.join(docling_dir, fname) if docling_dir else None
        if sidecar and os.path.exists(sidecar):
            extra, flagged = chunk_docling_tables(sidecar)
            all_chunks.extend(extra)
            print(f"  + docling: {len(extra)} table chunks ({flagged} flagged tables skipped)")

    with open(output_path, "w", encoding="utf-8") as f:
        for chunk in all_chunks:
            f.write(json.dumps(chunk) + "\n")

    # Decision D4: never remove text silently. Every stripped header line is written next to the
    # chunks file, so it can be checked against the PDF.
    headers_path = os.path.join(os.path.dirname(output_path) or ".", "stripped_headers.jsonl")
    with open(headers_path, "w", encoding="utf-8") as f:
        for row in removed_headers:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    by_type = {}
    for c in all_chunks:
        by_type[c["chunk_type"]] = by_type.get(c["chunk_type"], 0) + 1

    over_limit = [c for c in all_chunks if c["token_count"] > EMBED_LIMIT]

    print(f"\nTotal: {len(all_chunks)} chunks across {len(files)} papers")
    print(f"By type: {by_type}")
    print(f"Suspicious tables skipped (not embedded): {total_skipped}")
    print(f"Running header lines removed: {len(removed_headers)} (listed in {headers_path})")
    if over_limit:
        print(f"⚠ {len(over_limit)} chunks exceed the 512-token embedding limit — check these before embedding")
        for c in over_limit[:5]:
            print(f"  {c['chunk_id']} ({c['chunk_type']}): {c['token_count']} tokens")


if __name__ == "__main__":
    chunk_all("data/extracted_structured", "data/chunks.jsonl")
