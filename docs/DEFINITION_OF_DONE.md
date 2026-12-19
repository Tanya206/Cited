# Definition of Done

Ratified by the owner at gate G1 on 2026-11-18. Proposed in the workstream 0 audit
(`docs/CHANGES.md`, 2026-11-14 entry). Thresholds are set only after baselines exist.

**End date:** the 2026-11-19 cut-off was dropped by the owner on 2026-11-18; scope is not cut
for a date. A new date is estimated from measured pace after 5C and the retrieval ladder.

## Reproducibility rule (applies to every number below)

Every number comes from a committed command. Its result file records: commit SHA, config,
generator model, judge model, embedding model, prompt version, golden set version (v1 or v2),
n, k and date. A v1 number is never compared with a v2 number. No accuracy claims: numbers are
"measured against a golden set written by the author" (D5).

## Results

- [ ] **Retrieval comparison ladder** on golden v1 and v2 separately, all at the same k
      (k=6 and k=20): vector only, BM25 only, hybrid RRF, + query expansion, + rerank.
      Doc hit, page hit, doc MRR, page MRR. Runs first in 5B, before any LLM spend. No LLM.
- [ ] **Answer quality:** all four Ragas metrics (faithfulness, answer relevancy, context
      precision, context recall) on all 60 answerable items if the free budget allows,
      otherwise a documented stratified sample of at least 30, n stated per metric.
      Context recall runs on v2 only, after the golden item review.
- [ ] **Refusal:** refusal rate on the 8 existing refusal/clarification items plus at least 15
      new out-of-scope probes; false-refusal rate on answerable items. Validation refusals
      and evidence refusals counted separately.
- [ ] **Latency:** p50, p95, p99 for validate, retrieve and rerank over at least 1,000 requests
      (no LLM). End to end and generation: p50 and p95 over at least 50 requests (no p99 at
      that n). Hardware stated.
- [ ] **From the same load run:** tokens per request, estimated cost per request (price page
      and date cited, labelled estimated), citation coverage, failure rate.
- [ ] **Docling tables:** table subset and overall numbers on v1 and v2 against the PyMuPDF
      baseline; default-or-flag decision made by the rule written before the run (5F).
- [ ] **No quality targets on Ragas.** Every result below expectation has a written diagnosis.
      The only threshold is the CI gate.

## Engineering

- [ ] CI green on a clean clone: install from a real lock on one Python version, tests, lint
      and format check, deterministic retrieval gate on a committable fixture (D3). A
      deliberately broken branch shown to turn CI red.
- [ ] Tests cover the overlap rule, the numeric-header check and loading the prompt file.
- [ ] Prompts versioned in YAML; version in traces and eval results.
- [ ] Traces record retrieved and reranked IDs, prompt, response, tokens and per-stage latency,
      including requests refused by validation.
- [ ] One injected-failure postmortem in `docs/RUNBOOK.md`.
- [ ] No model output rendered as raw HTML; provider rate limits return 503 with
      `Retry-After`, not 502.
- [ ] `docker build` and run work from a clean clone with documented steps.
- [ ] **Public deployment (must-have, owner decision): on AWS**, with health check, rate limit
      and request cap, no secret exposure. Serves no PDFs: citations link out to arXiv or DOI
      pages. Runs within the owner's AWS free trial with a billing alarm and a budget cap set
      before deploying (rule 11 amended 2026-11-18). Free-trial terms and the instance size
      the models need are verified from AWS's own pages, cited with date, before 5G.
- [ ] No secrets in the repo or its history; `.gitignore` covers `data/`, `venv/`, `.env`.
- [ ] Code licensed MIT. Papers are never committed.

## Documentation

- [ ] README, `docs/ARCHITECTURE.md`, ADRs for D1-D3, RRF k, judge and generator choice,
      Docling; `docs/GAPS.md`, `docs/CHANGES.md`, a walkthrough per workstream in
      `docs/walkthrough/`, `docs/RUNBOOK.md`.

## Understanding (5H, after the build)

- [ ] All 12 stages done. Each answer scored 0, 1 or 2; a stage passes when no basic or
      intermediate question scores 0. Gaps logged in `docs/INTERVIEW_GAPS.md`.
