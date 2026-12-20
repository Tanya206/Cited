# Changes

Append-only log. One entry per approved change, newest at the bottom.
Each entry: date, what changed, why, how it was verified, numbers before and after,
alternatives rejected. Numbers are only those produced by a command that was actually run.

---

## 2026-11-13: Workstream 0 audit (read-only, no files changed)

**What:** audit of the local repo and the published GitHub state against `CLAUDE.md`.

**Verified (command or source in brackets):**
- `python -m pytest -q`: 18 passed (local venv, Python 3.14.6).
- `python -m eval.validate_golden`: 68 items, 0 structural errors, 0 pending evidence.
  Split: 60 answer, 7 refusal, 1 clarification (read from `eval/golden_dataset.json`).
- Git history key scan (`git log --all -S` for `gsk_`, `sk-`, `sk-lf-`, `pk-lf-`, `AIza`, `hf_`):
  no keys. The single `sk-` hit is the word "hyperparam-eter" in `eval/EVIDENCE_REVIEW.md`.
- Extraction fixes are present in `app/ingestion/extract.py`: Roman-numeral captions
  (`CAPTION_RE`, `parse_caption_number`), overlap rule (`overlap_fraction`,
  `TABLE_BLOCK_INSIDE_RATIO = 0.8`, only non-suspicious tables remove body text),
  `header_is_numeric` check.
- Reranked retrieval numbers, computed from `eval/baseline_before_docling.json` (n=60,
  hybrid top 20 reranked to top 6, file dated 2026-11-12): doc hit 0.95, page hit 0.80,
  doc MRR 0.8283, page MRR 0.5419. Hybrid top 20 for comparison: page hit 0.9333.
  This is not a like-for-like comparison (k=20 vs k=6); hybrid@6 has not been measured.

**Disagreements with the brief or docs:**
- GitHub Actions has failed on every run checked (Sept to 12 Nov). It fails at
  `pip install -r requirements.txt`, so pytest never runs in CI. Probable cause (not confirmed,
  log needs auth): CI uses Python 3.11, local venv is 3.14, pins resolved on 3.14.
- `requirements.txt` is not a full lock: it contains ranges (ragas, langfuse, streamlit,
  pytest, openai).
- `eval.validate_golden` always reads `data/chunks.jsonl`, which CI does not have.
  `docs/EVALUATION.md` says CI runs it without the corpus; that is not true.
- `eval/answer_runs.jsonl` (60 answers, 3 Nov) and `eval/ragas_results.json` (5 items, 5 Nov)
  exist locally but predate the 12 Nov rebuild and record no model, prompt or config. Not citable.
- `eval/collect_answer_runs.py` calls `/answer` with `retrieve_k=50, rerank_k=12`;
  the API default and the baseline use 20 / 6.
- Recent commits went directly to `main`.
- GitHub repo: public, no description, no topics, no licence.

**Not in the brief:** RRF uses `k=10` (not the common 60) with no recorded reason;
`_request_payload` retries on any exception including HTTP 429 and the API returns 502 for
provider errors; Langfuse defaults to enabled in code but disabled in `.env.example`;
validation refusals and evidence refusals share one `refused` flag; `groq` and `pdfplumber`
are pinned but never imported; empty `Dockerfile`, `docker-compose.yml`,
`app/ingestion/ingest.py`; `extract_figures` is unused; a stale worktree
`Cited.worktrees/update-extract-py-table-extraction-logic` exists.

**Hardware (for local-model decisions):** AMD Ryzen 7 7735U, about 16 GB RAM (15.2 GB usable),
integrated AMD Radeon graphics, no CUDA GPU.

---

## 2026-11-13: Session protocol (branch `chore/session-protocol`)

**What:** added this file and `docs/STATUS.md`; added `CLAUDE.md` to `.gitignore`.

**Why:** `CLAUDE.md` requires a change log and it did not exist; the audit findings existed only
in a chat transcript. `STATUS.md` holds the current state and next step so any session can
resume from it. `CLAUDE.md` contains the owner's personal background and stays out of the
public repo.

**Verified:** `git diff main --stat` shows only `.gitignore`, `docs/CHANGES.md`,
`docs/STATUS.md`; `python -m pytest -q` unchanged (18 passed).

**Numbers:** none affected. Docs only.

**Alternatives rejected:** keeping handoff notes in `CLAUDE.md` (it is the brief, not a log,
and it is not committed); GitHub Issues or a project board (extra overhead, and the assistant
cannot write to GitHub).

---

## 2026-11-14: Workstream 0 re-audit against the revised CLAUDE.md (read-only)

**Verified (commands run 2026-11-14):**
- `python -m pytest -q`: 18 passed. `python -m eval.validate_golden`: 68 items, 0 errors, 0 pending.
- Key scan over all revisions (10 prefixes plus a key-shape regex): no keys. The only prefix
  hits are the pattern names written in this file on 2026-11-13. `.env` never committed.
- Section 4 claims confirmed from `data/`: 14 captions in `2007.09990v1`; 16 of 44 papers detect
  zero tables; 2,771 chunks (2,209 body, 538 caption, 24 table); 8 tables flagged only by
  `header_is_numeric`, 4 of them DEC (`1511.06335v2`); overlap fix at `extract.py:450-459`.
- New fact: PyMuPDF detected 178 tables, 155 (87%) flagged suspicious, 23 usable.
- Not verifiable: SimCLR +970 words and the 38 deleted blocks (no pre-fix extraction saved).
- CI still fails at `pip install`, including on merged PR #4 (run 43467098245).

Full gap list with evidence: `docs/GAPS.md`.

## 2026-11-18: G1 ratified

The owner ratified the Definition of Done (`docs/DEFINITION_OF_DONE.md`) with two additions:
H2 and M1 are fixed inside 5A, and the retrieval comparison ladder runs first in 5B.
Owner answers: end date 2026-11-19; hardware Ryzen 7 7735U, about 16 GB RAM, no CUDA GPU;
D3 confirmed; public deployment on AWS is must-have; no PDFs served publicly; rederive skill
files ignored; NVIDIA NIM as judge candidate with a different free provider for the generator;
MIT licence for the code.

---

## 2026-11-18: Workstream 5A, hygiene (branch `ws/5a-hygiene`)

Walkthrough with commands: `docs/walkthrough/5a-hygiene.md`.

### Decision: one Python version (3.14) and a real lock file (fixes H1)
- **Problem:** every CI run failed at install. Reproduced with a Linux/3.11 pip dry run:
  `No matching distribution found for numpy==2.5.2` (numpy 2.5 has no 3.11 wheels). The old
  `requirements.txt` differed from the working venv on 39 versions, lacked 41 installed
  packages, had ranges for 5 direct deps, and never declared PyStemmer (imported at
  `app/core/bm25_index.py:12`). `pip check` in the venv: Pillow 13.0.0 and pyarrow 26.0.0
  violate streamlit 1.65 (`<13`, `<26`).
- **Options:** (a) CI on 3.14 with a lock frozen from the tested venv; (b) move local and CI
  to 3.13, where every package has wheels, and re-resolve; (c) keep 3.11 in CI and re-resolve
  older versions. (c) means testing a different environment than the one we run; (b) costs a
  new venv and a re-test of everything on the last day before the end date.
- **Decision:** (a). Lock = `pip freeze` of the venv minus unused `groq`, `pdfplumber`,
  `pdfminer.six`, `pypdfium2`, `cryptography`, `cffi`, `pycparser`, plus `watchfiles` (needed
  on Linux). Pillow 12.3.0 and pyarrow 25.0.1. CPU-only torch in CI via the PyTorch index.
- **Verification:** `pip check` -> "No broken requirements found". Lock equals venv for all
  163 pins. Linux/CPython 3.14 dry-run resolution succeeds; everything except scikit-network
  has a cp314 wheel. Unused packages uninstalled from the venv; all modules still import and
  the tests pass.
- **Invalidates:** nothing measured. **Risk:** scikit-network 0.33.5 builds from source in
  CI; unproven until the first run after push. Fallback: option (b).

### Decision: golden validator `--structure-only` for CI
- **Problem:** `eval/validate_golden.py` always read `data/chunks.jsonl`, absent in CI.
- **Options:** drop the CI step; skip silently when the file is missing; explicit flag.
  A silent skip would hide a misconfigured local run, so: explicit flag.
