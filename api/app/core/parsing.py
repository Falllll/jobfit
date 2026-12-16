"""Raw page text -> numbered lines L1..Ln grouped into sections.

The PDF itself is read by an adapter outside core (app/pdf.py); this module only sees strings.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from app.core.dates import count_ranges

NO_TEXT_LAYER_MESSAGE = (
    "This PDF has no text layer (it looks scanned or image-only). Please upload a text-based PDF."
)

# Fewer non-space characters than this in the whole document means there is no usable text layer.
MIN_TEXT_CHARS = 40
# Lines this short ("•", "a", "| 2") are a sign that columns or tables were split apart.
SHORT_LINE_CHARS = 3
SHORT_LINE_RATIO = 0.25
# A line with two or more date ranges usually means two columns were read as one.
INTERLEAVED_MIN_LINES = 1

WARNING_SHORT_LINES = "short_lines"
WARNING_INTERLEAVED_DATES = "interleaved_dates"

WARNING_MESSAGES = {
    WARNING_SHORT_LINES: (
        "Many lines in this PDF are only a few characters long; the layout (columns or tables) may have "
        "been read out of order. Evidence lines may be incomplete."
    ),
    WARNING_INTERLEAVED_DATES: (
        "Some lines contain dates from more than one job, which usually means a two-column layout was "
        "merged. Experience years may be wrong; a single-column PDF gives better results."
    ),
}

# Section headings (lower-case, without trailing ':'), mapped to a canonical section name.
SECTION_HEADINGS: dict[str, str] = {
    "experience": "experience",
    "work experience": "experience",
    "professional experience": "experience",
    "employment": "experience",
    "employment history": "experience",
    "work history": "experience",
    "career history": "experience",
    "relevant experience": "experience",
    "skills": "skills",
    "technical skills": "skills",
    "core skills": "skills",
    "key skills": "skills",
    "skills & tools": "skills",
    "skills and tools": "skills",
    "technologies": "skills",
    "tech stack": "skills",
    "education": "education",
    "education & training": "education",
    "projects": "projects",
    "personal projects": "projects",
    "side projects": "projects",
    "selected projects": "projects",
    "summary": "summary",
    "profile": "summary",
    "professional summary": "summary",
    "about": "summary",
    "about me": "summary",
    "objective": "summary",
    "certifications": "certifications",
    "certificates": "certifications",
    "licenses & certifications": "certifications",
    "courses": "certifications",
    "awards": "other",
    "publications": "other",
    "languages": "other",
    "interests": "other",
    "volunteering": "other",
    "volunteer experience": "experience",
    "contact": "contact",
}

_SPACES = re.compile(r"\s+")


class NoTextLayerError(ValueError):
    def __init__(self) -> None:
        super().__init__(NO_TEXT_LAYER_MESSAGE)


@dataclass(frozen=True)
class Line:
    id: str  # "L1", "L2", ...
    text: str
    section: str | None  # canonical section name, None before the first heading


@dataclass(frozen=True)
class ParsedDocument:
    lines: tuple[Line, ...]
    warnings: tuple[str, ...]  # warning codes, see WARNING_MESSAGES

    def line(self, line_id: str) -> Line | None:
        for line in self.lines:
            if line.id == line_id:
                return line
        return None

    @property
    def sections(self) -> dict[str, list[str]]:
        """Section name -> line ids in it (heading lines included)."""
        grouped: dict[str, list[str]] = {}
        for line in self.lines:
            if line.section is not None:
                grouped.setdefault(line.section, []).append(line.id)
        return grouped


def heading_section(text: str) -> str | None:
    """The canonical section a heading line starts, or None when the line is not a heading."""
    cleaned = text.strip().rstrip(":").strip().lower()
    cleaned = _SPACES.sub(" ", cleaned)
    return SECTION_HEADINGS.get(cleaned)


def normalise_line(raw: str) -> str:
    return _SPACES.sub(" ", raw.replace(" ", " ")).strip()


def parse_pages(pages: Sequence[str]) -> ParsedDocument:
    """Split page texts into numbered, non-empty lines with sections, and flag odd extraction."""
    texts = [normalise_line(raw) for page in pages for raw in page.splitlines()]
    texts = [text for text in texts if text]

    if sum(len(text.replace(" ", "")) for text in texts) < MIN_TEXT_CHARS:
        raise NoTextLayerError

    lines: list[Line] = []
    section: str | None = None
    for number, text in enumerate(texts, start=1):
        heading = heading_section(text)
        if heading is not None:
            section = heading
        lines.append(Line(id=f"L{number}", text=text, section=section))

    return ParsedDocument(lines=tuple(lines), warnings=tuple(extraction_warnings(texts)))


def extraction_warnings(texts: Sequence[str]) -> list[str]:
    warnings: list[str] = []
    if len(texts) >= 10:
        short = sum(1 for text in texts if len(text) <= SHORT_LINE_CHARS)
        if short / len(texts) >= SHORT_LINE_RATIO:
            warnings.append(WARNING_SHORT_LINES)
    if sum(1 for text in texts if count_ranges(text) >= 2) >= INTERLEAVED_MIN_LINES:
        warnings.append(WARNING_INTERLEAVED_DATES)
    return warnings
