"""Eval metrics (M5): extracted requirements and CV skills against labelled pairs. Pure.

Requirement matching: an extracted requirement and a labelled one are the same requirement when
they share a taxonomy skill or enough content words (Jaccard >= WORD_OVERLAP). Pairs are assigned
one-to-one, best first. Precision = matched / extracted, recall = matched / labelled.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from app.core.taxonomy import Taxonomy

WORD_OVERLAP = 0.4
_WORD = re.compile(r"[a-z0-9+#.]+")
_STOP = frozenset(
    {
        "a",
        "an",
        "and",
        "or",
        "the",
        "of",
        "in",
        "on",
        "for",
        "with",
        "to",
        "as",
        "by",
        "at",
        "from",
        "such",
        "similar",
        "another",
        "other",
        "our",
        "your",
        "you",
        "we",
        "using",
        "use",
        "experience",
        "experienced",
        "knowledge",
        "strong",
        "good",
        "solid",
        "years",
        "year",
        "plus",
        "including",
        "e.g",
        "skills",
        "ability",
        "working",
        "work",
    }
)


@dataclass(frozen=True)
class LabelledRequirement:
    text: str
    kind: str


@dataclass(frozen=True)
class PairScore:
    extracted: int
    labelled: int
    matched: int
    kind_correct: int
    skills_predicted: int
    skills_expected: int
    skills_correct: int
    years_correct: bool
    unmatched_extracted: tuple[str, ...]
    unmatched_labelled: tuple[str, ...]
    missed_skills: tuple[str, ...]
    extra_skills: tuple[str, ...]


def content_words(text: str) -> frozenset[str]:
    words = (w.strip(".") for w in _WORD.findall(text.lower()))
    return frozenset(w for w in words if len(w) > 1 and w not in _STOP)


def similarity(a: str, b: str, taxonomy: Taxonomy) -> float:
    """0 when unrelated; >= 1 when they share a taxonomy skill; else the word Jaccard if high enough."""
    skills_a, skills_b = set(taxonomy.find(a)), set(taxonomy.find(b))
    shared = len(skills_a & skills_b)
    words_a, words_b = content_words(a), content_words(b)
    union = words_a | words_b
    jaccard = len(words_a & words_b) / len(union) if union else 0.0
    if shared:
        return shared + jaccard
    return jaccard if jaccard >= WORD_OVERLAP else 0.0


def match_requirements(
    extracted: Sequence[tuple[str, str]], labelled: Sequence[LabelledRequirement], taxonomy: Taxonomy
) -> list[tuple[int, int]]:
    """One-to-one (extracted index, labelled index) pairs, best similarity first."""
    candidates = [
        (score, i, j)
        for i, (text, _) in enumerate(extracted)
        for j, label in enumerate(labelled)
        if (score := similarity(text, label.text, taxonomy)) > 0
    ]
    candidates.sort(key=lambda c: (-c[0], c[1], c[2]))
    used_i: set[int] = set()
    used_j: set[int] = set()
    pairs: list[tuple[int, int]] = []
    for _, i, j in candidates:
        if i not in used_i and j not in used_j:
            pairs.append((i, j))
            used_i.add(i)
            used_j.add(j)
    return sorted(pairs)


def score_pair(
    extracted: Sequence[tuple[str, str]],
    labelled: Sequence[LabelledRequirement],
    years_extracted: int | None,
    years_labelled: int | None,
    skills_predicted: Sequence[str],
    skills_expected: Sequence[str],
    taxonomy: Taxonomy,
) -> PairScore:
    pairs = match_requirements(extracted, labelled, taxonomy)
    matched_i = {i for i, _ in pairs}
    matched_j = {j for _, j in pairs}
    predicted, expected = set(skills_predicted), set(skills_expected)
    return PairScore(
        extracted=len(extracted),
        labelled=len(labelled),
        matched=len(pairs),
        kind_correct=sum(1 for i, j in pairs if extracted[i][1] == labelled[j].kind),
        skills_predicted=len(predicted),
        skills_expected=len(expected),
        skills_correct=len(predicted & expected),
        years_correct=years_extracted == years_labelled,
        unmatched_extracted=tuple(t for i, (t, _) in enumerate(extracted) if i not in matched_i),
        unmatched_labelled=tuple(lab.text for j, lab in enumerate(labelled) if j not in matched_j),
        missed_skills=tuple(sorted(expected - predicted)),
        extra_skills=tuple(sorted(predicted - expected)),
    )


def ratio(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 0.0


@dataclass(frozen=True)
class Totals:
    requirement_precision: float
    requirement_recall: float
    kind_accuracy: float
    skill_precision: float
    skill_recall: float
    years_accuracy: float


def totals(scores: Sequence[PairScore]) -> Totals:
    """Micro-averaged over all pairs."""
    matched = sum(s.matched for s in scores)
    return Totals(
        requirement_precision=ratio(matched, sum(s.extracted for s in scores)),
        requirement_recall=ratio(matched, sum(s.labelled for s in scores)),
        kind_accuracy=ratio(sum(s.kind_correct for s in scores), matched),
        skill_precision=ratio(sum(s.skills_correct for s in scores), sum(s.skills_predicted for s in scores)),
        skill_recall=ratio(sum(s.skills_correct for s in scores), sum(s.skills_expected for s in scores)),
        years_accuracy=ratio(sum(1 for s in scores if s.years_correct), len(scores)),
    )