- **Verification:** both modes report 68 items, 0 errors; 4 new tests (duplicate ID,
  evidence outside expected pages, empty quote, valid file). A clean export of the branch with
  no `data/` folder: 34 passed, structure check 0 errors.

### Decision: escape model output in the UI (fixes H2)
- **Problem:** `frontend/streamlit_app.py:51` rendered the answer with `unsafe_allow_html=True`.
- **Options:** drop the styled card and use plain `st.markdown` (Markdown still renders links
  and images from model output); escape into the card. Escaping keeps the design and renders
  nothing from the model.
- **Verification:** `tests/test_render.py` runs the real app with
  `<img src=x onerror="alert(1)">` as the answer; the card contains `&lt;img ...` as text.

### Decision: retry only JSON-mode rejections; 503 + Retry-After on 429 (fixes M1)
- **Problem:** `generation.py` retried any exception without JSON mode. Measured on `main`
  with a scripted 429: 2 provider calls and the error "failed after a JSON retry"; API 502.
- **Options:** keep one broad retry; retry only HTTP 400 and map 429 to 503. Only a 400 means
  JSON mode was rejected; retrying a 429 or 5xx cannot help.
- **Verification:** 5 tests in `tests/test_provider_errors.py`: 429 -> 1 call and
  `retry_after=7`; 400 -> second call without `response_format`; 500 -> 1 call; API 503 with
  `Retry-After: 7` and the provider message in the body (parsed by
  `eval/collect_answer_runs.py`); other failures 502.
- Note: the OpenAI SDK itself still retries 429s up to 2 times by default. Revisit in 5B when
  the provider is chosen.

### Decision: tests for the extraction fixes (M9)
- Moved the block filter and the header check into `remove_table_blocks` and
  `is_header_numeric`. **Verification of no behaviour change:** all 44 papers re-extracted
  into a scratch folder; JSON identical to `data/extracted_structured` (crop paths aside).
  Indexes not touched (no G3). Mutation check: restoring "any table deletes text" fails
  `test_suspicious_table_never_removes_body_text`.

### Other changes
- Removed empty `Dockerfile`, `docker-compose.yml`, `app/ingestion/ingest.py`; dead
  `extract_figures`; unused `DEFAULT_MODEL` and `os` import.
- `scripts/audit_overlap.py` imports `overlap_fraction` from `extract.py`; reports 30
  partially overlapping blocks, all kept in the body.
- MIT `LICENSE`. `.gitignore`: `.agents/`, `.claude/`, `skills-lock.json`.
- README install line uses the lock.

**Numbers:** tests 18 -> 34 passed. `pip check` 2 conflicts -> 0. Retrieval baseline
unchanged (no index rebuilt).

---

## 2026-11-18: Plan changes from the owner (after 5A merged as PR #5)

- First green CI run: commit 548832a (`ws/5a-hygiene`). scikit-network built from source on
  Linux / Python 3.14, so risk S3 is closed.
- End date 2026-11-19 dropped; scope is not cut for a date. New date to be estimated from the
  measured pace after 5C and the retrieval ladder.
- Rule 11 amended in `CLAUDE.md` (local file): AWS hosting allowed within the owner's free
  trial, with a billing alarm and budget cap; terms and instance size verified and cited
  before 5G. DoD deployment line updated to match.
- Judge: NVIDIA NIM (owner has an account; key goes in the local `.env` only, never in chat).
  One other free provider surveyed for the generator. Only the 5-item pilot runs until the
  owner approves more (G2).

---

## 2026-11-18: Workstream 5C, prompts as versioned configuration (branch `ws/5c-prompts`)

ADR: `docs/decisions/001-prompts-as-versioned-config.md`. Walkthrough:
`docs/walkthrough/5c-prompts.md`.

### Decision: prompt in `prompts/answer_v1.yaml`, loaded by `app/core/prompts.py`
- **Problem:** prompt, repair prompt, refusal and evidence format were f-strings in
  `app/core/generation.py`; no result recorded which prompt produced it.
- **Options:** Python constants module; YAML file in git with a loader; hosted prompt
  registry (Langfuse/LangSmith). Constants do not force a new version on edit; a registry adds
  a network dependency and a second source of truth. Chosen: YAML + loader.
- **Verification:** answer and repair prompts snapshotted from the old code (2c61b69) match the
  new rendering byte for byte, including `$`, braces and the 24,000-character cap (2 of 4
  filler chunks kept in both). One-word mutation fails 2 tests. Prompt tests pass on a CRLF
  copy. Suite 34 -> 40 passed.
- **Invalidates:** nothing; the model receives identical text.

### Decision: record prompt version and hash everywhere a result is produced
- `/answer` response (`prompt_version`, `prompt_sha256`; `null` when validation rejected the
  question), Langfuse metadata and output, `eval/answer_runs.jsonl`, `eval/ragas_results.json`
  (with item `id`). `run_ragas.py` now passes only scored fields to Ragas.
- **Verification:** 6 tests in `tests/test_prompt_version_recorded.py`; Ragas 0.3.9
  `SingleTurnSample` accepts the filtered fields; the real app starts offline on the full index
  (2,771 chunks) and answers a validation-rejected question with `prompt_version: null`. Suite
  46 passed.
- Old answer runs keep `prompt_version: null` (not relabelled).

### Other
- `PROMPT_VERSION=answer_v1` in `.env.example`; `pyyaml==6.0.3` declared in `requirements.in`
  (already in the lock).
- Provider research: `docs/research/llm-providers.md` (NVIDIA trial terms: evaluation only, not
  production; prompts and outputs may be used to improve NVIDIA products).
- Measured pace (git reflog and commit times): 5C ran 16:40 to about 16:55 on 2026-11-18,
  including the NVIDIA research, against a half-day estimate. 5A ran 14:37 to 15:06 against
  one day. These are assistant wall-clock times; owner review time is extra.

---

## 2026-11-18/19: Workstream 5B part 1, golden v1 and the retrieval ladder (branch `ws/5b-eval`)

Walkthrough: `docs/walkthrough/5b-eval.md`. No LLM calls.

### Decision: freeze golden v1
- **Problem:** 5B task 7 requires a frozen v1; the baseline was measured on
  `eval/golden_dataset.json` (last changed 2026-11-07, baseline 2026-11-12).
- **Options:** rename the file (a tracked-file deletion, gate G4, and breaks five scripts'
  defaults); byte copy to `eval/golden_v1.json` pinned by a hash. Chosen: copy plus hash.
- **Verification:** `cmp` identical; content SHA-256 `e55b4060...` pinned in
  `tests/test_golden_v1_frozen.py`; `validate_golden --dataset eval/golden_v1.json` 0 errors.

### Decision: ladder design
- **Problem:** H4. Nobody knew what each retrieval component adds; the only reranked number
  (k=6) had been compared with a k=20 number.
- **Options:** report point metrics per configuration; or paired per-item comparison with a
  significance test. Chosen: both, at the same k and the same 20-candidate pool, because with
  n=60 a single question is 1.7 points.
- **Design notes:** rerank at k=6 calls the served reranker with `top_k=6` (its table
  promotion depends on `top_k`). Exact McNemar for page-hit changes; paired bootstrap (10,000
  resamples, seed 0) for page-MRR change. `hybrid_retrieve(expand=...)` added; served default
  unchanged.
- **Verification:** reproduces `eval/baseline_before_docling.json` item by item (60 items,
  0 mismatches) for hybrid@20 and rerank@6; two runs gave identical results; tests 46 -> 55.

### Results (golden v1, n=60, commit 68c2c6c, 2026-11-19)
- Page hit @6: vector 41, BM25 42, hybrid 50, + expansion 50, + rerank 48 (of 60).
- Hybrid vs vector @6: 11 gained / 2 lost, p=0.022. Hybrid vs BM25 @6: 10/2, p=0.039,
  page-MRR change +0.100 [95% CI +0.014, +0.184]. Not significant after Bonferroni over 10
  comparisons (threshold 0.005).
- Rerank @6: 2 gained (G18, G42), 4 lost (G01, G14, G41, G48), p=0.69; page MRR +0.039
  [-0.065, +0.143]; doc hit 59 -> 57.
- Expansion fires on 1 of 60 questions (G07): untested.
- **Invalidates:** nothing. The claim "reranking improves retrieval" is not supported by v1 and
  must not be made.

### Measured pace
- 5B part 1: 23:53 to 00:05 (12 minutes, including two 3-minute ladder runs).

