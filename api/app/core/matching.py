"""Requirement -> matched / partial / missing, with the CV lines that prove it.

1. Exact taxonomy match: every skill of the requirement (or any one, for "A or B") is in the CV.
2. Otherwise, with embeddings (M3): the most similar CV lines decide. A line at or above
   MATCH_THRESHOLD matches, at or above PARTIAL_THRESHOLD is partial. When the requirement names a
   taxonomy skill the CV does not contain, similarity can give at most "partial": a related line
   ("Docker") is not proof of a named, missing skill ("Kubernetes").
3. Otherwise missing.
"""

from dataclasses import dataclass
from typing import Literal

from app.core.extraction import CVFacts, Requirement
from app.core.parsing import ParsedDocument
from app.core.semantic import MATCH_THRESHOLD, PARTIAL_THRESHOLD, SemanticInputs, ranked_lines

Status = Literal["matched", "partial", "missing"]
MatchMethod = Literal["taxonomy", "semantic"]

MAX_EVIDENCE_LINES = 3
# Lines from these sections show the skill being used, so they make better evidence than a list.
_STRONG_SECTIONS = frozenset({"experience", "projects"})


@dataclass(frozen=True)
class Evidence:
    line_id: str
    text: str
    similarity: float | None = None


@dataclass(frozen=True)
class RequirementMatch:
    requirement: Requirement
    status: Status
    matched_skills: tuple[str, ...]
    evidence: tuple[Evidence, ...]
    method: MatchMethod | None = None  # what decided matched/partial; None when missing
    similarity: float | None = None  # best line cosine, when embeddings were checked


def _evidence(doc: ParsedDocument, line_ids: list[str]) -> tuple[Evidence, ...]:
    order = {line.id: index for index, line in enumerate(doc.lines)}
    unique = sorted(set(line_ids), key=lambda line_id: order.get(line_id, len(order)))
    lines = [line for line_id in unique if (line := doc.line(line_id)) is not None]
    strong = [line for line in lines if line.section in _STRONG_SECTIONS]
    other = [line for line in lines if line.section not in _STRONG_SECTIONS]
    picked = (strong + other)[:MAX_EVIDENCE_LINES]
    picked.sort(key=lambda line: order[line.id])
    return tuple(Evidence(line.id, line.text) for line in picked)


def _taxonomy_match(requirement: Requirement, found: tuple[str, ...]) -> bool:
    if not requirement.skills or not found:
        return False
    if requirement.any_of:
        return True
    return len(found) == len(requirement.skills)


def _semantic_match(
    requirement: Requirement,
    found: tuple[str, ...],
    doc: ParsedDocument,
    semantic: SemanticInputs,
) -> RequirementMatch | None:
    vector = semantic.requirement_vectors.get(requirement.text)
    if vector is None or not semantic.line_vectors:
        return None
    ranked = ranked_lines(vector, semantic.line_vectors)
    best = ranked[0][1] if ranked else 0.0
    if best < PARTIAL_THRESHOLD:
        return RequirementMatch(requirement, "missing", found, (), None, round(best, 4))

    named_skill_missing = bool(requirement.skills)
    status: Status = "matched" if best >= MATCH_THRESHOLD and not named_skill_missing else "partial"
    evidence: list[Evidence] = []
    for line_id, score in ranked[:MAX_EVIDENCE_LINES]:
        line = doc.line(line_id)
        if line is not None and score >= PARTIAL_THRESHOLD:
            evidence.append(Evidence(line.id, line.text, round(score, 4)))
    return RequirementMatch(requirement, status, found, tuple(evidence), "semantic", round(best, 4))


def match_requirement(
    requirement: Requirement, cv: CVFacts, doc: ParsedDocument, semantic: SemanticInputs | None = None
) -> RequirementMatch:
    found = tuple(skill for skill in requirement.skills if skill in cv.skill_lines)
    if _taxonomy_match(requirement, found):
        line_ids = [line_id for skill in found for line_id in cv.skill_lines[skill]]
        return RequirementMatch(requirement, "matched", found, _evidence(doc, line_ids), "taxonomy")
    if semantic is not None and (result := _semantic_match(requirement, found, doc, semantic)) is not None:
        return result
    return RequirementMatch(requirement, "missing", found, ())


def match_requirements(
    requirements: tuple[Requirement, ...],
    cv: CVFacts,
    doc: ParsedDocument,
    semantic: SemanticInputs | None = None,
) -> list[RequirementMatch]:
    return [match_requirement(requirement, cv, doc, semantic) for requirement in requirements]
