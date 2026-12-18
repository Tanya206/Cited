# Walkthrough 5I: production README, architecture, decision records (2026-12-18)

## What changed and why

1. **README rewritten.** The old README was the early 57-line version: run commands and a
   note that the golden set was "blocked". The new one is what a reviewer reads first:
   - the pitch;
   - a diagram of both paths;
   - the measured results, each with n, date, config and the file it comes from;
   - the design decisions with their ADRs, quickstart, API, configuration and limitations;
   - a caveats section, which is the honest part. The golden set is self-written, so no number
     is an accuracy claim (D5).
2. **`docs/ARCHITECTURE.md` (new).** Every stage of the offline build and the query path, in a
   table: what it does, why this way, and the failure modes we actually found. It ends with
   what would break at 100x documents or 100 queries per second, and what to change.
3. **Three ADRs:**
   - **006, no LangChain orchestration (D2).** The pipeline is linear. Plain code keeps each
     stage visible, testable and traceable. LangChain appears only as the text splitter and
     inside Ragas.
   - **007, RRF constant.** k=10 had "no recorded reason" since the 2026-11 audit. It was now
     measured against the common default k=60 on both golden sets, with no LLM calls.
   - **008, generator and judge.** Why Groq serves the demo and NVIDIA NIM judges. It is built
     from the provider-terms research and the 5-item pilot, and covers fallbacks and caveats.

## See it yourself

```powershell
cd C:\Users\tanya\Desktop\Cited
git log --oneline main..ws/5i-docs
git diff main...ws/5i-docs --stat
```

Check that a README number is real. For example, the served page hit of 80/90:

```powershell
Select-String -Path eval\results\ladder_s30_2026-12-14\ladder_golden_v2_2026-12-14.md -Pattern "hybrid_expand_rerank \| 6"
```

Re-run the RRF comparison (about 10 minutes; no LLM calls): see ADR 007, "Verification".

## What to be able to say in an interview

- "Why RRF and not a weighted score sum?" RRF uses only ranks. BM25 scores and cosine
  similarities live on different scales, so adding them needs a calibration weight that would
  have to be tuned. A rank-based fusion has one constant, and I measured that constant (ADR 007).
- "Why no LangChain?" See ADR 006. The point is not that LangChain is bad. My pipeline has no
  branching, so a framework would add a layer without adding a capability. I can name the
  point where I would adopt LangGraph: run-time branching, tool loops, conversation state.
- "Why two LLM providers?" Separate budgets. The original blocker was evaluation and the demo
  burning one daily quota. And NIM's terms allow evaluation but not production, so it cannot
  serve the demo.