---

## 2026-11-19: Workstream 5B part 2 (branch `ws/5b-eval-2`), no LLM calls

Walkthrough: `docs/walkthrough/5b-eval.md` (part 2). Review: `eval/GOLDEN_REVIEW.md`.

### Decision: golden v2
- **Problem:** 5B task 7. All 60 answerable v1 items reviewed against the indexed text.
- **Found:** 2 of 4 baseline page misses were label errors (G03, G26); G59 ambiguous between two
  tables (BSDS300 0.58 vs BSDS500 0.57, captions read from the PDF); 4 reference answers claim
  more than their quotes (G02, G08, G18, G37); 3 wrong categories; 3 title-answerable items.
- **Options:** edit v1 (breaks the frozen baseline); v2 copy with declared fixes. Chosen: v2;
  each change listed in `changed_in_v2`; a test fails if any v1 item changes undeclared.
- **New items (33):** written from the extracted text and PDFs without an LLM; every quote passes
  `validate_golden --dataset eval/golden_v2.json` (101 items, 0 errors). Refusal items checked
  for absence by searching the index.
- **Invalidates:** nothing in v1. v1 and v2 numbers are never compared directly.

### Decision: (doc, page) pairs for multi-paper items
- **Problem:** `expected_pages` is not tied to a paper; for G41-G45 a page from the wrong paper
  counted as a page hit (now pinned by a test).
- **Options:** fix `score_query` for all items (changes v1 numbers); opt-in `expected_locations`
  used only by v2. Chosen: opt-in.

### Results (no LLM, commit bb4cf42)
- v2 ladder (n=90): page hit @6 vector 63, BM25 66, hybrid 76, +expansion 76, +rerank 74.
  Hybrid vs vector @6 15/2 (p=0.002). Rerank @6 3/5 (p=0.73).
- Tables (n=26): hybrid@6 26/26. Retrieval is at ceiling for tables (gap S9).
- Unnamed paraphrases (n=6): right paper at rank 1 in all 6 (wording bias noted).
- Expansion (n=5): first page rank better for G125 and G126, unchanged elsewhere.

### Decision: generator stays on Groq; judge on NVIDIA NIM
- Evidence and citations in `docs/research/llm-providers.md` (read 2026-11-19). Cerebras needs a
  card (rule 11); Gemini free may not serve EEA users and allows human review of prompts; NIM
  terms allow evaluation only.

### Fixes
- H3: collector uses the served 20/6 and records generator model, prompt, k, dataset hash, date.
- S5: `run_ragas.py` refuses a partial `RAGAS_*` configuration.
- M5: `run_ragas.py` rewritten: resumable per (item, metric), records judge, embedding model,
  calls and tokens; refused answers listed, not silently dropped.
- Bug in my own tooling: the ladder summary title was hard-coded to "golden v1"; fixed, test
  added, v2 re-run (identical numbers).
- Incident: `ollama --version` auto-started the Ollama app and server; both processes stopped.

**Tests:** 55 -> 67 passed.

---

## 2026-11-19: Workstream 5B pilot (branch `ws/5b-pilot`), gate G2 approved by the owner for 5 items

Report: `eval/results/ragas_pilot_2026-11-19.md`.

### Decision: return provider token usage from /answer
- **Problem:** generation discarded the provider's usage numbers, so the pilot could not
  measure generator cost (including reasoning tokens).
- **Options:** estimate from character counts; read usage from the provider response.
  Chosen: provider usage, summed over the answer and repair calls, returned by `/answer`, in the
  trace output, and saved per answer run. Test: usage summed across a repair.

### Bugs found by the pilot
- Port 8000 is also used by a Docker container on the owner's laptop. The first health check
  reached it; no questions were sent to it. Local runs now use port 8765 and check `/health`.
- `collect_answer_runs` read Groq's "try again in 60ms" as 60 minutes. Fixed (units parsed,
  Retry-After preferred, waits round up), tests added. An old test expected rounding down;
  updated with the reason.
- The owner's `RAGAS_BASE_URL` lacked `/v1` because my provider note split base and path.
  The note now gives the full value; `run_ragas` names `RAGAS_BASE_URL` on a 404. The owner fixed
  `.env`.

### Decision: judge = nvidia/nemotron-3-ultra-550b-a55b
- **Problem:** the planned judge, mistral-large-4, timed out (no score in 180 s).
- **Options:** raise the timeout; pick a faster model by measurement. A 6-model probe and a
  re-run with 4,096 output tokens: nemotron-3-ultra 16 s and valid JSON; gemma-4-31b 44 s and
  valid JSON; kimi and glm timed out; mistral-large and nemotron-lightning ran out of tokens.
- **Head-to-head:** faithfulness identical on 5/5 items (4 at ceiling). G09 checked by hand:
  both judges correctly caught the one unsupported statement.
- **Chosen:** nemotron-3-ultra as the main judge; gemma-4-31b as the second judge for an
  agreement check. Owner to set `RAGAS_MODEL` in `.env` (G5).

### Measured
- Generator: 2,830 tokens per answer (mean of 5), 69% of output is reasoning, 0 repair calls.
- Judge: 10 calls and 21,504 tokens per item for all four metrics; about 2 minutes per item.
- Full run (90 items): about 255K Groq tokens (about 1.3 days at 200K/day), 900 judge calls,
  about 1.94M judge tokens, about 3 hours.
- Spend: Groq 14,151 tokens; NIM about 136K tokens plus one timed-out run.

**Tests:** 67 -> 70 passed.

---

## 2026-11-24: 5D part 1, latency instrumentation (branch `ws/5d-instrument`, stacked on `ws/5b-pilot`)

Owner approved: instrument first, then collect the 90 v2 answers, with two conditions: rate-limit
waits and retries recorded separately and kept out of generate latency, and the results caveat
stating the sequential load, N and hardware. The 1,000-request no-LLM latency run stays separate.

### Decision: one provider attempt per call
- **Problem:** the OpenAI SDK retries 429 and 5xx twice inside the call with its own backoff, so a
  server-side generate timing would silently include rate-limit waits (gap S4).
- **Options:** keep SDK retries and accept mixed timings; turn them off and retry only in clients,
  where waits are timed. Chosen: `max_retries=0`.
- **Trade-off:** a transient provider 5xx now fails the live request at once (gap S18, 5G).
- **Verification:** test asserts `client.max_retries == 0`.

### Decision: where each second is recorded
- Server: `/answer` returns `timings_ms` (validate, retrieve, rerank, generate, total) for the
  attempt that succeeded; also in the trace output.
- Client (`collect_answer_runs`): attempts, rate-limit waits and seconds, error retries and backoff
  seconds, time lost on failed attempts, and the successful request's wall time, each separate.
  A suggested wait above 900 s (a daily cap) stops the run; everything collected is kept.
- Every record carries the load profile (sequential, local single-process server, platform).
- `eval/latency_report.py`: nearest-rank p50/p95 per stage and for tokens, p99 only at n >= 1000,
  waits reported separately, caveat built in. The 5 pilot answers predate timing and are listed
  as excluded rather than mixed in.
- **Verification:** 10 new tests (retry paths with a fake server and clock, timings present, waits
  kept out of stage latency, percentiles). Suite 70 -> 80.

## 2026-11-24: 5B full Ragas run on golden v2 (gate G2 approved: "Approve both")

### Result (`eval/results/ragas_full_nemotron-3-ultra_2026-11-24.summary.md`)
Judge `nvidia/nemotron-3-ultra-550b-a55b` (NIM), generator `openai/gpt-oss-20b` (Groq), prompt
`answer_v1`, retrieve k=20, rerank k=6, answer-relevancy embeddings bge-small-en-v1.5. n=72 for
every metric: the 72 answered items of the 81 collected so far (9 not yet collected, 9 refused and
unscored). 20 records (5 pilot items) carried over from the 2026-11-19 pilot, same judge settings.

| metric | n | mean | 95% CI (bootstrap, 10k, seeded) |
|---|---|---|---|
| faithfulness | 72 | 0.893 | 0.832 to 0.945 |
| context precision (no reference) | 72 | 0.697 | 0.626 to 0.765 |
| answer relevancy | 72 | 0.907 | 0.878 to 0.933 |
| context recall | 72 | 0.875 | 0.792 to 0.944 |

