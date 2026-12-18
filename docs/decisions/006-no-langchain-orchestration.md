# 006: A hand-written linear pipeline, no LangChain orchestration

Date: 2026-12-18 (the decision dates from the 2026-11-18 audit). Status: accepted. Decision D2.

## Context

The project spec (a tutorial video) suggests LangChain to orchestrate the RAG pipeline. Cited
answers a question in one fixed sequence, in `app/api/routes.py`:

validate the question -> hybrid retrieval (Chroma vector search + bm25s) -> Reciprocal Rank
Fusion -> cross-encoder rerank to 6 -> one LLM call returning JSON with chunk IDs -> citation-ID
validation (one repair call) -> lexical support check -> answer or refusal.

There are no branches chosen by a model, no tool calls, no loops and no conversation state.

## Decision

Orchestrate in plain Python. Use LangChain only where a single utility is useful or where a
dependency requires it:

- `langchain-text-splitters` (`RecursiveCharacterTextSplitter`) in `app/core/chunking.py`.
- `langchain-openai` (`ChatOpenAI`) in `eval/run_ragas.py`, because Ragas 0.3 calls its judge
  through a LangChain chat model. Offline evaluation only, never in the served path.

## Why

1. **Every stage is visible and testable on its own.** RRF is 15 lines
   (`app/core/retrieval.py`), so its constant is a measured choice (ADR 007), not a library
   default. Citation IDs and support are checked in code we own (`app/core/generation.py`,
   `app/core/support.py`), and each has unit tests.
2. **Per-stage tracing is direct.** The request log and Langfuse record validate, retrieve,
   rerank, generate and support timings (`timings_ms` in `logs/requests.jsonl`) without a
   callback layer.
3. **Fewer moving parts in the image.** The served path does not depend on LangChain's release
   cadence. (LangChain packages are still installed, because Ragas needs them.)
4. **No capability is missing.** A chain would wrap the same six calls.

## Consequences

- Swapping a component (another reranker, another vector store) means editing our code, not
  changing a config line in a framework. With one of each, that cost is small.
- We do not get LangChain's integrations for free (document loaders, retrievers). We use
  PyMuPDF and Docling directly because extraction quality was the main problem (gaps S25, S27,
  S30), and a generic loader would have hidden it.

## When a framework would be justified

- Branching or loops chosen at run time: query rewriting with retries, agentic tool use,
  multi-hop retrieval that decides whether to search again. LangGraph fits that shape
  (`docs/EVALUATION.md` records the same reasoning).
- Conversation memory or long-running stateful sessions.
- Many interchangeable providers or stores that must be switched by configuration.

## Alternatives considered

- **LangChain LCEL chain for the whole path.** Matches the spec; adds an abstraction over six
  calls and makes per-stage timing and the support check harder to see. Rejected.
- **LlamaIndex.** Same trade-off, with its own index format replacing Chroma and bm25s. Rejected.
