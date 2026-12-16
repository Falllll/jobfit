"""Assemble the stored report: requirements table, experience check, score breakdown, and the
deterministic summary and suggestions (DESIGN.md §3 fallback, used until M4's LLM writer).

Suggestions never invent experience: a "highlight" only exists for a matched requirement and
cites the CV lines that show it; a "missing" only names a must-have the CV does not show.
All dicts here are the JSON stored in analysis_results and returned by the API (camelCase).
"""

from dataclasses import dataclass, field
from typing import Any, Literal

from app.core.dates import YearMonth, months_to_years
from app.core.extraction import CVFacts, JobRequirements, extract_cv
from app.core.matching import RequirementMatch, match_requirements
from app.core.parsing import WARNING_MESSAGES, ParsedDocument
from app.core.scoring import ScoreResult, compute_score
from app.core.semantic import SemanticInputs, scale_document_similarity
from app.core.taxonomy import Taxonomy

SuggestionType = Literal["highlight", "missing"]


@dataclass(frozen=True)
class Suggestion:
    type: SuggestionType
    text: str
    line_ids: tuple[str, ...]

    def to_json(self) -> dict[str, Any]:
        return {"type": self.type, "text": self.text, "lineIds": list(self.line_ids)}


@dataclass(frozen=True)
class AnalysisReport:
    score: int
    breakdown: dict[str, Any]
    requirements: list[dict[str, Any]]
    experience: dict[str, Any]
    summary: str
    suggestions: list[dict[str, Any]]
    warnings: list[dict[str, str]]
    extraction: dict[str, Any]
    guardrail_drops: int = 0
    matches: tuple[RequirementMatch, ...] = field(default=(), repr=False)


def _format_ids(line_ids: tuple[str, ...]) -> str:
    return ", ".join(line_ids)


def template_suggestions(matches: list[RequirementMatch]) -> list[Suggestion]:
    suggestions: list[Suggestion] = []
    for match in matches:
        if match.status == "matched" and match.evidence:
            ids = tuple(e.line_id for e in match.evidence)
            suggestions.append(
                Suggestion(
                    "highlight",
                    f"Highlight {match.requirement.text}: your CV shows it on {_format_ids(ids)}.",
                    ids,
                )
            )
    for match in matches:
        if match.status == "missing" and match.requirement.kind == "must":
            suggestions.append(
                Suggestion(
                    "missing",
                    f"Missing must-have: {match.requirement.text}. Your CV does not show it; "
                    "learn it, or do not claim it.",
                    (),
                )
            )
    return suggestions


def _count(matches: list[RequirementMatch], kind: str) -> tuple[int, int]:
    of_kind = [m for m in matches if m.requirement.kind == kind]
    return sum(1 for m in of_kind if m.status == "matched"), len(of_kind)


def template_summary(
    matches: list[RequirementMatch], score: ScoreResult, required_years: int | None, found_years: float
) -> str:
    must_matched, must_total = _count(matches, "must")
    nice_matched, nice_total = _count(matches, "nice")
    parts = [f"Fit score {score.score}/100."]
    if must_total:
        parts.append(f"The CV shows {must_matched} of {must_total} must-have requirements")
        parts[-1] += f" and {nice_matched} of {nice_total} nice-to-haves." if nice_total else "."
    elif nice_total:
        parts.append(f"The CV shows {nice_matched} of {nice_total} nice-to-have requirements.")
    else:
        parts.append("No requirements could be read from the job description.")
    if required_years:
        verdict = "meets" if found_years >= required_years else "is below"
        parts.append(
            f"Dated experience adds up to {found_years:g} years, "
            f"which {verdict} the {required_years} asked for."
        )
    else:
        parts.append(f"Dated experience adds up to {found_years:g} years; the job asks for no minimum.")
    if not score.component("semantic").available:
        parts.append("Semantic similarity is not part of this score yet.")
    return " ".join(parts)


def breakdown_json(
    score: ScoreResult, required_years: int | None, found_years: float, raw_similarity: float | None = None
) -> dict[str, Any]:
    components: dict[str, Any] = {}
    for c in score.components:
        entry: dict[str, Any] = {
            "weight": c.weight,
            "available": c.available,
            "value": None if c.value is None else round(c.value, 4),
            "effectiveWeight": round(c.effective_weight, 2),
            "points": round(c.points, 2),
            "note": c.note,
        }
        if c.counts:
            entry.update(c.counts)
        if c.name == "years":
            entry["requiredYears"] = required_years
            entry["foundYears"] = found_years
        if c.name == "semantic" and raw_similarity is not None:
            entry["rawCosine"] = round(raw_similarity, 4)
        components[c.name] = entry
    return {"components": components, "availableWeight": score.available_weight}


def requirements_json(matches: list[RequirementMatch]) -> list[dict[str, Any]]:
    return [
        {
            "text": m.requirement.text,
            "kind": m.requirement.kind,
            "status": m.status,
            "skills": list(m.requirement.skills),
            "matchedSkills": list(m.matched_skills),
            "matchMethod": m.method,
            "similarity": m.similarity,
            "evidence": [
                {"lineId": e.line_id, "text": e.text, "similarity": e.similarity} for e in m.evidence
            ],
        }
        for m in matches
    ]


def experience_json(cv: CVFacts, required_years: int | None) -> dict[str, Any]:
    found = cv.years
    return {
        "requiredYears": required_years,
        "foundYears": found,
        "foundMonths": cv.total_months,
        "meetsRequirement": None if not required_years else found >= required_years,
        "entries": [
            {
                "lineId": e.line_id,
                "text": e.text,
                "start": e.start.iso(),
                "end": e.end.iso(),
                "present": e.is_open,
                "months": e.months,
                "years": months_to_years(e.months),
            }
            for e in cv.entries
        ],
    }


def build_report(
    doc: ParsedDocument,
    job: JobRequirements,
    taxonomy: Taxonomy,
    today: YearMonth,
    extraction: dict[str, Any] | None = None,
    semantic: SemanticInputs | None = None,
) -> AnalysisReport:
    cv = extract_cv(doc, taxonomy, today)
    matches = match_requirements(job.requirements, cv, doc, semantic)
    found_years = cv.years
    raw_similarity = semantic.document_similarity if semantic is not None else None
    semantic_value = None if raw_similarity is None else scale_document_similarity(raw_similarity)
    score = compute_score(matches, job.required_years, found_years, semantic_value)
    return AnalysisReport(
        score=score.score,
        breakdown=breakdown_json(score, job.required_years, found_years, raw_similarity),
        requirements=requirements_json(matches),
        experience=experience_json(cv, job.required_years),
        summary=template_summary(matches, score, job.required_years, found_years),
        suggestions=[s.to_json() for s in template_suggestions(matches)],
        warnings=[{"code": code, "message": WARNING_MESSAGES[code]} for code in doc.warnings],
        extraction={"method": job.method, **(extraction or {})},
        guardrail_drops=0,
        matches=tuple(matches),
    )