Tables are the weak spot: `numeric_table` (n=17) faithfulness 0.765 and context recall 0.706,
versus `method` (n=32) 0.937 and 0.938. Together with 5 of the 9 false refusals being table
questions, this is answer-level evidence for 5F (gap S9).

### The four faithfulness zeros, read by hand
- G108, G109: wrong answers on table comparisons (G109 says "Yes"; the table has Inception-LSTM
  99.73 above the paper's 99.68). Real failures.
- G63: the answer says "85.5% top-1 accuracy"; the table column is retrieval mAP. The question
  calls it "accuracy", so the golden item invited the error. Fix proposed in
  `eval/GOLDEN_REVIEW.md` (needs owner say-so, gate G4).
- G107: correct but bare ("UC Merced"); the 98.50 row is in the context. Unclear whether the
  judge could not verify a bare comparison; not claimed either way.

### Decision: per-score timeout (gap S19)
- **Problem:** Ragas' default 180 s per score stopped the run at G23 context precision (6 calls
  to a reasoning judge). Scores already saved were kept.
- **Options:** fewer contexts per sample (changes the metric); a larger timeout. Chosen:
  `RAGAS_TIMEOUT`, default 600 s (commit d80edeb).
- **Verification:** the resumed run finished all 288 records, 0 NaN, 0 duplicates.

### Second judge: not run
NIM queued gemma-4-31b: one 11-token reply took 138 s (nemotron 1.2 s, same request). At 1800 s
per score the first item still had no score after 30 min, so the run was stopped. Sample fixed
in advance (`eval/results/second_judge_sample_2026-11-24.json`, 30 items, seeded, stratified).
Retry only after a one-request latency probe under about 10 s.

### Caveats
Golden set written by the author and by Claude Code (the Claude-added items are table-heavy, so
the by-author split is confounded with category); one judge, one run; scores are conditional on
the system answering. Not an accuracy claim.

## 2026-12-07: 5B finished: last 9 answers, judging, refusal run (branch `ws/5b-finish`)

Pre-flight before any spend: health 2,771 chunks; golden v2 content hash, prompt hash
(`answer_v1`), generator and k=20/6 all equal to the 81 answers from 2026-11-24. (A raw-byte hash
first looked different; the collector hashes parsed JSON, which ignores CRLF. Not a change.)

### Collection and judging
- 9 answers collected (G125-G133); G126 refused. All 90 v2 answerable items now collected,
  10 refused (11%).
- Same judge, resumed into the same file (it keeps its 2026-11-24 name; records carry
  `scored_on`: 20 from 2026-11-19, 268 from 2026-11-24, 32 from 2026-12-07).

| metric (n=80) | mean | 95% CI |
|---|---|---|
| faithfulness | 0.904 | 0.847 to 0.951 |
| context precision (no reference) | 0.699 | 0.631 to 0.764 |
| answer relevancy | 0.897 | 0.867 to 0.923 |
| context recall | 0.887 | 0.812 to 0.950 |

Tables stay weakest: `numeric_table` faithfulness 0.765, context recall 0.706 (n=17).

### Refusal run (`eval/results/refusal_runs_2026-12-07.summary.json`)
- Must-refuse: 22/25 refused (off-topic 5/5, false premise 5/5, in-domain 6/6, table 2/3,
  adjacent topic 3/5). Without the flawed probe R10 (gap S22): 22/24.
- Clarification G50: rejected by validation, as expected.
- False refusals on answerable items: 10/90.
- Failures read by hand: R08 answered from model knowledge with valid but unsupporting citation IDs
  (gap S20, High); G121 read the 10% row for a 1% question (S21); R10 is grounded in the corpus
  (S22).

### Caveats
Golden set and probes written by the author and Claude Code; one judge, one run; answers
collected on two dates (2026-11-24 and 2026-12-07) with identical config. Not an accuracy claim.

## 2026-12-08: G63 fixed; citation support check (S20); refusal reasons (M3); request log; Langfuse default (M4) (branch `ws/5d-finish`)

Owner decisions taken at the start of the session (chat, 2026-12-08): G63 wording approved (G4);
S20 "measure both, pick"; 5F download, rebuild and decision rule approved (G2, G3, G6: Docling
default only if the table-answer metric improves by at least 3 of 29 and v1 page hit drops by no
more than 1 of 60); 5G = local Docker plus an AWS checklist; if late, cut polish (gemma, prompt v2)
and keep the README.

### G63 (golden v2 only; v1 frozen)
- **Problem:** the question called 85.5 an "accuracy"; it is mAP in DINO's nearest-neighbour
  retrieval table (chunk `2104.14294v2_c0025`: columns Method, Arch., Dim., Resolution, mAP).
- **Decision:** question and reference reworded; evidence quote for the table heading added;
  `changed_in_v2` and owner review recorded on the item. v2 hash is now `bcc4b6e5...`.
- **Verification:** `python -m eval.validate_golden --dataset eval/golden_v2.json`: 101 items, 0 errors.
  Re-collected (1 Groq call, 1,851 tokens): "DINO ViT-B/8, 85.5 mAP". Re-judged (nemotron, 10
  judge calls): faithfulness 1.0 (was 0.0), context precision 0.45, answer relevancy 1.0, context
  recall 1.0 (`eval/results/ragas_g63_rescore_2026-12-08.jsonl`). The n=80 file stays as measured
  on the old hash; G63's new scores are reported beside it, not merged into it.

### S20: citation support (ADR `docs/decisions/002-citation-support-check.md`)
- **Problem:** R08 (NeRF; not in the corpus) answered from model knowledge with 2 valid IDs.
- **Options measured** (`python -m eval.support_eval`, no LLM calls; 80 golden answers labelled
  by Ragas faithfulness, plus R08 and R10 re-asked to get their cited IDs, 3 Groq calls):
  NLI `nli-deberta-v3-xsmall` (283 MB download, Apache-2.0) flagged 59/61 judge-faithful answers
  with whole chunks as premise and 46/61 with 2-sentence premises (3.8 s per answer on CPU);
  lexical support at 0.4 flags 0/61 and catches R08, G108, G109.
- **Decision:** lexical, threshold 0.4 (`SUPPORT_MIN_SCORE`), on cited chunks only. Below it the
  API returns the refusal with `refusal_reason: "unsupported"`.
- **Verification:** live API: R08 refused, support 0.0, check 0.8 ms. `pytest`: 97 passed.
- **Invalidates / caveats:** rules were written after reading these answers (in-sample); golden
  premises were 6 contexts, not cited ones. Out-of-sample check: the 5F table answers. The
  refusal-rate and false-refusal numbers of 2026-12-07 were measured without the check.
- Side finding: G121 refused when re-asked today; on 2026-12-07 it answered. Temperature 0 is
  not fully deterministic on this provider.

### Also
- Collectors (`collect_answer_runs`, `run_refusals`) now store `cited_chunk_ids`.
- M3: responses carry `refusal_reason` (validation, generator, unsupported); validation refusals
  are now traced.
- M4: Langfuse is off unless `LANGFUSE_ENABLED=true` (code defaulted to on).
- Request log (`app/core/request_log.py`, `REQUEST_LOG_PATH`, default `logs/requests.jsonl`,
  gitignored): one JSON line per request including failures; query truncated to 200 characters.

## 2026-12-08: 5D finished; 5F Docling tables made default (branches `ws/5d-finish`, `ws/5f-docling`)

### 5D (details in `docs/RUNBOOK.md`, `docs/walkthrough/5d-observability.md`)
- Load: 1,000 sequential requests with a stubbed model (`scripts/fake_llm_server.py`), 0 failures;
  server p50 1,167, p95 1,386, p99 1,515 ms; rerank p50 1,106 ms (95% of it). Real Groq generate
  p50 1,102, p95 1,694 ms (n=85); end to end p50 2,536, p95 3,272 ms.
- Tokens per request 2,184 in, 411 out (n=90). Estimated $0.00052 per request at Groq's
  $0.17/$0.36 per million (console.groq.com/docs/models, read 2026-12-08); $0 on the free tier.
- Drill: provider forced to HTTP 500 for one minute; 30/30 requests 502 `generation`, detected
  and diagnosed from the request log; recovered without restart. Gaps S23 (no fail-fast), S24
  (health ignores the provider, by design). A bad `PROMPT_VERSION` stops startup.
- The request log now keeps the withheld answer when the support check refuses.

