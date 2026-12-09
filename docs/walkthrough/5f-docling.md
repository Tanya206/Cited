# 5F walkthrough: Docling tables

## The problem in one paragraph

Research papers keep their results in tables, and PyMuPDF reads most tables badly: it found
178, trusted 23, and missed every table drawn with horizontal rules only (booktabs). Answers to
table questions were the weakest part of the system. Docling, an IBM document-layout model,
reads clean results tables almost perfectly but makes three kinds of mistakes we had seen:
two side-by-side tables merged into one, merged cells collapsed, pseudocode read as a table.

## The design, and why

1. **Separate venv.** Docling pulls its own torch and transformers. It runs once, offline, in
   `..\docling_test`, and writes plain JSON per paper (`data/docling_tables/<doc_id>.json`). The
   serving code never imports it, so the Docker image does not grow.
2. **Flag, don't trust.** Each table gets flags for the three known failure modes; flagged tables
   stay in the JSON for inspection but are not embedded. 229 of 308 passed.
3. **Add, never delete** (decision D1/D4). Docling tables are extra chunks with their own IDs
   (`_d000`), so no body text disappears and no existing chunk ID changes.
4. **Decide by a rule written before the run.** Table answers had to improve by at least 3 of 29
   and v1 page hit could drop by at most 1 of 60. Writing the rule first means the result cannot
   be argued into a "win" afterwards.

## The result

Table answers 15/29 -> 21/29; v1 page hit 48/60 -> 48/60. Rule met, so Docling is the default.
Honest framing: 8 items gained, 2 lost, McNemar p = 0.109, so with 29 questions this is a
promising effect, not a proven one. Full table and caveats: `docs/decisions/003-docling-tables.md`.

## See it yourself

What Docling extracted from the DEC paper (look at Table 2: exact headers and percentages):

```powershell
.\venv\Scripts\python.exe -c "import json; d=json.load(open('data/docling_tables/1511.06335v2.json',encoding='utf-8')); print(d['tables'][1]['markdown'])"
```

Which BYOL tables were flagged and why (tables 1 and 2 are the side-by-side merge):

```powershell
.\venv\Scripts\python.exe -c "import json; [print(t['table_index'], t['page_number'], t['flags']) for t in json.load(open('data/docling_tables/2006.07733v3.json',encoding='utf-8'))['tables']]"
```

Both table scores, item by item:

```powershell
.\venv\Scripts\python.exe -m eval.table_answer_metric --answers eval\results\table_answers_pymupdf_2026-12-08.jsonl
```

```powershell
.\venv\Scripts\python.exe -m eval.table_answer_metric --answers eval\results\table_answers_docling_2026-12-08.jsonl
```

## Interview point

"I didn't swap the parser; I added a second one where the first was weak, kept everything the
first one produced, filtered the second one's known failure modes, and decided with a metric I
fixed in advance. The gain was +6 of 29 table answers with no retrieval regression, and I say
plainly that 29 questions can't make it significant."

## Follow-up 2026-12-09: no Docling chunk is cut off any more

The owner asked whether the 49 truncated chunks lost information. Measured: only the vector
search lost the ends (BM25 and the generator had the full text), no table question's numbers
were in a cut-off part, and most of the loss came from one bad table. The real causes were in
our chunker, not in the model's 512-token limit:

- Every dash in a markdown separator row (`|------|`) is a token. A third of all Docling table
  tokens were dashes. Now compacted to `|---|`.
- The caption was added after the row budget. Now it counts, and long captions are shortened
  (the full caption is still its own PyMuPDF caption chunk).
- MAE Table 1 was six tables merged under an empty header row. Now flagged and not embedded.

See it yourself (the tokenizer splitting dashes, then the new chunk sizes):

```powershell
.\venv\Scripts\python.exe -c "from app.core.chunking import TOKENIZER; print(TOKENIZER.tokenize('|------|---|'))"
```

```powershell
.\venv\Scripts\python.exe -c "import json; c=[json.loads(l) for l in open('data/chunks.jsonl',encoding='utf-8')]; d=[x for x in c if x.get('table_source')=='docling']; print(len(c), len(d), max(x['token_count'] for x in d))"
```

Expect `3031 260 505`. Results did not move: table answers 21/29, v1 page hit 48/60
(ADR 003 addendum). Interview point: "Before switching to a long-context embedder, I checked
where the tokens went. A third were markdown dashes."
