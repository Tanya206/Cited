from app.core import retrieval

# The instruction text bge-small-en-v1.5 was trained with for retrieval queries (model card).
BGE_QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "


class _RecordingModel:
    def __init__(self) -> None:
        self.inputs: list[str] = []

    def encode(self, texts, normalize_embeddings=False):
        self.inputs.extend(texts)
        assert normalize_embeddings, "cosine search in Chroma expects unit-length query vectors"

        class _Vec:
            def tolist(self):
                return [[0.0]]

        return _Vec()


def test_query_instruction_is_the_bge_text() -> None:
    assert retrieval.QUERY_INSTRUCTION == BGE_QUERY_INSTRUCTION


def test_embed_query_prepends_the_instruction() -> None:
    # A configuration invariant gets a direct test, not only the retrieval gate: after S27 the
    # gate saw this break as one question on the synthetic corpus (vector@6 29 -> 28), exactly at
    # its tolerance, so it passed (2026-12-13). This test fails on any change to the prefix.
    model = _RecordingModel()
    retrieval.embed_query("what is the mIoU?", model)
    assert model.inputs == [BGE_QUERY_INSTRUCTION + "what is the mIoU?"]