### Support check: second out-of-sample fix
- **Problem:** on the Docling run G104 ("Yes. W-Net ... 0.81 ... 0.78") was refused, support 0.0:
  the sentence "Yes." has a content word that is never in evidence.
- **Decision:** sentences with nothing checkable (yes/no, no numbers) are skipped; an answer that
  is only such sentences scores 0.
- **Verification:** `python -m eval.support_eval --no-nli` (run 4): 0/61 good answers flagged; R08
  and G108 caught; G109 no longer caught (its "Yes." was an accidental catch; a lexical check
  cannot judge whether a comparison is right). 103 tests pass.
- Out of sample so far (table runs, 2026-12-08): G109 correctly refused, G112 and G104 wrongly
  refused (G104 fixed by this change; G112 not re-asked).

### 5F (ADR `docs/decisions/003-docling-tables.md`)
- G3: index copied to `data/baseline_pymupdf_2026-12-08/` (2,771 chunks, sha256 efeac9dc...).
- Docling 2.150.0 sidecars for 44/44 papers (models already cached; no new download): 308
  tables, 229 embeddable. Rebuilt chunks -> embeddings -> BM25 (7 min): 3,133 chunks; all 2,771
  baseline IDs unchanged.
- Rule (approved before the run): table answers 15/29 -> 21/29 (+6; need +3); v1 page hit at
  rerank@6 48/60 -> 48/60 (allowed drop 1). Docling is now the default. Paired: 8 gained, 2 lost,
  exact McNemar p = 0.109: not significant, reported as such.
- Groq use today: about 160K tokens (G63, 3 probes, 2 x 29 table answers).

## 2026-12-09: Docling chunks fit the embedding limit (S25) (branch `ws/5f-docling`)

- Problem: 49 of 362 Docling chunks exceeded bge-small's 512 tokens (median 25 tokens cut,
  11,398 in total). Only dense retrieval lost the ends; BM25 and the generator had full text; no
  table question's required numbers were in a cut part. Causes: separator-row dashes (25,037 of
  74,200 Docling table tokens), caption outside the row budget, and MAE Table 1 (six merged
  tables, empty header) embedded as 13 one-row chunks of 1,200-1,529 tokens.
- Options: long-context embedder (full re-embed, larger image, reranker still capped at 512,
  junk table stays) versus fixing the chunker. Chose the chunker. Owner chose fix-only; the
  reranker question (H4) stays open.
- Change: `compact_separator`, caption counted against `EMBED_LIMIT = 510` and shortened to 100
  tokens, `header_is_empty` at chunk time plus `empty_header` in the exporter's flags. 3 new tests
  (106 pass).
- Verification: previous index copied to `data/baseline_docling_v1_2026-12-08/`; rebuilt chunks
  -> embeddings -> BM25: 3,031 chunks (260 Docling), 0 over 510 (max 505), all 2,771 PyMuPDF IDs
  and texts unchanged; golden v1 and v2 validate (0 errors). v1 page hit at rerank@6 48/60
  (`eval/results/ladder_docling_fix_2026-12-09/`). Table answers 21/29 re-collected (29 Groq
  calls, `eval/results/table_answers_docling_fix_2026-12-09.jsonl`, metric in
  `table_metric_docling_fix_2026-12-09.json`). Versus PyMuPDF: 8 gained, 2 lost, p = 0.109.
  Four items flipped versus the 12-08 Docling run, all with the numbers present in context both
  days (generation, not index).

## 2026-12-10: 5E CI: lint, synthetic-corpus retrieval gate (branch `ws/5e-ci`)

- **Problem:** CI checked tests and golden-file structure only. A retrieval regression could merge
  green (DoD engineering item; D3). Lint was absent (M7).
- **Options:**
  - Ragas in CI (LLM, credentials, non-deterministic);
  - real CC-BY papers (licence checks, size);
  - committed chunk metadata only (cannot rebuild an index);
  - a synthetic corpus rendered to real PDFs. Chose the last (ADR 004).
- **Lint:**
  - `ruff.toml` with an explicit rule set (F, E, W, I, B, UP), line length 120, ruff 0.17.6 pinned.
  - Nine `zip()` calls made `strict=True`.
  - `scripts/ask_ids.py` stale-payload bug fixed: after six 503s it saved the previous item's
    answer under the current ID.
  - One formatting-only commit, listed in `.git-blame-ignore-revs`.
- **Corpus:** 16 fictional papers (YAML → PDF via `scripts/make_ci_corpus.py`).
  - 39 pages: 26 grid tables, all detected by PyMuPDF; 6 booktabs tables, all missed by PyMuPDF
    and all found by Docling (36 Docling tables, 33 embeddable).
  - 40 questions: numeric_table 10, numeric_text 6, method 8, definition 6, cross_paper 6,
    appendix 4.
  - Renderer bug found and fixed: a fixed-height figure box made PyMuPDF's Story engine drop the
    rest of the paper without an error. Figures are now images, and the renderer fails if any word
    is missing from the PDF.
- **Gate:** `eval/ci_gate.py`.
  - Baseline: served 38/40 page hits, page MRR 0.709; pool @20 40/40; 156 chunks, mean 135.5
    tokens. Two runs gave identical per-item scores.
  - Tolerance proposed: 1 question, 0.03 MRR, 15% index shape. TODO(owner): approve.
- **Verification:**
  - Red-build: shuffled RRF fails; BM25 dropped fails; 50-token chunks fail on index shape (after
    the shape check was added; before it they passed); bge prefix removed passes (S29).
  - `python -m pytest -q`: 114 passed. `ruff check .` and `ruff format --check .` clean.
  - Not verified: the first Linux CI run (owner pushes).
- **Found:** S27 ligatures in half the real index (High), S28 abstract order on two-column first
  pages.

## 2026-12-11: 5E CI corpus v2: longer papers, answers deeper in the paper, per-retriever checks

- **Problem:** the owner declined to push the first corpus. Papers were 2-4 pages (39 pages), 21 of
  40 answers were on page 1, and the served pipeline scored 38/40, against 48/60 on the real corpus.
  That was too easy to measure change.
  Also, the bge query-prefix break passed the gate (S29).
- **Options:**
  - Keep the corpus and document the limits. Rejected by the owner.
  - Add more papers. Rejected: more short papers keeps the page-1 skew.
  - Lengthen each paper with the parts real papers have, and move questions deeper. Chosen.
- **Change, papers:**
  - every paper now has ablation, per-class, analysis and discussion sections;
  - appendices with hyperparameter tables;
  - reference lists of 14-36 entries;
  - one page-1 overview figure in four two-column papers;
  - 4-5 pages each, 65 pages in total;
  - 66 tables: 57 grid, 9 booktabs;
  - 26 figures;
  - 76 Docling tables (66 embeddable).
- **Change, questions:** 15 of 40 replaced (same IDs and categories) by questions on pages 2-5.
  - Several avoid the paper's name or wording.
  - Several have a trap where another paper repeats the number.
  - Answer pages 1/2/3/4/5: 7/13/9/9/2 (was 21/13/6/0/0).
- **Change, gate:**
  - new vector@6 and bm25@6 page-hit checks;
  - `scripts/ci_gate_breaks.py` commits the red-build script;
  - `make_ci_corpus.py --check` compares page text, not bytes.
- **Verification (Windows 11, Python 3.14):**
  - Baseline: served @6 33/40 page hits, MRR 0.563; pool @20 36/40; vector @6 31/40; BM25 @6
    34/40; 332 chunks, mean 133.6 tokens.
  - Two runs gave identical per-item scores.
  - All four deliberate breaks fail: shuffled RRF 28/40; BM25 dropped 29/40; 50-token chunks fail
    on index shape (page hits rose to 35/40); prefix removed fails on vector@6 (27/40).
  - `pytest`: 115 passed. `ruff check` and `ruff format --check` clean.
- **Invalidates:** the 2026-12-10 baseline and red-build numbers (kept as history).
- **Not verified:** the first Linux CI run.

## 2026-12-12: 5E confirmed on CI (Linux)

- **What:** recorded the first GitHub Actions results for the 5E gate. Docs only, no code change.
- **Evidence:**
  - Runs #46 (branch push), #47 (PR #14) and #48 (`main` after merge) passed: lint, tests and the
    retrieval gate. The Windows baseline holds on Linux; no re-record needed.
  - Run #49, branch `ws/5e-red-demo` with BM25 removed from fusion in the real code: gate failed
    with served 29/40, MRR 0.525, pool 34/40, identical to the local in-memory break. Vector@6,
    BM25@6 and index shape passed. Lint also failed on that run (F841, an unused variable left by
    the break). The branch was deleted afterwards.
