"""Public-demo protections (workstream 5G): rate limit, daily cap, no PDF serving."""

from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import routes
from app.core.paper_links import source_url
from app.core.rate_limit import RateLimiter

CHUNK = {
    "chunk_id": "2002.05709v3_c0001",
    "doc_id": "2002.05709v3",
    "page_number": 3,
    "chunk_type": "body_text",
    "text": "SimCLR uses a contrastive loss over augmented views of the same image.",
}


class Clock:
    def __init__(self, now: float) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


def test_per_minute_limit_blocks_then_recovers():
    clock = Clock(1_000_000.0)
    limiter = RateLimiter(per_minute=2, daily_cap=0, clock=clock)
    assert limiter.check("a")[0] and limiter.check("a")[0]
    allowed, retry_after, reason = limiter.check("a")
    assert not allowed and reason == "per_minute" and 1 <= retry_after <= 61
    assert limiter.check("b")[0]  # another client has its own window
    clock.now += 61
    assert limiter.check("a")[0]


def test_daily_cap_counts_all_clients_and_resets_at_utc_midnight():
    clock = Clock(1_765_000_000.0)  # some UTC day
    limiter = RateLimiter(per_minute=0, daily_cap=2, clock=clock)
    assert limiter.check("a")[0] and limiter.check("b")[0]
    allowed, retry_after, reason = limiter.check("c")
    assert not allowed and reason == "daily_cap" and 0 < retry_after <= 86_401
    clock.now += retry_after
    assert limiter.check("c")[0]


def test_limits_are_off_by_default(monkeypatch):
    monkeypatch.delenv("RATE_LIMIT_PER_MINUTE", raising=False)
    monkeypatch.delenv("DAILY_ANSWER_CAP", raising=False)
    limiter = RateLimiter.from_env()
    assert all(limiter.check("a")[0] for _ in range(500))


def _api(monkeypatch, calls: list) -> TestClient:
    def retrieve(*_args, **_kwargs):
        calls.append("retrieve")
        return [CHUNK]

    monkeypatch.setattr(routes, "hybrid_retrieve", retrieve)
    monkeypatch.setattr(
        routes, "generate_cited_answer", lambda q, chunks, usage: (CHUNK["text"], [CHUNK["chunk_id"]], False)
    )
    app = FastAPI()
    app.include_router(routes.router)
    app.state.services = SimpleNamespace(
        collection=None,
        embed_model=None,
        bm25_retriever=None,
        chunk_id_map=[CHUNK],
        reranker=SimpleNamespace(rerank=lambda query, candidates, top_k: candidates[:top_k]),
    )
    return TestClient(app)


def test_rate_limited_request_gets_429_before_any_retrieval(monkeypatch):
    calls: list = []
    monkeypatch.setattr(routes, "_limiter", RateLimiter(per_minute=1, daily_cap=0))
    client = _api(monkeypatch, calls)
    assert client.post("/answer", json={"query": "What does SimCLR use?"}).status_code == 200
    second = client.post("/answer", json={"query": "What does SimCLR use?"})
    assert second.status_code == 429
    assert int(second.headers["retry-after"]) >= 1
    assert calls == ["retrieve"]  # the rejected request did no work


def test_demo_mode_serves_no_pdfs_and_links_to_arxiv(monkeypatch):
    monkeypatch.setenv("SERVE_PDFS", "false")
    monkeypatch.setattr(routes, "_limiter", RateLimiter(per_minute=0, daily_cap=0))
    client = _api(monkeypatch, [])
    body = client.post("/answer", json={"query": "What does SimCLR use?"}).json()
    citation = body["citations"][0]
    assert citation["paper_path"] is None and citation["highlight_path"] is None
    assert citation["source_url"] == "https://arxiv.org/abs/2002.05709v3"
    # Not a corpus paper, so no recorded title: the display name falls back to the doc ID.
    assert citation["paper_title"] == "2002.05709v3"
    assert client.get("/papers/2002.05709v3").status_code == 404
    assert client.get(f"/evidence/{CHUNK['chunk_id']}/highlight").status_code == 404


def test_local_mode_still_gives_pdf_paths(monkeypatch):
    monkeypatch.delenv("SERVE_PDFS", raising=False)
    monkeypatch.setattr(routes, "_limiter", RateLimiter(per_minute=0, daily_cap=0))
    citation = _api(monkeypatch, []).post("/answer", json={"query": "What does SimCLR use?"}).json()["citations"][0]
    assert citation["paper_path"] == "/papers/2002.05709v3#page=3"


def test_source_url_finds_arxiv_ids_inside_file_names_only():
    assert source_url("Reference 15 2023_Segment_Anything_2304.02643v1") == "https://arxiv.org/abs/2304.02643v1"
    assert source_url("2025362135") is None
    assert source_url("macqueen") is None
