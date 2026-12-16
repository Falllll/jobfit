"""Date ranges in CV text ("Nov 2023 – Dec 2025", "2021 – Present", "03/2022 - 08/2023") and
the total experience they add up to. Pure: "today" is always passed in, never read from a clock.

Conventions (logged in DECISIONS.md):
- A month is the unit. A range covers its start month through its end month, inclusive.
- A year-only start means January; a year-only end means the range stops at the start of that
  year ("2019 - 2021" is 24 months), but never less than 12 months ("2021 - 2021" is one year).
  This avoids inflating year-only CVs by up to 11 months per entry.
- "Present" / "Current" / "Now" / "Ongoing" ends at `today`'s month, inclusive.
- Ranges that end before they start, or start after today, are ignored. Ends after today are
  clipped to today. Overlapping ranges are merged before summing.
"""

import re
from dataclasses import dataclass

_MONTHS = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}

_MONTH_NAME = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?"
    r"|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?"
)
_YEAR = r"(?:19|20)\d{2}"
_DATE = rf"(?:{_MONTH_NAME}\s*,?\s*{_YEAR}|(?:0?[1-9]|1[0-2])\s*[/.-]\s*{_YEAR}|{_YEAR})"
_OPEN_END = r"(?:present|current|now|today|ongoing|date)"
_SEPARATOR = r"\s*(?:-|–|—|−|~|\bto\b|\buntil\b|\btill\b)\s*"

RANGE_PATTERN = re.compile(
    rf"(?<![\w/.])(?P<start>{_DATE}){_SEPARATOR}(?P<end>{_DATE}|{_OPEN_END})(?![\w/])",
    re.IGNORECASE,
)
_MONTH_YEAR = re.compile(rf"^(?P<month>{_MONTH_NAME})\s*,?\s*(?P<year>{_YEAR})$", re.IGNORECASE)
_NUMERIC = re.compile(rf"^(?P<month>0?[1-9]|1[0-2])\s*[/.-]\s*(?P<year>{_YEAR})$")
_YEAR_ONLY = re.compile(rf"^(?P<year>{_YEAR})$")


@dataclass(frozen=True, order=True)
class YearMonth:
    year: int
    month: int

    @property
    def index(self) -> int:
        """Months since year 0, so ranges can be compared and subtracted."""
        return self.year * 12 + (self.month - 1)

    def iso(self) -> str:
        return f"{self.year:04d}-{self.month:02d}"


@dataclass(frozen=True)
class DateToken:
    year: int
    month: int | None  # None when only the year was written


@dataclass(frozen=True)
class DateRange:
    """A parsed range as months [start_index, end_index) (end exclusive)."""

    start: YearMonth
    end: YearMonth  # last month included
    is_open: bool  # ended with "Present"
    text: str

    @property
    def months(self) -> int:
        return self.end.index - self.start.index + 1


def parse_token(raw: str) -> DateToken | None:
    text = raw.strip()
    if match := _MONTH_YEAR.match(text):
        month = _MONTHS[match["month"].lower().rstrip(".")[:3]]
        return DateToken(int(match["year"]), month)
    if match := _NUMERIC.match(text):
        return DateToken(int(match["year"]), int(match["month"]))
    if match := _YEAR_ONLY.match(text):
        return DateToken(int(match["year"]), None)
    return None


def _from_index(index: int) -> YearMonth:
    return YearMonth(index // 12, index % 12 + 1)


def build_range(start_raw: str, end_raw: str, today: YearMonth, text: str = "") -> DateRange | None:
    """Turn two raw tokens into a range, or None when they are not a usable range."""
    start = parse_token(start_raw)
    if start is None:
        return None
    start_index = YearMonth(start.year, start.month or 1).index

    is_open = re.fullmatch(_OPEN_END, end_raw.strip(), re.IGNORECASE) is not None
    if is_open:
        end_index = today.index
    else:
        end = parse_token(end_raw)
        if end is None:
            return None
        if end.month is not None:
            end_index = YearMonth(end.year, end.month).index
        else:
            # Year-only end: stop at the start of that year, but count at least 12 months.
            end_index = max(YearMonth(end.year, 1).index - 1, start_index + 11)
            if end.year < start.year:
                return None

    if end_index < start_index or start_index > today.index:
        return None
    end_index = min(end_index, today.index)
    return DateRange(_from_index(start_index), _from_index(end_index), is_open, text)


def find_ranges(text: str, today: YearMonth) -> list[DateRange]:
    """Every valid date range written in one piece of text, in order."""
    found: list[DateRange] = []
    for match in RANGE_PATTERN.finditer(text):
        parsed = build_range(match["start"], match["end"], today, match.group(0))
        if parsed is not None:
            found.append(parsed)
    return found


def count_ranges(text: str) -> int:
    """How many date ranges a line contains (valid or not), for spotting merged columns."""
    return sum(1 for _ in RANGE_PATTERN.finditer(text))


def merge_ranges(ranges: list[DateRange]) -> list[tuple[YearMonth, YearMonth]]:
    """Merge overlapping or touching ranges; returns inclusive (start, end) month pairs."""
    spans = sorted((r.start.index, r.end.index) for r in ranges)
    merged: list[list[int]] = []
    for start, end in spans:
        if merged and start <= merged[-1][1] + 1:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return [(_from_index(start), _from_index(end)) for start, end in merged]


def total_months(ranges: list[DateRange]) -> int:
    return sum(end.index - start.index + 1 for start, end in merge_ranges(ranges))


def months_to_years(months: int) -> float:
    """Years with one decimal, rounded half up (13 months -> 1.1)."""
    return int(months * 10 / 12 + 0.5) / 10