- **Updated:** ADR 004 (CI section, platform-drift limit), `eval/results/ci_gate_red_build_2026-12-11.md`,
  `docs/STATUS.md`.
- **Still open:** owner approval of the tolerance (1 question, 0.03 MRR, 15% index shape).

## 2026-12-13: S27 ligatures folded at chunk time; index rebuilt (branch `ws/s27-ligatures`)

- **Problem:** 4,324 ligature characters (U+FB00-FB06) in about 1,450 of 3,031 real chunks. The bge
  tokenizer read `eﬃciently` as `[UNK]` and `classiﬁcation` as `class ##i ##ﬁ ##cation`; BM25 could
  not match the plain spelling.
- **Options:** full NFKC (measured over `data/chunks.jsonl`: would also change 1,122 other
  characters, including `280²` -> `2802` and loose accents in author names) versus a map of the 7
  ligature characters only. Chose the map (owner, 2026-12-13). Applied in chunking, not
  extraction, so the extraction JSON stays a faithful copy of the PDF and the rebuild skips
  extraction.
- **Change:** `fold_ligatures` in `app/core/text_utils.py`, applied when chunking reads the
  extraction JSON and the Docling sidecars. 5 tests; plus `tests/test_query_prefix.py` (below).
- **Rebuild (G3, owner approved):** previous index copied to `data/baseline_pre_s27_2026-12-13/`;
  chunks -> embeddings -> BM25. 3,003 chunks (was 3,031), 0 ligatures, 0 over 510 tokens. Golden v1
  (68) and v2 (101) validate, 0 errors. No LLM calls.
- **Result (served @6, page hits):** v1 48/60 -> 48/60 (0 gained, 0 lost; MRR 0.537 -> 0.536);
  v2 75/90 -> 77/90 (2 gained, 0 lost, p = 0.5; MRR 0.574 -> 0.580). Vector @6 on v2: 4 gained, 1
  lost. Kept as a correctness fix with no measured harm, not claimed as an improvement.
  `eval/results/ladder_s27_2026-12-13/COMPARISON.md`.
- **CI gate:** baseline re-recorded (served @6 32/40, vector @6 29/40, 331 chunks). Three breaks
  still fail; the query-prefix break now passes (vector @6 29 -> 28, at the tolerance), so the
  prefix is asserted by a unit test that fails when it is removed.
- **Invalidates:** chunk IDs (positional, M2): old answer runs and traces refer to the old IDs.
  Ragas and table-answer numbers were measured on the previous index and are not re-run.

## 2026-12-14: H4 reranker kept, failure modes documented (branch `ws/h4-reranker`)

- **Problem:** the reranker costs about 1.1 s of 1.17 s local request time; its benefit was unproven (H4).
- **Measured (no LLM calls):** `python -m eval.rerank_diagnosis --dataset eval/golden_v2.json` on the
  S27 index. v2 (n=90): fused top 6 76, served 77 (3 gained, 2 lost); MRR +0.038 [-0.039, +0.117].
  v1 (n=60): MRR +0.047 [-0.055, +0.151], 48 vs 50 fused. Raw cross-encoder = served (77): table rules
  have no effect. Truncation 13/1,800 pairs.
- **Failure modes:** running page headers (G14; S30), topical over authoritative (G34; S31),
  procedural text ranked down (G33, G126, G07; hypothesis). Wins: comparison questions (G42 12 -> 1).
- **Options:** remove (saves 1.1 s); keep; strip headers and re-measure (G3 rebuild); stronger
  reranker (G2 download). **Decision:** keep, record the limits (owner, 2026-12-14). Header stripping
  and `bge-reranker-base` deferred to the roadmap so the build can finish: their measured upside
  today is about 1 question in 90.
- **Record:** ADR 005.

## 2026-12-14: S30 running headers stripped; index rebuilt; reranker head-to-head (branch `ws/h4-reranker`)

- **Problem:** 12 of 13 served page misses on v2 were in the 15 papers with running headers
  (12/33 vs 1/57 elsewhere, Fisher p = 1.3e-5). Headers repeat the title on every page.
- **Change:** `app/core/page_furniture.py`, applied in `chunk_document`. Only the first 3 lines of
  pages 2+, repeated on >= 3 pages and >= 30% of pages, >= 3 words. Footers never touched (owner:
  they can carry footnotes and references). Removed lines written to `data/stripped_headers.jsonl`
  (D4). Dry run `python -m eval.header_audit`: 242 lines, 0.52% of words, 0 of 254 golden quotes.
  9 tests.
- **Rebuild (G3, owner approved):** backup `data/baseline_pre_s30_2026-12-14/`; 3,001 chunks, 0
  over 510 tokens; golden v1 and v2 validate, 0 errors. CI gate 7/7 PASS, unchanged.
- **Result:** served top 6 v1 48 -> 51/60, v2 77 -> 80/90 (G11, G14, G57 gained; 0 lost; p = 0.25).
  Pool @20 lost G36. `eval/results/ladder_s30_2026-12-14/COMPARISON.md`.
- **Reranker head-to-head (G2, owner approved downloads):** bge-reranker-base v2 74/90 vs MiniLM
  80/90 (2 gained, 8 lost, p = 0.109), 9 s vs 1.4 s per request. mxbai-rerank-base-v1: 184 s per
  request; the full run was stopped after 3 hours (my mistake: should have timed it first).
  MiniLM kept. ADR 005 addendum.
- **Invalidates:** chunk IDs again (positional, M2); Ragas and table-answer numbers predate this
  index. The next Ragas run uses this index.

## 2026-12-15: CI gate tolerance approved as is

- **Decision (owner):** keep 1 question, 0.03 page MRR, 15% index shape. A strict gate (0 questions,
  MRR 0.001) was explained and declined: the build is near its end and the current gate already
  fails every break that changes served results by two or more questions. Trade-off and reasons
  recorded in ADR 004 ("Tolerance decision"). Closes the open approval from PR #14.

## 2026-12-15: Ragas re-run started on the final index; support-check bug S32 fixed (branch `ws/ragas-final`)

- **Approved (G2):** full re-run. Estimate from the last run's recorded usage: answers about 234K
  Groq tokens (90 x about 2.6K), refusal probes about 65K, judge about 1.65M NIM tokens (80 x 4
  metrics, about 800 calls).
- **Collection:** 73 of 90 answers on day 1 (191,362 Groq tokens), stopped at the daily limit;
  resumed with `--resume`. File `eval/answer_runs_v2_2026-12-15.jsonl`.
- **Finding:** 14 of 73 refused: 5 by the generator, 9 by the support check. The previous answer
  file predates the support check (2026-12-08), so the two refusal counts are not comparable.
  Reading the 9 withheld answers against the golden references: all correct. 1 bug (S32: list
  markers read as numbers, G09 scored 0), 2 cited the wrong chunk (G48, G62: refusing an
  unverifiable citation is the intended behaviour), 6 paraphrases below 0.4 (gap S26).
- **Decision:** fix S32 (a bug); keep the 0.4 threshold. Lowering it now would tune it on the
  answers being reported. The false-refusal rate is reported with the Ragas results.
- **Fix:** `strip_list_markers` in `app/core/support.py`, 2 tests. G09 re-collected with
  `--retry-id`.

## 2026-12-16: final answer-quality run finished (branch `ws/ragas-final`)

Full write-up with caveats: `eval/results/FINAL_2026-12-16.md`. Config: index 2026-12-14 (3,001
chunks), generator gpt-oss-20b, prompt answer_v1, k=20/6, support check 0.4, judge Nemotron-3
Ultra (NIM), embeddings bge-small.

- **Collection:** all 90 answerable v2 items. About 240K Groq tokens over two days, resumed with
  `--resume`. G09, G124 and G28 were re-collected after the S32 fixes.
- **Ragas (n=73 answered):** faithfulness 0.917 (CI 0.859-0.964), answer relevancy 0.884,
  context precision 0.754, context recall 0.925. 730 judge calls, 1.49M tokens. Not comparable
  like-for-like with the 2026-12-07 run (different index, and the support check changes which
  items are answered).
