"""Public links for cited papers, used when the demo does not serve PDFs (workstream 5G).

Most corpus PDFs are not redistributable, so the public demo links each citation to the paper's
own public page instead of serving the file. A doc ID that contains an arXiv identifier
("2010.11929v2", "Reference 15 2023_Segment_Anything_2304.02643v1") links to its arXiv abstract
page. Other papers are looked up in paper_links.json (doc ID -> URL); a paper with no verified
link gets None and the UI shows the paper name and page without a link.
"""

import json
import re
from functools import cache
from pathlib import Path

ARXIV_ID = re.compile(r"(?<![\d.])(\d{4}\.\d{4,5})(v\d+)?(?![\d])")
LINKS_FILE = Path(__file__).with_name("paper_links.json")


@cache
def _manual_links() -> dict[str, str]:
    if not LINKS_FILE.exists():
        return {}
    return json.loads(LINKS_FILE.read_text(encoding="utf-8"))


def source_url(doc_id: str) -> str | None:
    if doc_id in _manual_links():
        return _manual_links()[doc_id]
    match = ARXIV_ID.search(doc_id)
    if match:
        return f"https://arxiv.org/abs/{match.group(1)}{match.group(2) or ''}"
    return None
