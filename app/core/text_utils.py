"""Shared text normalization for PDF-derived evidence matching."""

import unicodedata
from typing import Any

# The Latin ligature block (U+FB00-FB06) mapped to its letters. Only these seven characters:
# full NFKC would also rewrite 280² as 2802 and split loose accents in author names
# (measured over data/chunks.jsonl, 2026-12-13; gap S27).
LIGATURES = str.maketrans(
    {
        "ﬀ": "ff",
        "ﬁ": "fi",
        "ﬂ": "fl",
        "ﬃ": "ffi",
        "ﬄ": "ffl",
        "ﬅ": "st",  # long s + t
        "ﬆ": "st",
    }
)


def fold_ligatures(value: Any) -> Any:
    """Replace ligature characters with plain letters in a string, or in every string inside
    a JSON-like structure of dicts and lists. Other values are returned unchanged."""
    if isinstance(value, str):
        return value.translate(LIGATURES)
    if isinstance(value, list):
        return [fold_ligatures(item) for item in value]
    if isinstance(value, dict):
        return {key: fold_ligatures(item) for key, item in value.items()}
    return value


def normalize(text: str) -> str:
    """Fold PDF ligatures and whitespace before comparing human-copied quotes."""
    return " ".join(unicodedata.normalize("NFKC", text).split())


def match_key(text: str) -> str:
    """Collapse text to letters and digits so wrapped-line hyphenation still matches.

    PDF extraction keeps the hyphen it inserted at a line break
    (``cor- related views``) while a person copying the quote writes
    ``correlated views``. Reducing both sides to alphanumeric characters
    makes those forms compare equal, and digits are preserved so that
    ``0.99`` and ``0.999`` can never be confused for one another.
    """
    folded = unicodedata.normalize("NFKC", text).casefold()
    return "".join(character for character in folded if character.isalnum())
