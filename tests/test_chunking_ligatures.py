import json

from app.core.chunking import chunk_docling_tables, chunk_document


def test_chunk_document_folds_ligatures_into_chunk_text(tmp_path) -> None:
    # S27: text enters the index with plain letters, so BM25 and the embedder can match "fine".
    doc = {
        "doc_id": "lig",
        "pages": [
            {
                "page_number": 1,
                "body_text": "We ﬁne-tune the classiﬁer eﬃciently at 280² pixels.",
                "tables": [],
                "captions": [{"text": "Figure 1: Inﬂuence of depth.", "refers_to": "figure", "number": 1}],
            }
        ],
    }
    path = tmp_path / "lig.json"
    path.write_text(json.dumps(doc), encoding="utf-8")

    chunks, _ = chunk_document(str(path))
    texts = [chunk["text"] for chunk in chunks]

    assert texts == ["We fine-tune the classifier efficiently at 280² pixels.", "Figure 1: Influence of depth."]


def test_docling_sidecar_tables_are_folded_too(tmp_path) -> None:
    sidecar = {
        "doc_id": "lig",
        "tables": [
            {
                "page_number": 2,
                "flags": {"embed": True},
                "caption": "Table 1: Eﬀect of ﬁne-tuning.",
                "markdown": "| Method | Eﬃciency |\n|---|---|\n| ours | 0.9 |",
            }
        ],
    }
    path = tmp_path / "lig.json"
    path.write_text(json.dumps(sidecar), encoding="utf-8")

    chunks, skipped = chunk_docling_tables(str(path))

    assert skipped == 0
    assert "Effect of fine-tuning" in chunks[0]["text"]
    assert "Efficiency" in chunks[0]["text"]
    assert not any("ﬀ" <= character <= "ﬆ" for character in chunks[0]["text"])
