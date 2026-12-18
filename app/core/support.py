"""Check that an answer is supported by the chunks it cites (gap S20).

Citation validation in ``generation.py`` proves only that cited chunk IDs exist among the
reranked chunks. Probe R08 (NeRF, not in the corpus) was answered from the model's own
knowledge with two valid IDs pointing at unrelated chunks. This module scores whether the
cited text actually supports each answer sentence. Two scorers, compared in
``eval/support_eval.py`` before either was wired into the API:

- ``lexical_support``: share of a sentence's content words found in the cited text, and
  every number in the sentence must appear there (or be the difference of two numbers the
  sentence states). No model, microseconds.
- ``NliSupport``: a local NLI cross-encoder; probability that a short window of a cited
  chunk (premise) entails the sentence (hypothesis).

An answer is only as supported as its weakest sentence, so both return the minimum over
sentences.
"""

from __future__ import annotations

import re
import unicodedata

from app.core.paper_links import strip_paper_ids

NLI_MODEL_NAME = "cross-encoder/nli-deberta-v3-xsmall"

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9(\"'])")
# Abbreviations whose full stop does not end a sentence ("77.0 % vs. 65.1 %").
_ABBREVIATIONS = re.compile(r"\b(vs|e\.g|i\.e|et al|cf|approx|Fig|Tab|Eq|resp)\.\s+", re.IGNORECASE)
_PLACEHOLDER = "․"  # one-dot leader: stands in for a protected full stop while splitting
# Chunk IDs the model sometimes pastes into the prose, e.g. 2304.09874v1_c0043.
_CHUNK_ID = re.compile(r"\S+_c\d{4}\b")
# 2,400 -> 2400 so a thousands separator does not split one number into two.
_THOUSANDS = re.compile(r"(?<=\d),(?=\d{3}\b)")
# 120k -> 120000, so "approximately 120k vehicles" supports "120,000 vehicles".
_KILO = re.compile(r"\b(\d+(?:\.\d+)?)\s?k\b")
_WORD = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")
_NUMBER = re.compile(r"\d+(?:\.\d+)?")
_FOOTNOTE_DIGITS = re.compile(r"(?<=[a-z]{3})\d{1,2}$")
_STOPWORDS = frozenset(
    "the a an and or of to in on for with by from as at is are was were be been being this that "
    "these those it its into than then which who whom whose what when where how why their there "
    "they them such can could may might will would should does do did not no but also each per "
    "using used use uses based both between over under more most less only other first second "
    "paper method approach model models results reported reports report shows show table".split()
)


# Words that carry no checkable claim on their own.
_NOTHING_TO_CHECK = frozenset({"yes", "no", "correct", "incorrect", "true", "false"})


def _fold(text: str) -> str:
    folded = _THOUSANDS.sub("", unicodedata.normalize("NFKC", text).casefold())
    return _KILO.sub(lambda match: f"{float(match.group(1)) * 1000:g}", folded)


# A list marker ("1. ", "2) ") before a capitalised item. Only removed when the answer has a
# numbered list (markers 1 and 2 both present), so a sentence ending in an integer ("reached 85.
# The ...") keeps its number and is still checked.
_ENUMERATOR = re.compile(
    r"(?:(?<=^)|(?<=[\s:;]))"
    r"(?:\((?P<paren>\d{1,2})\)(?=\s+\w)"  # inline "(1) initialise ... (2) assign ..." (G124)
    r"|(?P<dot>\d{1,2})[.)](?=\s+[*_]*[A-Z(]))"  # "1. Sort ..." or "1) Sort ..." (G09)
)


def _marker_number(match: re.Match) -> int:
    return int(match.group("paren") or match.group("dot"))


def strip_list_markers(text: str) -> str:
    """Remove numbered-list markers, which are not claims (gap S32: G09's "1." and "4." were
    read as numbers missing from the evidence, and a correct answer scored 0)."""
    markers = {_marker_number(match) for match in _ENUMERATOR.finditer(text)}
    if not {1, 2} <= markers:
        return text
    run = set()
    while len(run) + 1 in markers:
        run.add(len(run) + 1)
    return _ENUMERATOR.sub(lambda match: "" if _marker_number(match) in run else match.group(0), text)


def split_sentences(answer: str) -> list[str]:
    """Split on sentence-final punctuation; keeps decimals (85.5) and "vs." intact."""
    text = " ".join(strip_list_markers(unicodedata.normalize("NFKC", answer)).split())
    text = _CHUNK_ID.sub("", text)
    # Paper IDs ("2025362135", "1210.5644v1") name a paper; a number inside one is not a claim
    # to check against the evidence (gap S39).
    text = " ".join(strip_paper_ids(text).split())
    protected = _ABBREVIATIONS.sub(lambda match: match.group(0).replace(".", _PLACEHOLDER), text)
    parts = _SENTENCE_SPLIT.split(protected)
    return [part.replace(_PLACEHOLDER, ".").strip() for part in parts if part.strip()]


