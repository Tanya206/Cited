"""HTML helpers for the Streamlit UI.

Anything that comes from the model or the corpus is escaped before it is placed inside
HTML. The answer text is shaped by the user's question and by text in the papers, so
rendering it raw would let either one inject markup or script into the page.
"""

import html
import json
import re
from functools import cache
from pathlib import Path

# Same file the API uses for citation titles (app/core/paper_titles.json, gap S37). Read
# directly so the UI does not import the API package.
TITLES_FILE = Path(__file__).resolve().parents[1] / "app" / "core" / "paper_titles.json"


@cache
def load_titles() -> dict[str, str]:
    if not TITLES_FILE.exists():
        return {}
    return json.loads(TITLES_FILE.read_text(encoding="utf-8"))


def humanise(answer: str, titles: dict[str, str]) -> str:
    """Replace any paper ID written in the answer prose with the paper's title.

    Display only: the API, the eval scripts and the CI gate keep the raw answer. Measured
    need on 2026-12-18: 0 of 90 answers in eval/answer_runs_v2_2026-12-15.jsonl contain a
    paper ID, so this is a safety net, not a fix for an observed failure. Citations are a
    separate field of the response, not markers inside the text, so there is nothing to
    skip. One regex pass with the longest IDs first: "Reference 13 ..." is never matched as
    "Reference 1", and an inserted title is never rewritten again. An ID matches only as a
    whole token, so "macqueen" inside a longer word is left alone.
    """
    if not titles:
        return answer
    ids = sorted(titles, key=len, reverse=True)
    pattern = re.compile(r"(?<![\w.])(?:" + "|".join(re.escape(i) for i in ids) + r")(?![\w])")
    return pattern.sub(lambda m: titles[m.group(0)], answer)


def answer_card_html(answer: str, titles: dict[str, str] | None = None) -> str:
    """Return the answer as escaped text inside the styled card, keeping line breaks."""
    shown = humanise(answer, load_titles() if titles is None else titles)
    safe = html.escape(shown, quote=True).replace("\n", "<br>")
    return f"<div class='answer-card'><p>{safe}</p></div>"
