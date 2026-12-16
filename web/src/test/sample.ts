import type { Analysis } from "@/lib/api";

/** A report as the API returns it, for the fictional CV used in the API tests. */
export const doneAnalysis: Analysis = {
  id: "11111111-2222-3333-4444-555555555555",
  status: "done",
  error: null,
  jobTitle: "Backend Engineer",
  cvFilename: "fictional_cv.pdf",
  modelName: "granite4.1:8b-q4_K_M",
  createdAt: "2026-12-16T00:00:00Z",
  finishedAt: "2026-12-16T00:00:01Z",
  result: {
    score: 78,
    breakdown: {
      availableWeight: 85,
      components: {
        must: { weight: 50, available: true, value: 0.8333, effectiveWeight: 58.82, points: 49.02, note: null, matched: 5, partial: 0, missing: 1, total: 6 },
        nice: { weight: 15, available: true, value: 0.3333, effectiveWeight: 17.65, points: 5.88, note: null, matched: 1, partial: 0, missing: 2, total: 3 },
        years: { weight: 20, available: true, value: 1, effectiveWeight: 23.53, points: 23.53, note: null, requiredYears: 4, foundYears: 7.8 },
        semantic: {
          weight: 15,
          available: false,
          value: null,
          effectiveWeight: 0,
          points: 0,
          note: "Not available yet: embedding similarity is not enabled, so its weight is spread over the other parts.",
        },
      },
    },
    requirements: [
      {
        text: "PostgreSQL",
        kind: "must",
        status: "matched",
        skills: ["PostgreSQL"],
        matchedSkills: ["PostgreSQL"],
        evidence: [{ lineId: "L7", text: "- Built REST APIs with FastAPI and PostgreSQL." }],
      },
      { text: "Kafka", kind: "nice", status: "missing", skills: ["Kafka"], matchedSkills: [], evidence: [] },
      { text: "Kubernetes", kind: "must", status: "missing", skills: ["Kubernetes"], matchedSkills: [], evidence: [] },
    ],
    experience: {
      requiredYears: 4,
      foundYears: 7.8,
      foundMonths: 94,
      meetsRequirement: true,
      entries: [
        { lineId: "L6", text: "Senior Backend Engineer, Nov 2023 - Present", start: "2023-11", end: "2026-12", present: true, months: 38, years: 3.2 },
      ],
    },
    summary: "Fit score 78/100. The CV shows 5 of 6 must-have requirements.",
    suggestions: [
      { type: "highlight", text: "Highlight PostgreSQL: your CV shows it on L7.", lineIds: ["L7"] },
      { type: "missing", text: "Missing must-have: Kubernetes.", lineIds: [] },
    ],
    guardrailDrops: 0,
    timingsMs: { total: 40 },
    warnings: [],
    extraction: { method: "deterministic" },
  },
};
