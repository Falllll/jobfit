import pytest

from app.core.dates import YearMonth
from app.core.extraction import Requirement, extract_cv, requirement_for
from app.core.matching import MAX_EVIDENCE_LINES, RequirementMatch, match_requirement
from app.core.parsing import parse_pages
from app.core.scoring import WEIGHTS, compute_score, years_value
from app.core.taxonomy import Taxonomy
from app.taxonomy_loader import get_taxonomy
from tests.pdf_fixtures import FICTIONAL_CV_LINES

TODAY = YearMonth(2026, 12)


@pytest.fixture(scope="module")
def taxonomy() -> Taxonomy:
    return get_taxonomy()


def match(text: str, taxonomy: Taxonomy, kind: str = "must") -> RequirementMatch:
    doc = parse_pages(["\n".join(FICTIONAL_CV_LINES)])
    cv = extract_cv(doc, taxonomy, TODAY)
    return match_requirement(requirement_for(text, kind, taxonomy), cv, doc)  # type: ignore[arg-type]


def test_exact_match_with_evidence_lines(taxonomy: Taxonomy) -> None:
    result = match("PostgreSQL", taxonomy)
    assert result.status == "matched"
    assert [e.line_id for e in result.evidence] == ["L7", "L17"]
    assert "PostgreSQL" in result.evidence[0].text


def test_alias_in_requirement_matches_canonical_in_cv(taxonomy: Taxonomy) -> None:
    assert match("Postgres", taxonomy).status == "matched"


def test_missing_skill(taxonomy: Taxonomy) -> None:
    result = match("Kubernetes", taxonomy)
    assert (result.status, result.evidence) == ("missing", ())


def test_all_skills_needed_unless_alternatives(taxonomy: Taxonomy) -> None:
    assert match("Python and Kubernetes", taxonomy).status == "missing"
    assert match("Python or Kubernetes", taxonomy).status == "matched"


def test_requirement_without_taxonomy_skill_stays_missing(taxonomy: Taxonomy) -> None:
    assert match("Strong written communication", taxonomy).status == "missing"


def test_evidence_prefers_experience_lines_and_is_capped(taxonomy: Taxonomy) -> None:
    lines = [
        "Skills",
        "Python",
        "Python tools",
        "Experience",
        *[f"Python job {n}, 2020 - 2021" for n in range(5)],
    ]
    doc = parse_pages(["\n".join(lines)])
    cv = extract_cv(doc, taxonomy, TODAY)
    result = match_requirement(requirement_for("Python", "must", taxonomy), cv, doc)
    assert len(result.evidence) == MAX_EVIDENCE_LINES
    assert all(e.line_id in {"L5", "L6", "L7"} for e in result.evidence)


def fake(kind: str, status: str) -> RequirementMatch:
    return RequirementMatch(Requirement(text="x", kind=kind, skills=("x",)), status, (), ())  # type: ignore[arg-type]


def test_weights_from_design() -> None:
    assert WEIGHTS == {"must": 50, "nice": 15, "years": 20, "semantic": 15}


def test_semantic_is_not_faked_and_weights_renormalise_over_85() -> None:
    result = compute_score([fake("must", "matched"), fake("nice", "missing")], None, 0)
    semantic = result.component("semantic")

    assert semantic.available is False
    assert semantic.value is None
    assert semantic.points == 0
    assert semantic.note
    assert result.available_weight == 85
    assert result.component("must").effective_weight == pytest.approx(50 * 100 / 85)
    # must 1.0 * 58.82 + nice 0 + years 1.0 * 23.53
    assert result.score == 82


def test_sample_score() -> None:
    matches = [fake("must", "matched")] * 5 + [fake("must", "missing")] + [fake("nice", "matched")]
    matches += [fake("nice", "missing")] * 2
    assert compute_score(matches, 4, 7.8).score == 78


def test_perfect_and_empty() -> None:
    assert compute_score([fake("must", "matched"), fake("nice", "matched")], 3, 10).score == 100
    assert compute_score([fake("must", "missing"), fake("nice", "missing")], 5, 0).score == 0


def test_no_nice_requirements_leaves_nice_out() -> None:
    result = compute_score([fake("must", "matched")], None, 0)
    assert result.component("nice").available is False
    assert result.available_weight == 70
    assert result.score == 100


def test_partial_counts_half() -> None:
    result = compute_score([fake("must", "partial")], 2, 2)
    assert result.component("must").value == 0.5


def test_semantic_used_when_given() -> None:
    result = compute_score([fake("must", "matched")], None, 0, semantic_similarity=0.0)
    assert result.available_weight == 85
    assert result.component("semantic").available


@pytest.mark.parametrize(
    ("required", "found", "value"), [(None, 0, 1.0), (0, 0, 1.0), (4, 2, 0.5), (4, 8, 1.0), (3, -1, 0.0)]
)
def test_years_value(required: int | None, found: float, value: float) -> None:
    assert years_value(required, found) == value


def test_score_is_an_int_between_0_and_100() -> None:
    for statuses in (["matched"], ["missing"], ["partial", "matched"]):
        score = compute_score([fake("must", s) for s in statuses], 1, 0.5).score
        assert isinstance(score, int)
        assert 0 <= score <= 100
