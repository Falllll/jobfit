import pytest

from app.core.parsing import (
    NO_TEXT_LAYER_MESSAGE,
    WARNING_INTERLEAVED_DATES,
    WARNING_SHORT_LINES,
    NoTextLayerError,
    heading_section,
    parse_pages,
)

CV_PAGE = """Jordan Sample
Summary
Backend engineer.

Experience:
Engineer, Northwind, 2021 - Present
Built APIs.
EDUCATION
BSc, Example University, 2015 - 2019
"""


def test_lines_are_numbered_across_pages_and_blank_lines_dropped() -> None:
    doc = parse_pages([CV_PAGE, "Skills\nPython, SQL"])

    assert [line.id for line in doc.lines] == [f"L{n}" for n in range(1, 11)]
    assert doc.lines[0].text == "Jordan Sample"
    assert doc.line("L10") is not None
    assert doc.line("L10").text == "Python, SQL"
    assert doc.line("L99") is None


def test_sections_follow_headings() -> None:
    doc = parse_pages([CV_PAGE])

    assert doc.lines[0].section is None
    assert doc.line("L4").section == "experience"  # type: ignore[union-attr]
    assert doc.line("L6").section == "experience"  # type: ignore[union-attr]
    assert doc.line("L8").section == "education"  # type: ignore[union-attr]
    assert doc.sections["experience"] == ["L4", "L5", "L6"]


@pytest.mark.parametrize(
    ("text", "section"),
    [
        ("Work Experience", "experience"),
        ("TECHNICAL SKILLS:", "skills"),
        ("Projects", "projects"),
        ("Python", None),
    ],
)
def test_heading_section(text: str, section: str | None) -> None:
    assert heading_section(text) == section


def test_whitespace_is_normalised() -> None:
    doc = parse_pages(["  Built   APIs with\tFastAPI and a long enough line of text here  "])
    assert doc.lines[0].text == "Built APIs with FastAPI and a long enough line of text here"


@pytest.mark.parametrize("pages", [[], [""], ["   \n\n  "], ["Page 1"]])
def test_no_text_layer_is_a_clear_error(pages: list[str]) -> None:
    with pytest.raises(NoTextLayerError) as raised:
        parse_pages(pages)
    assert str(raised.value) == NO_TEXT_LAYER_MESSAGE
    assert "please upload a text-based pdf" in str(raised.value).lower()


def test_clean_cv_has_no_warnings() -> None:
    assert parse_pages([CV_PAGE]).warnings == ()


def test_many_very_short_lines_are_flagged() -> None:
    text = "\n".join(["Experience at Northwind building APIs"] * 6 + ["•", "a", "|", "2"] * 2)
    assert WARNING_SHORT_LINES in parse_pages([text]).warnings


def test_interleaved_dates_are_flagged() -> None:
    text = "Experience Projects\nEngineer, Rail 2022 - Present Portal 2020 - 2021\nBuilt pipelines in Python."
    assert parse_pages([text]).warnings == (WARNING_INTERLEAVED_DATES,)