def _content_words(text: str) -> set[str]:
    return {word for word in _WORD.findall(_fold(text)) if len(word) > 2 and word not in _STOPWORDS}


def _numbers(text: str) -> set[str]:
    return set(_NUMBER.findall(_fold(text)))


def _derived(number: str, operands: set[str]) -> bool:
    """True if ``number`` is the difference of two supported numbers in the same sentence.

    Answers compare cited values ("11.9 points higher: 77.0 vs 65.1"); the difference is
    arithmetic on supported numbers, not an invented one. Matched at the precision written.
    """
    decimals = len(number.split(".")[1]) if "." in number else 0
    values = [float(value) for value in operands if value != number]
    target = float(number)
    return any(round(abs(a - b), decimals) == target for i, a in enumerate(values) for b in values[i + 1 :])


def lexical_support(answer: str, cited_texts: list[str]) -> dict:
    """Score each sentence by word coverage; a number missing from the cited text scores 0,
    unless it is the difference of two supported numbers stated in the same sentence."""
    evidence = " ".join(cited_texts)
    evidence_numbers = _numbers(evidence)
    evidence_words = _content_words(evidence) | evidence_numbers
    # Footnote and affiliation marks are extracted glued to the word ("Tanya Sharma1"), so the
    # evidence also counts the word without its trailing digits (gap S39). Evidence side only:
    # an answer's "gpt4" is not loosened to "gpt".
    evidence_words |= {_FOOTNOTE_DIGITS.sub("", word) for word in evidence_words if _FOOTNOTE_DIGITS.search(word)}
    sentences = []
    for sentence in split_sentences(answer):
        words = _content_words(sentence) - _NOTHING_TO_CHECK
        stated = _numbers(sentence)
        if not words and not stated:
            # "Yes." states nothing checkable; the sentences around it carry the claim (G104
            # was refused for its leading "Yes." on 2026-12-08). Skipped, not scored.
            sentences.append({"sentence": sentence, "coverage": None, "missing_numbers": [], "score": None})
            continue
        coverage = len(words & evidence_words) / len(words) if words else 1.0
        missing_numbers = sorted(
            number for number in stated - evidence_numbers if not _derived(number, stated & evidence_numbers)
        )
        sentences.append(
            {
                "sentence": sentence,
                "coverage": round(coverage, 3),
                "missing_numbers": missing_numbers,
                "score": 0.0 if missing_numbers else round(coverage, 3),
            }
        )
    scored = [entry["score"] for entry in sentences if entry["score"] is not None]
    # An answer with nothing checkable at all (a bare "Yes.") cannot be verified: score 0.
    return {"score": min(scored, default=0.0), "sentences": sentences}


def premise_windows(text: str, size: int = 2) -> list[str]:
    """Overlapping windows of ``size`` sentences (or table lines) from one chunk.

    NLI models are trained on short premises; a whole 400-token chunk as the premise scored
    59 of 61 judge-perfect answers below 0.4 (first run of eval/support_eval.py, 2026-12-08).
    """
    units = [unit for line in text.splitlines() for unit in split_sentences(line) if unit.strip()]
    if len(units) <= size:
        return [" ".join(units)] if units else []
    return [" ".join(units[i : i + size]) for i in range(len(units) - size + 1)]


class NliSupport:
    """Entailment of each answer sentence by its best cited window, from a local model."""

    def __init__(self, model_name: str = NLI_MODEL_NAME) -> None:
        from sentence_transformers import CrossEncoder

        self.model_name = model_name
        self.model = CrossEncoder(model_name)
        labels = {label.lower(): int(index) for index, label in self.model.config.id2label.items()}
        self.entailment_index = labels["entailment"]

    def score(self, answer: str, cited_texts: list[str]) -> dict:
        import numpy as np

        sentences = split_sentences(answer)
        windows = [window for text in cited_texts for window in premise_windows(text)]
        if not sentences or not windows:
            return {"score": 0.0, "sentences": []}
        pairs = [(premise, sentence) for sentence in sentences for premise in windows]
        logits = np.asarray(self.model.predict(pairs, show_progress_bar=False), dtype=float)
        logits = logits - logits.max(axis=1, keepdims=True)
        probabilities = np.exp(logits) / np.exp(logits).sum(axis=1, keepdims=True)
        entailment = probabilities[:, self.entailment_index].reshape(len(sentences), len(windows))
        per_sentence = [
            {"sentence": sentence, "score": round(float(row.max()), 4), "best_window": windows[int(row.argmax())]}
            for sentence, row in zip(sentences, entailment, strict=True)
        ]
        return {"score": min(entry["score"] for entry in per_sentence), "sentences": per_sentence}
