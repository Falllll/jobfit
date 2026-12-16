import pytest

from app.core.taxonomy import Taxonomy, TaxonomyError
from app.taxonomy_loader import get_taxonomy


@pytest.fixture(scope="module")
def taxonomy() -> Taxonomy:
    return get_taxonomy()


def test_skills_file_has_about_150_skills(taxonomy: Taxonomy) -> None:
    assert 140 <= len(taxonomy.skills) <= 220


@pytest.mark.parametrize(
    ("alias", "canonical"),
    [
        ("Postgres", "PostgreSQL"),
        ("postgres", "PostgreSQL"),
        ("Node", "Node.js"),
        ("NodeJS", "Node.js"),
        ("JS", "JavaScript"),
        ("golang", "Go"),
        ("K8s", "Kubernetes"),
        ("sklearn", "scikit-learn"),
        ("GCP", "Google Cloud"),
    ],
)
def test_aliases_map_to_canonical(taxonomy: Taxonomy, alias: str, canonical: str) -> None:
    assert taxonomy.canonical(alias) == canonical


@pytest.mark.parametrize(
    ("text", "skills"),
    [
        ("JavaScript developer", ["JavaScript"]),
        ("Java and JavaScript", ["Java", "JavaScript"]),
        ("C++, C# and C", ["C++", "C#", "C"]),
        ("Node.js with Postgres; some JS", ["Node.js", "PostgreSQL", "JavaScript"]),
        ("Python-based services", ["Python"]),
        ("Python/Django", ["Python", "Django"]),
        ("Spring Boot microservices", ["Spring Boot", "Microservices"]),
        ("ASP.NET and .NET 8", [".NET"]),
        ("REST APIs", ["REST"]),
        ("CI/CD on GitHub Actions", ["CI/CD", "GitHub Actions"]),
    ],
)
def test_find_matches_on_word_boundaries(taxonomy: Taxonomy, text: str, skills: list[str]) -> None:
    assert taxonomy.find(text) == skills


@pytest.mark.parametrize(
    "text",
    [
        "Objective-C",  # not C
        "C-level stakeholders",
        "we go to market fast",  # "Go" is case-sensitive
        "rest and relaxation",  # "REST" is case-sensitive
        "an express delivery",
        "Javanese",
        "Pythonic",  # not a word-boundary match
    ],
)
def test_ordinary_words_are_not_skills(taxonomy: Taxonomy, text: str) -> None:
    assert taxonomy.find(text) == []


def test_java_never_matches_javascript(taxonomy: Taxonomy) -> None:
    assert "Java" not in taxonomy.find("Senior JavaScript engineer, TypeScript, JS")


def test_unknown_alias_is_none(taxonomy: Taxonomy) -> None:
    assert taxonomy.canonical("COBOL-ish") is None


def test_mentions_keep_positions(taxonomy: Taxonomy) -> None:
    mention = taxonomy.mentions("I use Postgres daily")[0]
    assert (mention.skill, mention.term, mention.start, mention.end) == ("PostgreSQL", "Postgres", 6, 14)


def test_from_data_rejects_bad_entries() -> None:
    with pytest.raises(TaxonomyError):
        Taxonomy.from_data([{"aliases": ["x"]}])
    with pytest.raises(TaxonomyError):
        Taxonomy.from_data([{"name": "A", "aliases": ["same"]}, {"name": "B", "aliases": ["same"]}])
    with pytest.raises(TaxonomyError):
        Taxonomy.from_data([{"name": "A"}, {"name": "a"}])
    with pytest.raises(TaxonomyError):
        Taxonomy.from_data([{"name": "Go", "case_sensitive": ["golang"]}])


def test_empty_taxonomy_finds_nothing() -> None:
    assert Taxonomy([]).find("Python") == []
