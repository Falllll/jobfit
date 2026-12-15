import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { SystemStatus } from "./SystemStatus";

afterEach(() => vi.unstubAllGlobals());

describe("SystemStatus", () => {
  it("shows the model names once the API answers", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        Response.json({
          ok: true,
          database: true,
          ollama: { reachable: true, chatModelPulled: true, embedModelPulled: true },
          model: "granite4.1:8b-q4_K_M",
          embeddingModel: "qwen3-embedding:0.6b",
        }),
      ),
    );
    render(<SystemStatus />);
    expect(await screen.findByText("granite4.1:8b-q4_K_M")).toBeInTheDocument();
    expect(screen.getByText("Local model ready")).toBeInTheDocument();
  });

  it("says when the API is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => Promise.reject(new TypeError("fetch failed"))));
    render(<SystemStatus />);
    expect(await screen.findByText("API is not reachable.")).toBeInTheDocument();
  });
});