- **Refusals:** 22/25 must-refuse refused, clarification correct, false refusals 17/90 (7
  generator, 10 support check; all 10 withheld answers were correct by reading).
- **Tables:** 18/26 answerable, the same count as 2026-12-09 (2 items lost, 2 gained); table
  refusals 2/3.
- **New gap S33:** numeric misattribution. A real number from the wrong cell passes the lexical
  check (G106, G122, R11). Documented, not fixed.
- **S32 extended twice** (cfab4a9 inline "(1)", 24348f4 markdown bold). Each found on a real
  re-collected answer; 3 tests. Stopped there: G124's last answer is a paraphrase below 0.4, and
  further changes would be tuning on the reported set.
- **Ops note:** the NIM judge stalled from about 19:30 to 22:00 (a one-token ping got no reply
  in 180 s). The runner backed off and resumed; no scores were lost.


## 2026-12-17: 5G deployment (branch `ws/5g-deploy`, rebased on main after PR #20)

**What:** demo protections behind environment flags (rate limit per minute and daily cap with
HTTP 429, `SERVE_PDFS=false` with arXiv links, CORS closed), a two-stage `Dockerfile` (models
baked in, non-root user `cited`, health check, one worker), `docker-compose.yml` (local) and
`docker-compose.demo.yml` (public), `docs/DEPLOYMENT.md`, walkthrough `docs/walkthrough/5g-deploy.md`.

**Why:** the free Groq quota (about 75 answers per day at the measured 2,600 tokens per answer)
must be protected from strangers, and most papers may not be redistributed.

**Verified (2026-12-15, laptop, demo mode):** both containers healthy; `whoami` = `cited`; 7th
request in a minute returns 429; `/papers/...` returns 404; one answer 3.5 s end to end; API
1.37 GiB, UI 66 MiB; image 4.06 GB. `pytest` and `ruff` re-run after the rebase (see below).

**Decisions:** daily cap 60 (not 75: headroom for repairs and retries); limiter in process
memory (one worker; Redis rejected as an extra service); index mounted, not baked (licensing,
rebuilds); instance c7i-flex.large (2 GiB types too small for the measured 1.37 GiB API).

