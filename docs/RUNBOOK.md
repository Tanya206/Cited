# Runbook

How to tell whether Cited is healthy, what each failure looks like, and how to fix it. Written
after a deliberate failure drill on 2026-12-08 (section 4). Numbers are measured, with the
command that produced them.

## 1. Signals

| Signal | Where | Healthy |
|---|---|---|
| Liveness and index | `GET /health` | `{"status":"ok","chunks":"3031"}` (2,771 PyMuPDF + 260 Docling, 2026-12-09). A different count means a different or partial index is loaded |
| Every request | `logs/requests.jsonl` (`REQUEST_LOG_PATH`), one JSON line: `ts`, `status`, `error`, `refusal_reason`, `support_score`, `citations`, `cited_chunk_ids`, `reranked_chunk_ids`, `usage`, `timings_ms`, `prompt_version`, `generator_model` | `status` 200 |
| Summary over a window | `python -m eval.request_report --log logs/requests.jsonl --since <UTC ISO time>` | see baselines below |
| Traces (optional) | Langfuse, only if `LANGFUSE_ENABLED=true` and keys are set | |

Read the request log by hand (PowerShell):

```powershell
Get-Content logs\requests.jsonl -Tail 20
```

```powershell
Select-String -Path logs\requests.jsonl -Pattern '"status": 5' | Select-Object -Last 10
```

## 2. Baselines (what normal looks like)

Measured on the owner's laptop (AMD, 16 logical CPUs, Windows 11), one uvicorn process,
requests one at a time.

**Local pipeline, 1,000 requests, model stubbed** (`scripts/fake_llm_server.py`, so no quota is
spent; 2026-12-08; `eval/results/load_c1_n1000_2026-12-08.report.json`):

| stage (server ms) | n | p50 | p95 | p99 |
|---|---|---|---|---|
| validate | 1,000 | 0.5 | 0.7 | 0.8 |
| retrieve (BM25 + dense + RRF) | 992 | 36.7 | 60.4 | 77.5 |
| rerank (MiniLM cross-encoder, 20 candidates) | 992 | 1,105.6 | 1,324.0 | 1,457.1 |
| support check | 992 | 0.5 | 0.8 | 0.9 |
| total without the real model | 1,000 | 1,167.3 | 1,386.0 | 1,514.8 |

Failures 0/1,000; 8 validation refusals (questions the validator rejects, by design); citation
coverage 992/992 (the stub always cites, so this proves the plumbing, not the model). Client-side
p50 was 1,451.5 ms: about 280 ms of HTTP and JSON overhead outside the server timer. During the
run a 20 s test suite also ran once, so a few samples may be inflated.

**Real model** (Groq `openai/gpt-oss-20b`, 85 answers with timings, 2026-11-24 and 2026-12-07/08,
`eval/answer_runs_v2.jsonl`): generate p50 1,101.7, p95 1,694.1, p99 2,810.8 ms; end to end
p50 2,536.4, p95 3,272.3, p99 4,516.6 ms.

**Tokens and estimated cost** (90 answers, 91 provider calls): mean 2,183.7 prompt and 410.6
completion tokens (311.7 of them hidden reasoning). At Groq's published $0.17 / $0.36 per
million input / output tokens (console.groq.com/docs/models, read 2026-12-08) that is about
$0.00052 per request, $0.52 per 1,000. Actual cost on the free tier: $0. The free tier's 200K
tokens per day allow roughly 77 answers per day.

Rerank is 95% of local latency. It is CPU-bound and scales with candidates (20) times chunk length.

## 3. Failure modes

