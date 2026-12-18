# 008: Generator on Groq (gpt-oss-20b), Ragas judge on NVIDIA NIM (Nemotron-3 Ultra)

Date: 2026-12-18 (decision taken 2026-11-19, workstream 5B). Status: accepted.

## Context

Two LLM roles:

- **Generator:** writes the cited answer behind the public demo.
- **Judge:** scores answers offline with Ragas.

The constraints were:

- Rule 11: free only, no card, terms read from the provider's own pages.
- The 2026-11 blocker: the judge reused the generator's Groq key, so evaluation and the demo
  burned one daily token budget (`docs/PROBLEMS_ENCOUNTERED.md`). Ragas makes several judge
  calls per item.

Evidence: `docs/research/llm-providers.md` (terms and limits read 2026-11-18/19, cited per row)
and `eval/results/ragas_pilot_2026-11-19.md` (5-item pilot, gate G2).

## Decision

**Generator: Groq, `openai/gpt-oss-20b`.**
- Temperature 0, JSON output with chunk IDs.
- Prompt in `prompts/answer_v1.yaml`.

**Judge: NVIDIA NIM, `nvidia/nemotron-3-ultra-550b-a55b`.**
- 4,096 output tokens; answer-relevancy embeddings from the local `BAAI/bge-small-en-v1.5`.
- Configured only through `RAGAS_*` variables, and recorded in every result file.

## Why

Generator:
- Groq is the only surveyed free option whose terms allow serving a public demo without a card:
  - Cerebras needs a payment method.
  - Gemini's free tier may not serve EEA users and allows human review of prompts.
  - NIM's trial is "evaluation, not production".
  - Local Ollama would need a GPU the AWS instance does not have.
- Groq does not retain inference data by default.
- Measured cost: 2,830 tokens per answer (mean of 5; 69% of output is reasoning) and 0 repair
  calls. On the server, 2,698-3,320 tokens and 0.9-4.1 s to generate (`docs/DEPLOYMENT.md`).
- Limit: 8K tokens per minute and 200K tokens per day for this model (the owner's limits page,
  2026-11-19). That is about 2 answers per minute and 45-65 per day, so the demo is capped at
  60 answers per day and 2 per minute per visitor.

Judge:
- A separate provider means a separate budget, so evaluation no longer competes with the demo.
- NIM's terms allow internal evaluation.
- Nemotron-3 Ultra was picked by a probe and a head-to-head, not by name:
  - Mistral Large 4 timed out on the first metric.
  - Kimi and GLM timed out at 180 s.
  - Gemma-4-31b worked but took about 40 s per call, against about 16 s for Nemotron.
  - On the 5 pilot answers both judges agreed 5/5, and the one informative item (G09) was
    checked by hand.
- The final run (n=73) cost 730 judge calls, 1.03M prompt + 0.46M completion tokens
  (`eval/results/FINAL_2026-12-16.md`).

## Consequences and caveats

- **Weak agreement evidence.** In the pilot, 4 of 5 items sat at the ceiling, and a
  second-judge check on a larger sample was not completed (NIM queued the second judge). One
  judge, one run.
- **The generator is not deterministic at temperature 0.** G124 gave three different answers
  on three collections. Eval answers are collected once and re-scored, never re-generated
  silently.
- **NIM may use submitted content to improve its products.** Acceptable for paper excerpts,
  with no personal data sent.
- **Fallbacks if a free tier disappears:**
  - Generator: another Groq model with its own budget (`openai/gpt-oss-120b`, same limits,
    changed with `LLM_MODEL`), then any OpenAI-compatible endpoint through `LLM_BASE_URL`.
  - Judge: local Ollama, slow on CPU, and small local judges are unproven here.

## Alternatives considered

- **Judge on the same Groq key:** the original setup, and the cause of the quota blocker.
  Rejected.
- **A small local judge (Ollama 7B):** free and private, but the available models are about 2
  years old, with no evidence they judge faithfulness reliably, and slow on CPU. Kept as a
  fallback only.
- **A larger Groq generator (gpt-oss-120b):** the same limits and its own budget. Not measured
  head-to-head on the golden set, so not adopted. It is the first fallback.
