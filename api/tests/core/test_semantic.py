import pytest

from app.core.dates import YearMonth
from app.core.extraction import Requirement, extract_cv, requirement_for
from app.core.matching import match_requirement
from app.core.parsing import parse_pages
from app.core.semantic import (
    MATCH_THRESHOLD,
    PARTIAL_THRESHOLD,
    QUERY_INSTRUCTION,
    SemanticInputs,
    cosine,
    embeddable_lines,
    ranked_lines,
    requirement_query,
    scale_document_similarity,
)
from app.taxonomy_loader import get_taxonomy

CV = "\n".join(
    [
        "Jordan Sample",
        "Experience",
        "Backend Developer, Contoso Labs, 2021 - Present",
        "- Built REST APIs for the billing team",
        "- Mentored two junior developers",
        "Skills",
        "Docker, Linux",
    ]
)


def unit(*weights: float) -> list[float]:
    return list(weights)


def test_cosine() -> None:
    assert cosine([1, 0], [1, 0]) == pytest.approx(1.0)
    assert cosine([1, 0], [0, 1]) == pytest.approx(0.0)
    assert cosine([1, 1], [1, 0]) == pytest.approx(0.7071, abs=1e-4)
    assert cosine([], []) == 0.0
    assert cosine([0, 0], [1, 0]) == 0.0
    assert cosine([1, 2], [1, 2, 3]) == 0.0


def test_thresholds_are_ordered() -> None:
    assert 0 < PARTIAL_THRESHOLD < MATCH_THRESHOLD < 1


def test_embeddable_lines_skip_headings_and_fragments() -> None:
    doc = parse_pages([CV])
    assert [line.id for line in embeddable_lines(doc)] == ["L1", "L3", "L4", "L5", "L7"]
    texts = [line.text for line in embeddable_lines(doc)]
    assert "Experience" not in texts
    assert "Skills" not in texts
    assert "- Built REST APIs for the billing team" in texts


def test_query_has_instruction() -> None:
    assert requirement_query("REST API design").startswith(QUERY_INSTRUCTION)


def test_ranked_lines_best_first() -> None:
    ranked = ranked_lines([1, 0], {"L1": [0, 1], "L2": [1, 0], "L3": [1, 1]})
    assert [line_id for line_id, _ in ranked] == ["L2", "L3", "L1"]


@pytest.mark.parametrize(("raw", "scaled"), [(0.0, 0.0), (0.4, 0.0), (0.6, 0.5), (0.8, 1.0), (0.95, 1.0)])
def test_document_similarity_scaling(raw: float, scaled: float) -> None:
    assert scale_document_similarity(raw) == pytest.approx(scaled)


def match_with(requirement: Requirement, line_scores: dict[str, float]):  # type: ignore[no-untyped-def]
    """Vectors chosen so that cosine(requirement, line) is exactly the given score."""
    taxonomy = get_taxonomy()
    doc = parse_pages([CV])
    cv = extract_cv(doc, taxonomy, YearMonth(2026, 12))
    lines = {lid: unit(score, (1 - score * score) ** 0.5) for lid, score in line_scores.items()}
    semantic = SemanticInputs(requirement_vectors={requirement.text: unit(1, 0)}, line_vectors=lines)
    return match_requirement(requirement, cv, doc, semantic)


def test_rest_api_design_matches_the_built_rest_apis_line() -> None:
    # "REST API design" names REST, which the CV has, so the taxonomy already matches it.
    taxonomy = get_taxonomy()
    doc = parse_pages([CV])
    cv = extract_cv(doc, taxonomy, YearMonth(2026, 12))
    result = match_requirement(requirement_for("REST API design", "must", taxonomy), cv, doc)
    assert result.status == "matched"
    assert result.method == "taxonomy"
    assert [e.line_id for e in result.evidence] == ["L4"]


def test_no_taxonomy_skill_matched_by_similarity() -> None:
    requirement = Requirement(text="Mentoring engineers", kind="nice", skills=())
    result = match_with(requirement, {"L5": MATCH_THRESHOLD + 0.05, "L4": 0.2})
    assert (result.status, result.method) == ("matched", "semantic")
    assert [e.line_id for e in result.evidence] == ["L5"]
    assert result.evidence[0].similarity == pytest.approx(MATCH_THRESHOLD + 0.05, abs=1e-3)


def test_between_thresholds_is_partial() -> None:
    requirement = Requirement(text="Mentoring engineers", kind="nice", skills=())
    result = match_with(requirement, {"L5": (PARTIAL_THRESHOLD + MATCH_THRESHOLD) / 2})
    assert result.status == "partial"


def test_below_partial_is_missing_with_similarity_recorded() -> None:
    requirement = Requirement(text="Mentoring engineers", kind="nice", skills=())
    result = match_with(requirement, {"L5": PARTIAL_THRESHOLD - 0.05})
    assert result.status == "missing"
    assert result.evidence == ()
    assert result.similarity == pytest.approx(PARTIAL_THRESHOLD - 0.05, abs=1e-3)


def test_named_missing_skill_is_at_most_partial() -> None:
    requirement = Requirement(text="Kubernetes", kind="must", skills=("Kubernetes",))
    result = match_with(requirement, {"L7": 0.95})
    assert result.status == "partial"


def test_taxonomy_match_wins_over_similarity() -> None:
    requirement = Requirement(text="Docker", kind="must", skills=("Docker",))
    result = match_with(requirement, {"L4": 0.99})
    assert (result.status, result.method) == ("matched", "taxonomy")
    assert [e.line_id for e in result.evidence] == ["L7"]


def test_without_vectors_falls_back_to_missing() -> None:
    requirement = Requirement(text="Mentoring engineers", kind="nice", skills=())
    taxonomy = get_taxonomy()
    doc = parse_pages([CV])
    cv = extract_cv(doc, taxonomy, YearMonth(2026, 12))
    assert match_requirement(requirement, cv, doc, SemanticInputs()).status == "missing"
    assert match_requirement(requirement, cv, doc, None).status == "missing"
