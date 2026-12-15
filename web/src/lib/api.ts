export type Health = {
  ok: boolean;
  database: boolean;
  ollama: { reachable: boolean; chatModelPulled: boolean; embedModelPulled: boolean };
  model: string;
  embeddingModel: string;
};

const DEFAULT_API_URL = "http://localhost:8000";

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
