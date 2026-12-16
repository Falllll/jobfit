import pytest

from app.core.dates import (
    YearMonth,
    build_range,
    count_ranges,
    find_ranges,
    merge_ranges,
    months_to_years,
    parse_token,
    total_months,
)

TODAY = YearMonth(2026, 12)


def spans(text: str, today: YearMonth = TODAY) -> list[tuple[str, str, int]]:
    return [(r.start.iso(), r.end.iso(), r.months) for r in find_ranges(text, today)]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Nov 2023 – Dec 2025", [("2023-11", "2025-12", 26)]),
        ("Nov 2023 - Dec 2025", [("2023-11", "2025-12", 26)]),
        ("November 2023 — December 2025", [("2023-11", "2025-12", 26)]),
        ("Sept. 2019 – Mar 2020", [("2019-09", "2020-03", 7)]),
        ("Jun, 2020 to Aug, 2020", [("2020-06", "2020-08", 3)]),
        ("03/2022 - 08/2023", [("2022-03", "2023-08", 18)]),
        ("3/2022–8/2023", [("2022-03", "2023-08", 18)]),
        ("03.2022 - 08.2023", [("2022-03", "2023-08", 18)]),
        ("2021 – Present", [("2021-01", "2026-12", 72)]),
        ("Jan 2025 - present", [("2025-01", "2026-12", 24)]),
        ("May 2024 – Current", [("2024-05", "2026-12", 32)]),
        ("Jan 2020 to date", [("2020-01", "2026-12", 84)]),
        ("2019 - 2021", [("2019-01", "2020-12", 24)]),
        ("2019-2021", [("2019-01", "2020-12", 24)]),
        ("2021 – 2021", [("2021-01", "2021-12", 12)]),
        ("Mar 2020 - 2021", [("2020-03", "2021-02", 12)]),
        ("2020 - Jun 2021", [("2020-01", "2021-06", 18)]),
        ("Dec 2025 – Dec 2025", [("2025-12", "2025-12", 1)]),
    ],
)
def test_parses_common_formats(text: str, expected: list[tuple[str, str, int]]) -> None:
    assert spans(text) == expected


def test_finds_range_inside_a_sentence() -> None:
    assert spans("Senior Engineer, Northwind (Nov 2023 – Present), remote") == [("2023-11", "2026-12", 38)]


def test_present_depends_on_today_parameter() -> None:
    assert spans("2021 – Present", YearMonth(2022, 6)) == [("2021-01", "2022-06", 18)]


@pytest.mark.parametrize(
    "text",
    [
        "Dec 2025 – Jan 2024",  # end before start
        "2024 – 2019",
        "Jan 2030 – Present",  # starts after today
        "13/2022 - 08/2023",  # no month 13
        "Foo 2022 - Bar 2023",
        "Python 3 - 2 years",
        "v2.1.2021 - 3.2022",  # a version number, not a month
        "",
        "Present",
        "call 2021-555-0100",
    ],
)
def test_bad_input_gives_no_range(text: str) -> None:
    assert spans(text) == []


def test_end_after_today_is_clipped() -> None:
    assert spans("Jan 2026 - Dec 2027") == [("2026-01", "2026-12", 12)]


def test_parse_token() -> None:
    assert parse_token("Sept 2019") is not None
    assert parse_token("sep 2019") == parse_token("September 2019")
    assert parse_token("2019") is not None
    assert parse_token("2019").month is None
    assert parse_token("1899") is None
    assert parse_token("00/2020") is None


def test_build_range_rejects_garbage() -> None:
    assert build_range("soon", "later", TODAY) is None
    assert build_range("2020", "whenever", TODAY) is None


def test_overlapping_ranges_are_merged_before_summing() -> None:
    ranges = find_ranges("Jan 2020 - Dec 2021", TODAY) + find_ranges("Jun 2021 - Jun 2022", TODAY)
    assert total_months(ranges) == 30  # Jan 2020 .. Jun 2022, not 24 + 13
    assert [(s.iso(), e.iso()) for s, e in merge_ranges(ranges)] == [("2020-01", "2022-06")]


def test_contained_range_adds_nothing() -> None:
    ranges = find_ranges("2018 - Present", TODAY) + find_ranges("Mar 2020 - May 2020", TODAY)
    assert total_months(ranges) == len(range(2018 * 12, 2026 * 12 + 12))


def test_touching_ranges_merge_and_gaps_are_not_counted() -> None:
    touching = find_ranges("Jan 2020 - Jun 2020", TODAY) + find_ranges("Jul 2020 - Dec 2020", TODAY)
    assert len(merge_ranges(touching)) == 1
    assert total_months(touching) == 12

    gap = find_ranges("Jan 2019 - Dec 2019", TODAY) + find_ranges("Jan 2021 - Dec 2021", TODAY)
    assert len(merge_ranges(gap)) == 2
    assert total_months(gap) == 24


def test_unsorted_input_and_duplicates() -> None:
    ranges = (
        find_ranges("2023 – Present", TODAY)
        + find_ranges("2015 - 2017", TODAY)
        + find_ranges("2023 – Present", TODAY)
    )
    assert total_months(ranges) == 48 + 24


def test_no_ranges_is_zero() -> None:
    assert total_months([]) == 0
    assert merge_ranges([]) == []


def test_two_ranges_on_one_line_are_counted() -> None:
    assert count_ranges("Engineer 2019 - 2021 Volunteer 2018 - 2019") == 2
    assert count_ranges("Engineer 2019 - 2021") == 1


@pytest.mark.parametrize(
    ("months", "years"), [(0, 0.0), (6, 0.5), (12, 1.0), (13, 1.1), (94, 7.8), (11, 0.9)]
)
def test_months_to_years(months: int, years: float) -> None:
    assert months_to_years(months) == years
