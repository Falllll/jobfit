"""Skill aliases -> canonical names. The taxonomy file decides what is the same skill, never the LLM.

Matching is on word boundaries that also treat '+', '#' and '.' as part of a word, so "Java"
never matches inside "JavaScript", "C" never matches "C++" or "C#", and "JS" never matches the
end of "Node.js". At one position the longest term wins ("Spring Boot" over "Spring").
"""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

# Characters that continue a "word" for skill matching purposes.
_WORD_BEFORE = r"(?<![A-Za-z0-9_+#.\-])"
_WORD_BEFORE_LOOSE = r"(?<![A-Za-z0-9_+#\-])"  # for terms that start with '.', like ".NET"
_WORD_AFTER = r"(?![A-Za-z0-9_+#]|\.[A-Za-z0-9])"
# Very short terms ("C", "R", "Go") must not be the first half of a hyphenated word ("C-level").
_SHORT_TERM_AFTER = r"(?!-)"


def _short(term: str) -> str:
    return _SHORT_TERM_AFTER if len(term) <= 2 else ""


class TaxonomyError(ValueError):
    """The skills data is malformed."""


@dataclass(frozen=True)
class Skill:
    name: str
    aliases: tuple[str, ...] = ()
    case_sensitive: frozenset[str] = field(default_factory=frozenset)
    category: str = ""

    @property
    def terms(self) -> tuple[str, ...]:
        return (self.name, *self.aliases)


@dataclass(frozen=True)
class SkillMention:
    skill: str  # canonical name
    term: str  # text as written
    start: int
    end: int


class Taxonomy:
    def __init__(self, skills: Iterable[Skill]) -> None:
        self.skills: tuple[Skill, ...] = tuple(skills)
        self._by_term: dict[str, str] = {}
        self._exact_terms: dict[str, str] = {}
        seen_names: set[str] = set()
        for skill in self.skills:
            if skill.name.lower() in seen_names:
                raise TaxonomyError(f"duplicate skill: {skill.name}")
            seen_names.add(skill.name.lower())
            for term in skill.terms:
                if term in skill.case_sensitive:
                    self._exact_terms[term] = skill.name
                else:
                    owner = self._by_term.setdefault(term.lower(), skill.name)
                    if owner != skill.name:
                        raise TaxonomyError(f"term {term!r} belongs to {owner} and {skill.name}")
        self._pattern = self._compile()

    @classmethod
    def from_data(cls, entries: Iterable[Mapping[str, Any]]) -> "Taxonomy":
        """Build from plain data (as loaded from skills.yaml by an adapter outside core)."""
        skills: list[Skill] = []
        for entry in entries:
            name = entry.get("name")
            if not isinstance(name, str) or not name.strip():
                raise TaxonomyError(f"skill without a name: {entry!r}")
            aliases = entry.get("aliases") or []
            exact = entry.get("case_sensitive") or []
            if not all(isinstance(a, str) for a in [*aliases, *exact]):
                raise TaxonomyError(f"aliases of {name} must be strings")
            terms = {name, *aliases}
            unknown = set(exact) - terms
            if unknown:
                raise TaxonomyError(f"case_sensitive terms of {name} are not its name or aliases: {unknown}")
            skills.append(
                Skill(
                    name=name.strip(),
                    aliases=tuple(str(a).strip() for a in aliases),
                    case_sensitive=frozenset(exact),
                    category=str(entry.get("category") or ""),
                )
            )
        return cls(skills)

    def _compile(self) -> re.Pattern[str]:
        alternatives: list[tuple[int, str]] = []
        for term in self._by_term:
            alternatives.append((len(term), f"(?i:{re.escape(term)}){_short(term)}"))
        for term in self._exact_terms:
            alternatives.append((len(term), f"{re.escape(term)}{_short(term)}"))
        # Longest first, so at any one position the most specific term wins.
        alternatives.sort(key=lambda item: -item[0])
        body = "|".join(alt for _, alt in alternatives) or r"(?!x)x"
        before = f"(?:{_WORD_BEFORE}(?=[^.])|{_WORD_BEFORE_LOOSE}(?=\\.))"
        return re.compile(f"{before}(?P<term>{body}){_WORD_AFTER}")

    def canonical(self, term: str) -> str | None:
        """The canonical skill for an alias, or None when the taxonomy does not know it."""
        cleaned = term.strip()
        if cleaned in self._exact_terms:
            return self._exact_terms[cleaned]
        return self._by_term.get(cleaned.lower())

    def mentions(self, text: str) -> list[SkillMention]:
        """Every skill mentioned in the text, in order (non-overlapping)."""
        found: list[SkillMention] = []
        for match in self._pattern.finditer(text):
            term = match["term"]
            skill = self.canonical(term)
            if skill is not None:
                found.append(SkillMention(skill, term, match.start("term"), match.end("term")))
        return found

    def find(self, text: str) -> list[str]:
        """Canonical skills mentioned in the text, unique, in order of first mention."""
        return list(dict.fromkeys(mention.skill for mention in self.mentions(text)))