**Not verified:** local-mode compose as a container test; anything on AWS (owner's steps, G5).

**New gaps:** S34 (per-minute limit is global behind the UI; 19 papers without a public link),
S35 (image 4.06 GB because serving and evaluation share one lock file).

## 2026-12-17: AWS preparation on t3.small (branch `ws/5g-aws`)

Owner decision: deploy on t3.small, build off the server, measure peak memory under real queries,
decide the reranker first, keep the c7i-flex.large fallback.

- **Cost** (AWS price data, read 2026-12-17): c7i-flex.large $0.0848/h (about $61 a month),
  t3.small $0.0224/h in Mumbai. Owner's remaining credit is about $58.59, shared with another
  project, so the cheaper type is the one that keeps the demo up.
- **Image built on the laptop** from 0b5b99d (`cited:0b5b99d`, linux/amd64), saved as a 986 MiB
  gzip file with a SHA-256 checksum, to be loaded on the server. The server never builds.
- **Measured** (2 CPUs pinned, 5 real golden questions, about 15K Groq tokens): API peak 1,095 MiB
  (cgroup `memory.peak`), UI 73 MiB, rerank 1.6-2.0 s, answers 3.0-4.3 s, 2,806-3,268 tokens,
  0 refused. Files: `docker-compose.measure.yml`, `scripts/measure_deploy.py`.
- **Reranker kept** for the demo (ADR 005 addendum): +4 v2 page hits net, fits memory and CPU
  credits (24 earned per hour vs about 8 used at the maximum rate), and it is the evaluated system.
  Rejected: removing it, or a smaller pool (both unevaluated).
- **Fix (S36):** demo per-minute limit 6 -> 2. At 6, 2 of 5 quick queries got the provider's
  rate-limit error (Groq free tier 8K tokens per minute, about 3K per answer). Verified: three
  non-questions in a minute, the third returned 429 with Retry-After 59, no tokens spent.
- `DEMO_PORT` (committed earlier on this branch) maps the UI to port 80 on the server.
- `docs/DEPLOYMENT.md`: measured table, instance choice and fallback, ship-the-image steps,
  rollback by image tag.

Not verified: anything on AWS (owner's steps, G5); Ubuntu and Docker overhead on the instance
(estimated 300-400 MiB); 2 laptop CPUs are not identical to 2 AWS vCPUs.

## 2026-12-17: deployed on AWS t3.small; on-instance measurement (branch `ws/5g-live`)

Problem: the t3.small choice rested on a laptop measurement pinned to 2 CPUs, with the OS
overhead estimated, not measured. It had to be confirmed on the real instance.

Done (owner's hands, G5): Mumbai t3.small, Ubuntu 24.04 x86, 20 GiB gp3, credit spec Standard,
SSH from her IP only, HTTP open; 2 GB swap; Docker 29.10.2; image `cited:0b5b99d` shipped as a
file and loaded (image ID `5cbb278e4567`, same as the laptop); index copied and owned by uid
10001; `up -d --no-build`; both containers healthy; API port not published, UI on port 80.
Budget: $10 per month, charge type excluding credits, alert at 80% actual.

Verification: `scripts/measure_deploy.py` on the server (5 golden questions, about 15K Groq
tokens) plus `free -h` and `docker stats`. API cgroup peak 1,206 MiB (laptop 1,095); 901 MiB
available after the run; swap 252 MiB; Ubuntu plus Docker 437 MiB before the app; answers
4.3-9.1 s; rerank 3.0-4.4 s because PyTorch picked 1 thread (2 vCPUs = 1 physical core);
1 of 5 refused (G42, answered on the laptop: generator non-determinism on a borderline item;
not a rate). Table in `docs/DEPLOYMENT.md`, "Measured on the instance".

Decision: t3.small confirmed; no fallback trigger fired (no OOM kill, swap not high, answers
under 20 s). Alternatives: move to c7i-flex.large now (rejected: 4 times the credit burn for no
measured need); force 2 PyTorch threads (not done: hyperthreads of one core give little, and
answers are already well under the trigger).

Not verified yet: an answer through the public UI in a browser.

## 2026-12-18: real paper titles in the UI (gap S37, branch `ws/5g-live`)

Problem: the demo named each cited paper by its doc ID, which is the PDF filename: 20 of 44
were "Reference N ..." and 24 bare numbers (`1210.5644v1`; the owner's IGARSS paper showed as
`2025362135`). Evidence: `frontend/streamlit_app.py` printed `doc_id`.

Options: (a) rename the PDFs: rejected, the doc ID is the key in chunk IDs, the golden set, the
Chroma and BM25 indexes and every saved result, so it means a rebuild (G3), golden edits (G4) and
re-measuring everything; (b) a display-title map, chosen: only the label changes, retrieval,
prompt and answers stay identical, so no number is invalidated.

Decision: `app/core/paper_titles.json` (44 entries). Titles read from each PDF's first page: the
extracted text, and for 8 papers whose title extraction scrambled (DeepCluster, ViT, PiCIE,
RSPrompter, SAM for remote sensing, the MS-SSIM loss paper, the Science of the Total
Environment paper, plus checks on others) the title-sized text read with PyMuPDF. None from
memory. `paper_title()` in `app/core/paper_links.py` (falls back to the doc ID); citations carry
`paper_title`; the UI heading uses it.

Safety net (owner's suggestion): `humanise` in `frontend/render.py` replaces any paper ID in the
answer prose with its title at display time only; API, eval scripts and CI keep the raw answer.
One regex pass, longest ID first (so "Reference 13 ..." is never read as "Reference 1"), whole
tokens only, applied before HTML escaping. Measured need: 0 of 90 answers in
`eval/answer_runs_v2_2026-12-15.jsonl` contain a paper ID; run over those 90 it changed 0. The
"skip citation markers" step was not needed: citations are a separate response field, and
0 of 90 answers contain `[...]`.

Also repaired: commit 418ac2e (from a discarded conversation turn) had garbled the non-ASCII
characters of the S27 row in `docs/GAPS.md` and duplicated the S36 row; the file was restored
from de64c21 and S37 rewritten.

Verification: `tests/test_paper_titles.py` (titles cover exactly the 44 golden doc IDs, so it
runs on a clean checkout; fallback; longest-first; partial matches untouched; escaping kept);
`test_demo_protection.py` checks `paper_title` on the API citation. Full suite and ruff below.
Deploy: needs a new image (frontend and app changed); same ship-a-file steps as 2026-12-17.
Shipped 2026-12-18: before the swap the running API container was on image `sha256:5cbb278e4567`
(old, file names shown, checked with `docker inspect`); after loading `cited-9b5456f.tar.gz`
(sha256 `8d72faccc4bc...`) and `up -d --no-build`, the owner confirmed in a browser at the public
IP that answers appear and source headings show real paper titles. Incident on the way: scp timed
out on port 22 because the owner's home IP had changed and the SSH rule allows only "My IP";
fixed by re-selecting My IP in the security group (documented for next time). Rollback image
`cited:0b5b99d` remains on the server.

## 2026-12-18: highlight the cited passage, not the query words (gap S38, branch `ws/s38-highlight`)

Problem: the owner asked "what is SimCLR and where is it used" in the local demo; the highlighted
page marked each "SimCLR" and each "where" (not a stopword), not the passage the answer came from.
Evidence: `highlight_rectangles` in `app/api/routes.py` searched the page for query phrases first
and used the chunk's own sentences only if no query word appeared on the page.

Options: (a) store each chunk's bounding boxes at extraction: exact, but changes extraction and
chunking and needs a full rebuild (G3); (b) align the chunk's words to the page's words at request
time, chosen: no rebuild, no index change, retrieval and answers untouched; (c) keep keyword
highlighting and add the chunk in a second colour: rejected, the keyword marks are what misled.

Decision: `chunk_region_rectangles` lowercases and strips punctuation from both word sequences
(ligatures expanded), aligns them with `difflib.SequenceMatcher`, keeps runs of at least 4 words
and merges matched words into one rectangle per text line. The old query-phrase logic is the
fallback when nothing aligns.

Verification: over 301 chunks sampled evenly from `data/chunks.jsonl`, the median share of a
chunk's words located on its page is 1.0 and 96% are at least half located; the 4 with none are
fragments such as "4325". Rendered SimCLR page 2 before and after: before, 8 marks on "SimCLR"
and "where"; after, the cited bullet list and paragraph. `tests/test_highlight_region.py` (an
in-memory PDF, runs on a clean checkout): the cited paragraph is marked and a line elsewhere that
only mentions the query word is not; the fallback still marks something. Full suite 149 passed;
ruff check and format clean. Deploy: local image rebuilt; the public demo is unaffected because it
serves no PDFs (`SERVE_PDFS=false`).

## 2026-12-18: the support check refused a correct author answer (gap S39, branch `ws/s38-highlight`)

Problem: the owner asked "which paper is written by Tanya Sharma?" and got a refusal. The request
log shows retrieval was right (`2025362135_c0002`, the chunk holding the author line, ranked
first) and the model's answer was right ("The paper written by Tanya Sharma is paper
2025362135.", citing that chunk). Our lexical support check (gap S20) scored it 0.0 and withheld
it. Two causes: (1) the model named the paper by its doc ID, and the check requires every number
in an answer to appear in the evidence, so the ID read as an invented number; (2) the PDF's
affiliation superscripts are extracted glued to the names ("Sharma1"), so "sharma" never matched.

Options: (a) lower `SUPPORT_MIN_SCORE`: rejected, it would let real unsupported answers through
(R08, G108, G109 were refused at 0.4); (b) tell the prompt never to write doc IDs: changes the
prompt version and the answers, needs re-measuring with LLM calls; (c) treat a paper ID as a
name, not a claim, and let the evidence side match a word without trailing footnote digits,
chosen: the narrowest change, no LLM calls, no index change.

Decision: `strip_paper_ids` in `app/core/paper_links.py` (whole-token, longest ID first, the same
rule as the display safety net) runs in `split_sentences` after chunk IDs are removed. In
`lexical_support` the evidence words also include each word with up to two trailing digits
removed (only after three letters, and only on the evidence side, so an answer's numbers are
still checked).

Verification: old (HEAD) vs new check over all 240 saved answers in `eval/answer_runs*.jsonl`
(scored against each record's retrieved contexts): 0 scores changed, 0 crossed the 0.4
threshold, so no recorded number moves. This case: 0.0 -> 0.667. Three new tests in
`tests/test_support.py`, including that a real number not in the evidence still scores 0. Full
suite 152 passed; ruff clean. Also a lesson for the display safety net (S37): this was the first
observed answer with a doc ID in its prose, so `humanise` now has a real case.

## 2026-12-18: workstream 5I, README, architecture and decision records (branch `ws/5i-docs`)

What changed:
- `README.md` rewritten: pitch, both paths as a diagram, results with n, date, config and
  source file, design decisions linked to ADRs, quickstart, API, configuration, limitations,
  caveats, roadmap.
- `docs/ARCHITECTURE.md` (new): every stage, why it is built that way, the failure modes
  actually found, and what breaks at scale.
- ADR 006 (no LangChain orchestration, D2), ADR 007 (RRF constant), ADR 008 (generator and
  judge).
- Walkthrough `docs/walkthrough/5i-docs.md`.
- A status table, with evidence, in `docs/DEFINITION_OF_DONE.md`.

### Decision: RRF k stays 10 (ADR 007)
- **Problem:** k=10 had no recorded reason (2026-11-18 audit); the literature default is 60.
- **Measurement:** `eval/rrf_k_compare.py` (new). It fetches the vector and BM25 lists once per
  question and fuses the same pair with k=10 and k=60, so the comparison is paired. No LLM
  calls.
- **Results:**
  - Golden v1 (n=60) and v2 (n=90): 0 page hits gained or lost at k=6 or k=20.
  - Fused page MRR -0.003 (v1) and +0.002 (v2), both CIs include 0.
  - Served (reranked) results identical.
- **Why:** the reranker reorders the pool, so k matters only through pool membership, which
  did not change.
- **Decision:** keep 10; changing it would only churn baselines.
- **Found on the way (gap S40):** two separate ladder runs on the same index differed for
  2 of 60 v1 items in the vector step (G24, G10). Chroma's HNSW search is approximate. Hence
  the paired design. The unpaired k=60 ladder is kept as the evidence
  (`eval/results/rrf_k60_2026-12-18/`).

### Clean-clone build
- Fresh `git clone` of 8396bfd, `docker build` exit 0 in 17 s (layer cache warm).
- In the container: `import app.main, frontend.render` succeeded, and `paper_title` returned the
  real title.
- Not tested: a cold build with an empty cache, and running from the clone (it needs the papers
  and indexes, which are not in git).

### Verification of the docs
- Every number in the README was copied from its source file, named next to it.
- Response fields checked against `app/models/schemas.py`.
- Validation rules checked against `app/core/query_validation.py`.
- Status codes checked against `app/api/routes.py`: 429 for our limits, 503 for the provider.
- The 100x-documents row is marked "not measured".

## 2026-12-20: README demo section, screenshots and video (branch `ws/readme-media`)

- **What:** a "Demo" section at the top of `README.md`:
  - the captioned demo video (48 s, hosted as a GitHub attachment, uploaded by the owner);
  - the live demo link `http://13.201.82.150`, with its limits stated: plain HTTP, bare IP,
    2 answers a minute per visitor and 60 a day (`docker-compose.demo.yml`), no PDFs served;
  - four screenshots taken by the owner in `docs/images/`: a cited answer, the highlighted
    evidence page, a refusal, and a Langfuse trace.
- **Why:** reviewers and recruiters see the system working before they read the numbers.
- **Decisions:**
  - No Elastic IP (owner, 2026-12-20: stay within the free credits). The address changes on a
    stop and start; the README says so. Roadmap item updated.
  - Not Streamlit Community Cloud: it deploys from a public repo, and the indexes hold the
    papers' text, which is not committed.
- **Checked:** all four screenshots were viewed before committing. No email, browser tabs or
  unrelated queries are visible. The highlight screenshot shows part of page 1 of the SimCLR
  arXiv paper, credited in the README. The timings quoted under the screenshots are the ones
  visible in `langfuse.png` (total 2,292 ms; rerank 1,232; generate 900; retrieve 158).
- **Also logged:** gap S41. Two definition questions on 2026-12-19 were refused because the
  defining chunk was not in the top 6 and the model filled in from its own knowledge. Diagnosed
  from the request log and a retrieval replay, not fixed (owner decision).
- **No code changed.** No LLM calls were made for this change.
