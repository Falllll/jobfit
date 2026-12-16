export type Health = {
  ok: boolean;
  database: boolean;
  ollama: { reachable: boolean; chatModelPulled: boolean; embedModelPulled: boolean };
  model: string;
  embeddingModel: string;
};

const DEFAULT_API_URL = "http://localhost:8000";

/** Mirrors the API's limits (api/app/config.py) so the form can say them before uploading. */
export const LIMITS = {
  maxPdfBytes: 5 * 1024 * 1024,
  jdMinChars: 200,
  jdMaxChars: 20_000,
  analysesPerHour: 5,
} as const;

export function apiUrl(path: string, base: string | undefined = process.env.NEXT_PUBLIC_API_URL): string {
  const root = (base && base.trim() !== "" ? base : DEFAULT_API_URL).replace(/\/+$/, "");
  return `${root}/${path.replace(/^\/+/, "")}`;
}

export function isHealth(value: unknown): value is Health {
  if (typeof value !== "object" || value === null) return false;
  const v = value as Record<string, unknown>;
  const ollama = v.ollama as Record<string, unknown> | null | undefined;
  return (
    typeof v.ok === "boolean" &&
    typeof v.database === "boolean" &&
    typeof v.model === "string" &&
    typeof v.embeddingModel === "string" &&
    typeof ollama === "object" &&
    ollama !== null &&
    typeof ollama.reachable === "boolean" &&
    typeof ollama.chatModelPulled === "boolean" &&
    typeof ollama.embedModelPulled === "boolean"
  );
}

/** The API answers 503 with the same body when Ollama or a model is missing, so read the body either way. */
export async function fetchHealth(fetcher: typeof fetch = fetch): Promise<Health> {
  const response = await fetcher(apiUrl("/api/health"), { headers: { Accept: "application/json" }, cache: "no-store" });
  const body: unknown = await response.json();
  if (!isHealth(body)) throw new Error("Unexpected health response");
  return body;
}

export type Readiness = "ready" | "ollama-down" | "model-missing" | "database-down";

export function readiness(health: Health): Readiness {
  if (!health.database) return "database-down";
  if (!health.ollama.reachable) return "ollama-down";
  if (!health.ollama.chatModelPulled || !health.ollama.embedModelPulled) return "model-missing";
  return "ready";
}

// --- Analyses -----------------------------------------------------------------------------------

export type AnalysisStatus = "queued" | "parsing" | "extracting" | "matching" | "writing" | "done" | "failed";
export type RequirementStatus = "matched" | "partial" | "missing";
export type ComponentName = "must" | "nice" | "years" | "semantic";

export type Evidence = { lineId: string; text: string; similarity?: number | null };

export type RequirementRow = {
  text: string;
  kind: "must" | "nice";
  status: RequirementStatus;
  skills: string[];
  matchedSkills: string[];
  matchMethod?: "taxonomy" | "semantic" | null;
  similarity?: number | null;
  evidence: Evidence[];
};

export type ScoreComponent = {
  weight: number;
  available: boolean;
  value: number | null;
  effectiveWeight: number;
  points: number;
  note: string | null;
  matched?: number;
  partial?: number;
  missing?: number;
  total?: number;
  requiredYears?: number | null;
  foundYears?: number;
  rawCosine?: number;
};

export type Breakdown = {
  components: Record<ComponentName, ScoreComponent>;
  availableWeight: number;
};

export type ExperienceEntry = {
  lineId: string;
  text: string;
  start: string;
  end: string;
  present: boolean;
  months: number;
  years: number;
};

export type Experience = {
  requiredYears: number | null;
  foundYears: number;
  foundMonths: number;
  meetsRequirement: boolean | null;
  entries: ExperienceEntry[];
};

export type Suggestion = { type: "highlight" | "missing"; text: string; lineIds: string[] };

export type AnalysisResult = {
  score: number;
  breakdown: Breakdown;
  requirements: RequirementRow[];
  experience: Experience;
  summary: string;
  suggestions: Suggestion[];
  guardrailDrops: number;
  timingsMs: Record<string, number | string>;
  warnings: { code: string; message: string }[];
  extraction: { method?: "llm" | "deterministic"; [key: string]: unknown };
};

