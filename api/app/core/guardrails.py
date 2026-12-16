"""Step 6 support (M4): what the writing model may see, and what of its output may be kept.

The model sees only `evidence_json`: requirement statuses already decided in code, the CV lines
that prove them, the years check and the score. It never sees the whole CV or the JD.

Guardrail for suggestions: a suggestion that names a skill must either
- be a "highlight" citing at least one real CV line id that contains that skill, or
- be a "missing" item about a requirement the CV does not fully show.
Anything else is dropped and counted (`guardrail_drops`). Cited line ids must all exist. The
summary may not state a score or a percentage: the score is code's alone.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from app.core.matching import RequirementMatch
from app.core.parsing import ParsedDocument
from app.core.report import Suggestion
from app.core.taxonomy import Taxonomy

MAX_EVIDENCE_TEXT = 200
_OUT_OF_100 = re.compile(r"\b\d{1,3}\s*(?:/\s*100\b|out of\s*100\b)", re.IGNORECASE)
_PERCENT = re.compile(r"\b\d{1,3}\s*(?:%|percent\b)", re.IGNORECASE)
_FIT_WORDS = re.compile(r"\b(?:score|scored|fit|match|matches|matching|requirements?)\b", re.IGNORECASE)
_SENTENCE = re.compile(r"(?<=[.!?])\s+")
_LINE_ID = re.compile(r"\bL\d+\b")


@dataclass(frozen=True)
class GuardrailResult:
    suggestions: tuple[Suggestion, ...]
    drops: int
    reasons: tuple[str, ...]


def evidence_json(
    matches: Sequence[RequirementMatch], experience: dict[str, Any], score: int
) -> dict[str, Any]:
    """The writer's whole input. CV text appears only as the short evidence lines."""
    return {
        "score": score,
        "requirements": [
            {
                "requirement": m.requirement.text,
                "kind": m.requirement.kind,
                "status": m.status,
                "skills": list(m.requirement.skills),
                "skillsFoundInCv": list(m.matched_skills),
                "evidence": [{"lineId": e.line_id, "text": e.text[:MAX_EVIDENCE_TEXT]} for e in m.evidence],
            }
            for m in matches
        ],
        "experience": {
            "requiredYears": experience.get("requiredYears"),
            "foundYears": experience.get("foundYears"),
            "meetsRequirement": experience.get("meetsRequirement"),
        },
    }


def _named_skills(text: str, taxonomy: Taxonomy) -> list[str]:
    return taxonomy.find(text)


def check_suggestion(
    suggestion: Suggestion,
    doc: ParsedDocument,
    taxonomy: Taxonomy,
    matches: Sequence[RequirementMatch],
) -> str | None:
    """None if the suggestion may be shown; otherwise the reason it is dropped."""
    lines = [doc.line(line_id) for line_id in suggestion.line_ids]
    if any(line is None for line in lines):
        return "cites a line id that is not in the CV"
    mentioned_ids = _LINE_ID.findall(suggestion.text)
    if any(doc.line(line_id) is None for line_id in mentioned_ids):
        return "mentions a line id that is not in the CV"
    named = _named_skills(suggestion.text, taxonomy)

    if suggestion.type == "missing":
        not_shown = {skill for m in matches if m.status != "matched" for skill in m.requirement.skills} - {
            skill for m in matches if m.status != "matched" for skill in m.matched_skills
        }
        if any(skill not in not_shown for skill in named):
            return "calls a skill missing that is not a missing requirement"
        if not named and not any(m.status != "matched" for m in matches):
            return "names a gap but every requirement is matched"
        return None

    # highlight
    if not suggestion.line_ids:
        return "a highlight must cite at least one CV line"
    for skill in named:
        if not any(line is not None and skill in taxonomy.find(line.text) for line in lines):
            return f"names {skill} without citing a CV line that contains it"
    return None


def apply_guardrails(
    candidates: Sequence[Suggestion],
    doc: ParsedDocument,
    taxonomy: Taxonomy,
    matches: Sequence[RequirementMatch],
) -> GuardrailResult:
    kept: list[Suggestion] = []
    reasons: list[str] = []
    for suggestion in candidates:
        reason = check_suggestion(suggestion, doc, taxonomy, matches)
        if reason is None:
            kept.append(suggestion)
        else:
            reasons.append(reason)
    return GuardrailResult(tuple(kept), len(reasons), tuple(reasons))


def summary_claims_score(summary: str) -> bool:
    """ "N/100" anywhere, or a percentage in a sentence about the score or fit. A percentage from
    the CV itself ("cut latency by 40%") is fine."""
    if _OUT_OF_100.search(summary):
        return True
    return any(_PERCENT.search(s) and _FIT_WORDS.search(s) for s in _SENTENCE.split(summary))