- [ ] Final mock interview of about 20 questions: at least 70% of the maximum score, and no 0
      on "what the repo actually does" questions.

## Owner decisions recorded at G1 (2026-11-18)

- D3 confirmed: CI gate is deterministic retrieval; Ragas runs offline or on a schedule.
- Generator and judge on separate free budgets. Judge candidate: NVIDIA NIM. Generator: a
  different free provider. Candidates to check: Groq (other models), Gemini, OpenRouter,
  Cerebras, Mistral. Every limit verified from official docs with page and date (rule 11).
- 5A also fixes H2 (HTML injection) and M1 (rate-limit handling).
- The retrieval comparison ladder runs first in 5B, before any LLM spend.

## Status, 2026-12-18 (end of the build, workstream 5I)

The boxes above stay as ratified. The table below shows which items are met, with evidence.
"Met" means the evidence file exists and was read on 2026-12-18.

| Item | Status | Evidence |
|---|---|---|
| Retrieval ladder, v1 and v2, k=6 and k=20 | Met | `eval/results/ladder_s30_2026-12-14/` (5 steps, paired McNemar tests) |
| Ragas, all four metrics | Met: n=73 (the answered items of 90 v2), context recall on v2 | `eval/results/FINAL_2026-12-16.md` |
| Refusal: 8 items + at least 15 probes; false-refusal rate; validation and evidence refusals counted separately | Met: 22/25 refused, false refusals 17/90 (7 generator, 10 support check) | same file, section 2 |
| Latency: p50/p95/p99 for local stages over 1,000+ requests; end to end p50/p95 over 50+ | Met: 1,000 stubbed requests; 85 real answers | `docs/RUNBOOK.md` section 2; `eval/results/load_c1_n1000_2026-12-08.report.json` |
| Tokens, estimated cost (price page and date), citation coverage, failure rate | Met | `docs/RUNBOOK.md` section 2 (Groq price page read 2026-12-08) |
| Docling tables, default-or-flag by the pre-set rule | Met | ADR 003, `docs/walkthrough/5f-docling.md` |
| No quality targets on Ragas; every shortfall diagnosed | Met | FINAL file: faithfulness zeros, false refusals and generator refusals read by hand |
| CI green on a clean clone, deterministic gate, red build shown | Met | ADR 004; CI runs #46-#48 green, run #49 red as designed |
| Tests: overlap rule, numeric header, prompt loading | Met | `tests/test_extract.py`, `tests/test_prompts.py` |
| Prompts versioned in YAML, version in traces and eval results | Met | ADR 001; `prompt_version` and `prompt_sha256` in `logs/requests.jsonl` and result files |
| Traces: IDs, prompt, response, tokens, per-stage latency, validation refusals included | Met | `app/core/request_log.py`, `app/core/observability.py`; walkthrough 5d |
| Injected-failure postmortem | Met | `docs/RUNBOOK.md` (provider outage drill, 2026-12-08) |
| No raw HTML from model output; provider limits return 503 with Retry-After | Met | `frontend/render.py` escapes; `app/api/routes.py` 503 path; tests |
| `docker build` and run from a clean clone | Met for the build | 2026-12-18: fresh `git clone` of `ws/s38-highlight` (8396bfd), `docker build` exit 0, the image imports the app and loads titles (layer cache warm, so not a cold-build time). Running needs the papers and indexes, which cannot be committed; steps in README and `docs/DEPLOYMENT.md` |
| Public AWS deployment: health check, rate limit, cap, no PDFs, budget set first | Met | `docs/DEPLOYMENT.md`; deployed 2026-12-17, titles confirmed in a browser 2026-12-18 |
| No secrets in repo or history; `.gitignore` covers `data/`, `venv/`, `.env` | Met at the 5A scan | `docs/CHANGES.md` 5A key scan |
| MIT licence; papers never committed | Met | `LICENSE`; `data/` gitignored |
| README, ARCHITECTURE, ADRs (D1-D3, RRF k, judge and generator, Docling), GAPS, CHANGES, walkthroughs, RUNBOOK | Met on `ws/5i-docs` | ADRs 001-008; `docs/walkthrough/5a`-`5i` |
| Understanding (5H): 12 stages, mock interview | **Not started** | Next workstream |