export type Analysis = {
  id: string;
  status: AnalysisStatus;
  /** The worker is waiting for Ollama to load the chat model (cold start). */
  warming?: boolean;
  isDemo?: boolean;
  error: string | null;
  jobTitle: string | null;
  cvFilename: string;
  modelName: string | null;
  createdAt: string;
  finishedAt: string | null;
  result: AnalysisResult | null;
};

export type AnalysisCreated = { id: string; deleteToken: string };

/** An error the API explained (its `detail`), with the HTTP status. */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function readError(response: Response): Promise<ApiError> {
  let detail = `Request failed (${response.status}).`;
  try {
    const body: unknown = await response.json();
    const raw = (body as { detail?: unknown } | null)?.detail;
    if (typeof raw === "string") detail = raw;
    else if (Array.isArray(raw) && raw.length > 0) detail = "Please check the CV file and the job description.";
  } catch {
    if (response.status === 413) detail = "The upload is too large.";
  }
  return new ApiError(detail, response.status);
}

export function isAnalysisCreated(value: unknown): value is AnalysisCreated {
  const v = value as Record<string, unknown> | null;
  return typeof v === "object" && v !== null && typeof v.id === "string" && typeof v.deleteToken === "string";
}

export function isAnalysis(value: unknown): value is Analysis {
  const v = value as Record<string, unknown> | null;
  return (
    typeof v === "object" &&
    v !== null &&
    typeof v.id === "string" &&
    typeof v.status === "string" &&
    typeof v.cvFilename === "string" &&
    (v.result === null || typeof v.result === "object")
  );
}

export async function createAnalysis(cv: File, jd: string, fetcher: typeof fetch = fetch): Promise<AnalysisCreated> {
  const form = new FormData();
  form.append("cv", cv);
  form.append("jd", jd);
  const response = await fetcher(apiUrl("/api/analyses"), { method: "POST", body: form });
  if (!response.ok) throw await readError(response);
  const body: unknown = await response.json();
  if (!isAnalysisCreated(body)) throw new Error("Unexpected response from the API.");
  return body;
}

export async function fetchAnalysis(id: string, fetcher: typeof fetch = fetch): Promise<Analysis> {
  const response = await fetcher(apiUrl(`/api/analyses/${encodeURIComponent(id)}`), {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!response.ok) throw await readError(response);
  const body: unknown = await response.json();
  if (!isAnalysis(body)) throw new Error("Unexpected response from the API.");
  return body;
}

export function isFinished(status: AnalysisStatus): boolean {
  return status === "done" || status === "failed";
}

/** One "status" event from GET /api/analyses/{id}/events. */
export type StatusEvent = { status: AnalysisStatus; warming: boolean; error: string | null };

export function eventsUrl(id: string): string {
  return apiUrl(`/api/analyses/${encodeURIComponent(id)}/events`);
}

/** DELETE /api/analyses/{id} with the delete token from upload. Resolves to "deleted" or "gone" (404). */
export async function deleteAnalysis(
  id: string,
  deleteToken: string,
  fetcher: typeof fetch = fetch,
): Promise<"deleted" | "gone"> {
  const response = await fetcher(apiUrl(`/api/analyses/${encodeURIComponent(id)}`), {
    method: "DELETE",
    headers: { "X-Delete-Token": deleteToken },
  });
  if (response.status === 204) return "deleted";
  if (response.status === 404) return "gone";
  throw await readError(response);
}

export type Demo = { note: string; reports: Analysis[] };

export async function fetchDemo(fetcher: typeof fetch = fetch): Promise<Demo> {
  const response = await fetcher(apiUrl("/api/demo"), { headers: { Accept: "application/json" } });
  if (!response.ok) throw await readError(response);
  const body = (await response.json()) as Partial<Demo>;
  if (!Array.isArray(body.reports) || !body.reports.every(isAnalysis)) {
    throw new Error("Unexpected response from the API.");
  }
  return { note: typeof body.note === "string" ? body.note : "", reports: body.reports };
}
