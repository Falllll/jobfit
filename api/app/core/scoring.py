"""The fit score: fixed weights, computed in code only. The LLM never sees or changes the number.

Weights (DESIGN.md §3): must-have 50, nice-to-have 15, experience years 20, semantic 15.
Normally all four parts count. A part that cannot be measured (a JD with no nice-to-have
requirements, or embeddings that failed for this one analysis) is left out and the remaining weights
are renormalised to 100. The
breakdown always lists every component and says which ones were left out and why.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal

from app.core.matching import RequirementMatch

ComponentName = Literal["must", "nice", "years", "semantic"]

WEIGHTS: dict[ComponentName, int] = {"must": 50, "nice": 15, "years": 20, "semantic": 15}
STATUS_VALUE = {"matched": 1.0, "partial": 0.5, "missing": 0.0}

SEMANTIC_UNAVAILABLE = (
    "Not available for this analysis: the embedding model did not answer, so its weight is spread over "
    "the other parts."
)
NO_MUST = "The job description lists no must-have requirements."
NO_NICE = "The job description lists no nice-to-have requirements."


@dataclass(frozen=True)
class Component:
    name: ComponentName
    weight: int  # nominal weight out of 100
    available: bool
    value: float | None  # 0..1, None when not available
    effective_weight: float = 0.0  # weight after renormalising over available components
    points: float = 0.0  # effective_weight * value
    note: str | None = None
    counts: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class ScoreResult:
    score: int
    components: tuple[Component, ...]
    available_weight: int

    def component(self, name: ComponentName) -> Component:
        return next(c for c in self.components if c.name == name)


def round_half_up(value: float) -> int:
    return int(value + 0.5)


def _requirements_component(
    name: ComponentName, matches: Sequence[RequirementMatch], empty_note: str
) -> Component:
    counts = {"matched": 0, "partial": 0, "missing": 0}
    for match in matches:
        counts[match.status] += 1
    counts["total"] = len(matches)
    if not matches:
        return Component(name, WEIGHTS[name], available=False, value=None, note=empty_note, counts=counts)
    value = sum(STATUS_VALUE[match.status] for match in matches) / len(matches)
    return Component(name, WEIGHTS[name], available=True, value=value, counts=counts)


def years_value(required_years: int | None, found_years: float) -> float:
    """min(found / required, 1); 1 when the JD asks for no particular number of years."""
    if not required_years:
        return 1.0
    return min(max(found_years, 0.0) / required_years, 1.0)


def compute_score(
    matches: Sequence[RequirementMatch],
    required_years: int | None,
    found_years: float,
    semantic_similarity: float | None = None,
) -> ScoreResult:
    must = [m for m in matches if m.requirement.kind == "must"]
    nice = [m for m in matches if m.requirement.kind == "nice"]

    raw = [
        _requirements_component("must", must, NO_MUST),
        _requirements_component("nice", nice, NO_NICE),
        Component("years", WEIGHTS["years"], available=True, value=years_value(required_years, found_years)),
        (
            Component("semantic", WEIGHTS["semantic"], available=False, value=None, note=SEMANTIC_UNAVAILABLE)
            if semantic_similarity is None
            else Component(
                "semantic", WEIGHTS["semantic"], available=True, value=min(max(semantic_similarity, 0.0), 1.0)
            )
        ),
    ]

    available_weight = sum(c.weight for c in raw if c.available)
    components: list[Component] = []
    for c in raw:
        if not c.available or c.value is None:
            components.append(c)
            continue
        effective = c.weight * 100 / available_weight
        components.append(
            Component(
                c.name,
                c.weight,
                available=True,
                value=c.value,
                effective_weight=effective,
                points=effective * c.value,
                note=c.note,
                counts=c.counts,
            )
        )

    total = sum(c.points for c in components)
    score = min(max(round_half_up(total), 0), 100)
    return ScoreResult(score=score, components=tuple(components), available_weight=available_weight)
