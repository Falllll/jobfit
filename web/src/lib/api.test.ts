import { describe, expect, it, vi } from "vitest";
import { doneAnalysis } from "@/test/sample";
import {
  ApiError,
  LIMITS,
  apiUrl,
  createAnalysis,
  fetchAnalysis,
  fetchHealth,
  isFinished,
  readiness,
  type Health,
} from "./api";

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

describe("createAnalysis", () => {
  const cv = new File(["%PDF-1.7"], "cv.pdf", { type: "application/pdf" });

  it("posts multipart cv + jd and returns id and token", async () => {
    const fetcher = vi.fn<typeof fetch>(async () => Response.json({ id: "abc", deleteToken: "tok" }, { status: 202 }));

    await expect(createAnalysis(cv, "a job", fetcher)).resolves.toEqual({ id: "abc", deleteToken: "tok" });

    const [url, init] = fetcher.mock.calls[0];
    expect(url).toBe("http://localhost:8000/api/analyses");
    expect(init?.method).toBe("POST");
    const body = init?.body as FormData;
    expect(body.get("jd")).toBe("a job");
    expect((body.get("cv") as File).name).toBe("cv.pdf");
  });

  it("surfaces the API's detail as an ApiError", async () => {
    const fetcher = vi.fn<typeof fetch>(async () => Response.json({ detail: "Too many analyses" }, { status: 429 }));
    const error = await createAnalysis(cv, "jd", fetcher).catch((caught: unknown) => caught);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 429, message: "Too many analyses" });
  });

  it("handles a non-JSON 413 from the body limit", async () => {
    const fetcher = vi.fn<typeof fetch>(async () => new Response("Content Too Large", { status: 413 }));
    await expect(createAnalysis(cv, "jd", fetcher)).rejects.toMatchObject({ status: 413, message: "The upload is too large." });
  });

  it("turns FastAPI validation arrays into a readable message", async () => {
    const fetcher = vi.fn<typeof fetch>(async () => Response.json({ detail: [{ loc: ["body", "cv"] }] }, { status: 422 }));
    await expect(createAnalysis(cv, "jd", fetcher)).rejects.toThrow("Please check the CV file");
  });
});

describe("fetchAnalysis", () => {
  it("returns the analysis", async () => {
    const fetcher = vi.fn<typeof fetch>(async () => Response.json(doneAnalysis));
    await expect(fetchAnalysis(doneAnalysis.id, fetcher)).resolves.toEqual(doneAnalysis);
    expect(fetcher.mock.calls[0][0]).toBe(`http://localhost:8000/api/analyses/${doneAnalysis.id}`);
  });

  it("encodes the id", async () => {
    const fetcher = vi.fn<typeof fetch>(async () => Response.json(doneAnalysis));
    await fetchAnalysis("../x", fetcher);
    expect(fetcher.mock.calls[0][0]).toBe("http://localhost:8000/api/analyses/..%2Fx");
  });

  it("throws 404 as ApiError", async () => {
    const fetcher = vi.fn<typeof fetch>(async () => Response.json({ detail: "Analysis not found." }, { status: 404 }));
    await expect(fetchAnalysis("x", fetcher)).rejects.toMatchObject({ status: 404 });
  });
});

it("knows the API limits and finished states", () => {
  expect(LIMITS).toEqual({ maxPdfBytes: 5242880, jdMinChars: 200, jdMaxChars: 20000, analysesPerHour: 5 });
  expect(isFinished("done") && isFinished("failed")).toBe(true);
  expect(isFinished("matching")).toBe(false);
});
