"""Requirements from a job description and facts from a CV, without any LLM.

The deterministic JD extractor is the M1 pipeline and stays as the fallback when the LLM's
structured output is unusable (M2). Both paths produce the same `JobRequirements`.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

from app.core.dates import DateRange, YearMonth, find_ranges, months_to_years, total_months
from app.core.parsing import ParsedDocument, heading_section
from app.core.taxonomy import Taxonomy

Kind = Literal["must", "nice"]
ExtractionMethod = Literal["llm", "deterministic"]

# A heading with one of these makes the skills under it nice-to-have ...
_NICE_HEADING = re.compile(
    r"\b(nice[\s-]to[\s-]haves?|preferred|bonus(?:\s+points)?|plus(?:es)?|good[\s-]to[\s-]have"
    r"|desirable|optional|extra\s+credit)\b",
    re.IGNORECASE,
)
# ... and so does an inline remark on one line ("Kafka is a plus"). A bare "plus" is not enough
# inline, because "Python plus SQL" means both.
_NICE_INLINE = re.compile(
    r"\b(nice[\s-]to[\s-]haves?|preferred|bonus(?:\s+points)?|an?\s+(?:big\s+|huge\s+)?plus"
    r"|good[\s-]to[\s-]have|desirable|optional|extra\s+credit)\b",
    re.IGNORECASE,
)
# Requirement text written as alternatives ("PostgreSQL or MySQL") is met by any one of them.
_ALTERNATIVES = re.compile(r"\bor\b|/|\beither\b|\bone\s+of\b|\bsuch\s+as\b|\be\.g\.|\blike\b", re.IGNORECASE)

_NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}
_NUMBER = r"(?P<n>\d{1,2}|" + "|".join(_NUMBER_WORDS) + r")"
_YEARS = re.compile(
    rf"(?:(?:at\s+least|minimum(?:\s+of)?|min\.?|over|more\s+than)\s+)?{_NUMBER}\s*(?:\+|plus)?"
    r"(?:\s*(?:-|–|to)\s*\d{1,2})?\s*\+?\s*(?:\(\d{1,2}\)\s*)?years?\b(?!\s+(?:old|ago))",
    re.IGNORECASE,
)
MAX_REASONABLE_YEARS = 30

_HEADING_MAX_WORDS = 7
_HEADING_MAX_CHARS = 80


@dataclass(frozen=True)
class Requirement:
    text: str
    kind: Kind
    skills: tuple[str, ...]  # canonical skill names found in the text by the taxonomy
    any_of: bool = False  # True when the text offers alternatives ("Go or Rust")


@dataclass(frozen=True)
class JobRequirements:
    job_title: str | None
    requirements: tuple[Requirement, ...]
    required_years: int | None
    method: ExtractionMethod


@dataclass(frozen=True)
class ExperienceEntry:
    line_id: str
    text: str
    start: YearMonth
    end: YearMonth
    is_open: bool
    months: int


@dataclass(frozen=True)
class CVFacts:
    skill_lines: dict[str, tuple[str, ...]]  # canonical skill -> line ids mentioning it
    entries: tuple[ExperienceEntry, ...]
    total_months: int

    @property
    def years(self) -> float:
        return months_to_years(self.total_months)


# --- Job description -------------------------------------------------------------------------


def _is_heading(text: str) -> bool:
    stripped = text.strip()
    if not stripped or len(stripped) > _HEADING_MAX_CHARS:
        return False
    if stripped.endswith(":"):
        return True
    words = stripped.split()
    return len(words) <= _HEADING_MAX_WORDS and not re.search(r"[.,;]$", stripped) and stripped[0].isupper()


def required_years(jd_text: str) -> int | None:
    """The largest "N+ years" figure in the text (lower bound of a range), or None."""
    found: list[int] = []
    for match in _YEARS.finditer(jd_text):
        raw = match["n"].lower()
        value = _NUMBER_WORDS.get(raw) or int(raw)
        if 0 < value <= MAX_REASONABLE_YEARS:
            found.append(value)
    return max(found) if found else None


def requirement_for(text: str, kind: Kind, taxonomy: Taxonomy) -> Requirement:
    """A requirement phrase normalised by the taxonomy (used by the LLM path too)."""
    skills = tuple(taxonomy.find(text))
    any_of = len(skills) > 1 and _ALTERNATIVES.search(text) is not None
    return Requirement(text=text.strip(), kind=kind, skills=skills, any_of=any_of)


def requirements_from_items(items: Iterable[tuple[str, Kind]], taxonomy: Taxonomy) -> tuple[Requirement, ...]:
    """Normalise (text, kind) pairs, dropping blanks and duplicates (must wins over nice)."""
    by_key: dict[str, Requirement] = {}
    for text, kind in items:
        cleaned = " ".join(text.split())
        if not cleaned:
            continue
        key = cleaned.lower()
        existing = by_key.get(key)
        if existing is None or (existing.kind == "nice" and kind == "must"):
            by_key[key] = requirement_for(cleaned, kind, taxonomy)
    return tuple(by_key.values())


def extract_jd_deterministic(jd_text: str, taxonomy: Taxonomy) -> JobRequirements:
    """One requirement per taxonomy skill in the JD; must vs nice from headings and inline remarks."""
    kinds: dict[str, Kind] = {}
    mode: Kind = "must"
    for raw in jd_text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if _is_heading(line):
            mode = "nice" if _NICE_HEADING.search(line) else "must"
        line_kind: Kind = "nice" if _NICE_INLINE.search(line) else mode
        for skill in taxonomy.find(line):
            if kinds.get(skill) != "must":
                kinds[skill] = line_kind

    requirements = tuple(Requirement(text=skill, kind=kind, skills=(skill,)) for skill, kind in kinds.items())
    return JobRequirements(
        job_title=None,
        requirements=requirements,
        required_years=required_years(jd_text),
        method="deterministic",
    )


# --- CV ----------------------------------------------------------------------------------------

_EXPERIENCE_SECTIONS = frozenset({"experience"})
_NEVER_EXPERIENCE = frozenset({"education", "certifications"})


def experience_lines(doc: ParsedDocument) -> list[tuple[str, str]]:
    """(line id, text) of lines whose dates count as work experience.

    With an experience section, only its lines count; without one, every line except education
    and certifications does (a CV without headings still gets its years counted)."""
    has_section = any(line.section in _EXPERIENCE_SECTIONS for line in doc.lines)
    picked: list[tuple[str, str]] = []
    for line in doc.lines:
        if has_section and line.section not in _EXPERIENCE_SECTIONS:
            continue
        if line.section in _NEVER_EXPERIENCE or heading_section(line.text) is not None:
            continue
        picked.append((line.id, line.text))
    return picked


def extract_cv(doc: ParsedDocument, taxonomy: Taxonomy, today: YearMonth) -> CVFacts:
    skill_lines: dict[str, list[str]] = {}
    for line in doc.lines:
        for skill in taxonomy.find(line.text):
            skill_lines.setdefault(skill, []).append(line.id)

    entries: list[ExperienceEntry] = []
    ranges: list[DateRange] = []
    for line_id, text in experience_lines(doc):
        for found in find_ranges(text, today):
            ranges.append(found)
            entries.append(
                ExperienceEntry(
                    line_id=line_id,
                    text=text,
                    start=found.start,
                    end=found.end,
                    is_open=found.is_open,
                    months=found.months,
                )
            )

    return CVFacts(
        skill_lines={skill: tuple(ids) for skill, ids in skill_lines.items()},
        entries=tuple(entries),
        total_months=total_months(ranges),
    )