| Symptom | Likely cause | Check | Fix |
|---|---|---|---|
| HTTP 503 with `Retry-After`; log `error: provider_rate_limit` | Groq per-minute or per-day token limit (200K tokens/day on the free tier) | `request_report` `failures_by_error`; Groq console usage | Wait for the window; the demo's rate limit caps traffic (5G). Do not add retries that multiply calls |
| HTTP 502; log `error: generation` | Provider 5xx, network failure, or the model returned no valid JSON | `error_detail` in the log line | Provider: wait or switch `LLM_BASE_URL`/`LLM_MODEL` to the fallback provider. JSON: check the prompt version |
| Server does not start; `PromptConfigError: no prompt file for version ...` | `PROMPT_VERSION` names a missing or invalid prompt file | startup log | Set `PROMPT_VERSION` back to a committed file (`prompts/answer_v1.yaml`). Fails at startup on purpose, so a bad config never serves traffic |
| `/health` chunk count is not the count of the last rebuild (3,001 on 2026-12-14; always the latest rebuild entry in `docs/CHANGES.md`) | Wrong or half-built index (`data/chroma_db`, `data/bm25_index`) | `/health`; file times of `data/`; `data/stripped_headers.jsonl` from the same build | Restore the last good copy of `data/chunks.jsonl`, `chroma_db`, `bm25_index` together; never mix them |
| Refusal rate jumps; `refusal_reason: unsupported` dominates | Generator answering from outside the evidence, or a support-check regression | `support_score` values in the log | Compare prompt version and model with the last good window |
| Refusal rate jumps; `refusal_reason: generator` dominates | Retrieval returning the wrong chunks (index), or a prompt change | `reranked_chunk_ids` for a known golden question | Run `python -m eval.run_retrieval_eval` against the golden set |
| p95 latency up, all stages | CPU contention (rerank is CPU-bound, about 1.1 s per request) | `timings_ms.rerank_ms` | Reduce concurrency, or a bigger instance |
| p95 up in `generate_ms` only | Provider slowness | `timings_ms.generate_ms` | Provider side; nothing to fix locally |

## 4. Drill: injected provider outage (postmortem)

**Summary.** On 2026-12-08 the answer provider was made to fail every request (stub in
`FAKE_LLM_MODE=500`) for about one minute. All 30 requests in that window failed with HTTP 502.
Detection, diagnosis and recovery used only the request log. Evidence:
`eval/results/drill_provider_outage_2026-12-08.requests.jsonl`.

**Timeline (UTC)**

| time | event |
|---|---|
| 10:03:39 | normal traffic: 20 requests, all 200 |
| 10:04:11 | fault injected: provider returns HTTP 500 to every call |
| 10:04:25.9 | first failed request logged: `status 502`, `error: generation`, `error_detail: "The answer provider failed: Error code: 500 ..."` |
| 10:05:09.9 | last failed request (30 of 30 failed) |
| 10:05:10 | fault removed (provider back to normal) |
| 10:05:28.4 | first successful request; next 10 all 200 |

**Detection.** One command per window shows it:

```powershell
.\venv\Scripts\python.exe -m eval.request_report --log eval\results\drill_provider_outage_2026-12-08.requests.jsonl --since 2026-12-08T10:04:11 --until 2026-12-08T10:05:10
```

`failure_rate: 1.0`, `failures_by_error: {"generation": 30}`. The windows before and after show
`failure_rate: 0.0`.

**Diagnosis.** Which stage? Retrieve and rerank have normal timings in the failing lines; only
generate fails, after about 14 ms. So the fault is downstream of our index and models.
`error_detail` carries the provider's own message: HTTP 500 from the provider, not a 429 quota
limit (that would be a 503 with `Retry-After`) and not invalid JSON.

**What went well.** Every failure was logged with its stage timings and the provider's message;
503 (quota) and 502 (provider fault) are separate; the API recovered with no restart.

**What went badly (new gaps).**
- S23: each failed request still spent about 1.1 s of CPU on rerank before calling the dead
  provider. Under real traffic an outage costs full CPU while returning nothing. Fix: a circuit
  breaker that fails fast for N seconds after M consecutive provider failures.
- S24: `/health` kept answering `ok` during the outage. Deliberate: a liveness check that
  depends on a third party makes the orchestrator restart a healthy container in a loop. The
  provider's state belongs in the failure-rate signal, not in liveness. Documented, not changed.

**Second drill: bad configuration deploy.** `PROMPT_VERSION=answer_v9` (no such file): the
server refuses to start with `PromptConfigError: no prompt file for version 'answer_v9'`, so a
bad prompt config never serves traffic. A container platform will show the failed health check
and keep the previous version running.

## 5. Routine operations

- **Rotate the provider key:** create a new key in the provider console, set `LLM_API_KEY` in
  the host's environment (never in a file in the repo), restart, confirm `/health` and one
  `/answer`, then revoke the old key.
- **Change prompt:** add `prompts/answer_v2.yaml` (never edit v1), set `PROMPT_VERSION`, restart;
  every log line and eval result records the version.
- **Turn the support check off** (incident only): `SUPPORT_MIN_SCORE=0`.
