# 5D walkthrough: observability, citation support, load and failure drill

What changed in workstream 5D, why, and the commands to see it yourself. Part 1 (PR #10)
added per-stage timings and token usage to `/answer`. Part 2 (branch `ws/5d-finish`, 2026-12-08)
is below.

## 1. A valid citation is not evidence (gap S20)

**Problem.** The API checked that every cited chunk ID was one of the 6 reranked chunks. On
2026-12-07 the NeRF probe (nothing about NeRF in the corpus) got a fluent answer from the
model's own memory, with two valid IDs pointing at unrelated chunks. The ID check passed.

**What we measured** (`python -m eval.support_eval`, no LLM calls). Two ways to ask "does the
cited text say this?":

- an NLI model (`nli-deberta-v3-xsmall`, 283 MB): does chunk text *entail* each answer sentence?
- lexical support: what share of each sentence's content words appear in the cited text, and
  is every number in the sentence actually in the cited text?

Scored against 80 golden answers whose faithfulness the Ragas judge had rated:

| | good answers wrongly flagged (n=61) | bad answers caught (n=4) | NeRF caught | time |
|---|---|---|---|---|
| NLI, short premises | 46 | 4 | yes | 3.8 s |
| lexical, threshold 0.4 | 0 | 2 | yes | under 1 ms |

The NLI model is useless here: it is trained on short everyday sentence pairs, not table rows
and terse numeric answers. Lexical wins on every column except catching meaning errors.

**Decision.** Lexical at 0.4 (`app/core/support.py`, ADR 002). Below the threshold the API
answers with the standard refusal and `refusal_reason: "unsupported"`.

**Honest limits.** It catches invented numbers and answers from outside knowledge. It does not
catch an answer that reuses the chunk's words with the wrong meaning (G107, G46 pass). Three
rules (thousands separators, `120k`, differences like "11.9 points higher") were added after
reading these answers, so "0 of 61" is in-sample; the 5F table answers are the out-of-sample test.

See it:

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_support.py
```

```powershell
.\venv\Scripts\python.exe -c "from app.core.support import lexical_support as s; print(s('DINO reaches 86.5 mAP.', ['DINO ViT-B/8 85.5 mAP'])['sentences'])"
```

The second command shows `missing_numbers: ['86.5']`: the number is not in the evidence, so
the score is 0.

## 2. Every request leaves a record

`app/core/request_log.py` writes one JSON line per `/answer` request to `logs/requests.jsonl`,
including failures (status, error type), refusal reason, support score, cited and reranked
chunk IDs, tokens and stage timings. Langfuse remains optional and is now off by default (it
was on in code but off in `.env.example`, gap M4). Validation refusals are now traced and
labelled too (gap M3).

`python -m eval.request_report --log logs/requests.jsonl` turns the log into the Phase 4
numbers: latency percentiles per stage, failure rate, refusal rate by reason, citation
coverage, tokens and estimated cost.

## 3. Load run without spending the quota

The 1,000-request run must not spend the Groq quota (200K tokens/day is about 77 answers).
`scripts/fake_llm_server.py` is a stand-in OpenAI-compatible server: it reads the chunk IDs in
the prompt and returns a cited answer. Everything else is real: HTTP client, JSON parsing,
citation validation, support check. Then the real model's latency is added from the 85 real
Groq answers.

Result (full table in `docs/RUNBOOK.md` section 2): local pipeline p50 1.17 s, p99 1.51 s, of
which rerank is 1.11 s; real model generate p50 1.10 s; end to end p50 2.54 s, p95 3.27 s.
Estimated cost $0.52 per 1,000 requests at paid-tier prices; $0 on the free tier.

Run it yourself (three terminals):

```powershell
.\venv\Scripts\python.exe scripts\fake_llm_server.py --port 9999
```

```powershell
$env:LLM_BASE_URL="http://127.0.0.1:9999/v1"; $env:LLM_API_KEY="fake-local"; $env:REQUEST_LOG_PATH="logs\my_load.jsonl"; .\venv\Scripts\python.exe -m uvicorn app.main:app --port 8765
```

```powershell
.\venv\Scripts\python.exe scripts\load_test.py --requests 50 --out logs\my_load_client.jsonl; .\venv\Scripts\python.exe -m eval.request_report --log logs\my_load.jsonl
```

Interview point: the bottleneck is the cross-encoder, not the LLM call and not the vector
search. At 100x traffic the first moves are fewer rerank candidates (20 to 10, measured against
the golden set first), batching, or a GPU; the vector store is not the problem at 2,771 chunks.

## 4. Failure drill

See `docs/RUNBOOK.md` section 4.
