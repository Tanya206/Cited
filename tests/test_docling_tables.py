"""Docling tables are additional, flagged when unreliable, and never shift existing chunk IDs."""

import json

from app.core.chunking import chunk_docling_tables
from scripts.docling_tables import table_flags

RESULTS = [["Method", "Top-1", "Top-5"], ["SimCLR", "69.3", "89.0"], ["BYOL", "74.3", "91.6"]]


def test_clean_results_table_is_embedded():
    assert table_flags(RESULTS)["embed"] is True


def test_known_docling_failure_modes_are_flagged():
    side_by_side = [["Method", "Top-1", "Method", "Top-1"], ["A", "1.0", "B", "2.0"], ["C", "3.0", "D", "4.0"]]
    collapsed = [["Method", "Scores"], ["A", "69.3 89.0"], ["B", "74.3 91.6"]]
    pseudocode = [["Algorithm 1"], ["for each batch do"], ["return encoder"]]
    assert table_flags(side_by_side)["duplicate_header"] and not table_flags(side_by_side)["embed"]
    assert not table_flags(collapsed)["embed"]
    assert not table_flags(pseudocode)["embed"]


def test_sidecar_tables_become_separate_d_series_chunks(tmp_path):
    sidecar = {"doc_id": "2006.07733v3", "source": "docling", "tables": [
        {"page_number": 6, "caption": "Table 1: Linear evaluation.", "markdown": "Table 1: Linear evaluation.\n\n| a | b |\n|---|---|\n| 1 | 2 |",
         "flags": {"embed": True}},
        {"page_number": 7, "caption": "", "markdown": "| x |\n|---|\n| y |", "flags": {"embed": False}},
    ]}
    path = tmp_path / "2006.07733v3.json"
    path.write_text(json.dumps(sidecar), encoding="utf-8")
    chunks, skipped = chunk_docling_tables(str(path))
    assert skipped == 1 and len(chunks) == 1
    chunk = chunks[0]
    assert chunk["chunk_id"] == "2006.07733v3_d000" and chunk["table_source"] == "docling"
    # Docling's markdown already starts with the caption; the chunk carries it exactly once.
    assert chunk["text"] == "Table 1: Linear evaluation.\n\n| a | b |\n|---|---|\n| 1 | 2 |"
