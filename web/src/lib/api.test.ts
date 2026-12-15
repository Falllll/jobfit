import { describe, expect, it, vi } from "vitest";
import { apiUrl, fetchHealth, readiness, type Health } from "./api";

const healthy: Health = {
  ok: true,
  database: true,
  ollama: { reachable: true, chatModelPulled: true, embedModelPulled: true },
  model: "granite4.1:8b-q4_K_M",
  embeddingModel: "qwen3-embedding:0.6b",
};

describe("apiUrl", () => {
  it("joins base and path", () => {
    expect(apiUrl("/api/health", "http://api.test/")).toBe("http://api.test/api/health");
    expect(apiUrl("/api/health", "")).toBe("http://localhost:8000/api/health");
  });
});

describe("fetchHealth", () => {
  it("reads the body of a 503 too", async () => {
    const down = { ...healthy, ok: false, ollama: { reachable: false, chatModelPulled: false, embedModelPulled: false } };
    const fetcher = vi.fn<typeof fetch>(async () => Response.json(down, { status: 503 }));
    await expect(fetchHealth(fetcher)).resolves.toEqual(down);
  });

  it("rejects an unexpected payload", async () => {
    const fetcher = vi.fn<typeof fetch>(async () => Response.json({ ok: true }));
    await expect(fetchHealth(fetcher)).rejects.toThrow("Unexpected health response");
  });
});

describe("readiness", () => {
  it("names the first missing piece", () => {
    expect(readiness(healthy)).toBe("ready");
    expect(readiness({ ...healthy, database: false })).toBe("database-down");
    expect(readiness({ ...healthy, ollama: { ...healthy.ollama, reachable: false } })).toBe("ollama-down");
    expect(readiness({ ...healthy, ollama: { ...healthy.ollama, embedModelPulled: false } })).toBe("model-missing");
  });
});
