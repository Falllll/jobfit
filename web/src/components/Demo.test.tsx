import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { doneAnalysis } from "@/test/sample";
import { Demo } from "./Demo";

const reports = [
  { ...doneAnalysis, id: "d1", jobTitle: "Backend role", isDemo: true },
  { ...doneAnalysis, id: "d2", jobTitle: "Mobile role", isDemo: true, result: { ...doneAnalysis.result!, score: 41 } },
];

describe("Demo", () => {
  it("shows the demo reports with a tab per report", async () => {
    const fetcher = vi.fn<typeof fetch>(async () => Response.json({ note: "Computed once.", reports }));
    render(<Demo fetcher={fetcher} />);
    expect(await screen.findByText(/Computed once\./)).toBeInTheDocument();
    expect(screen.getByTestId("score")).toHaveTextContent("78");
    fireEvent.click(screen.getByRole("tab", { name: /Mobile role/ }));
    expect(screen.getByRole("tab", { name: /Mobile role/ })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByTestId("score")).toHaveTextContent("41");
  });

  it("says when the API is down", async () => {
    render(<Demo fetcher={vi.fn<typeof fetch>(async () => Promise.reject(new TypeError("down")))} />);
    expect(await screen.findByText(/demo reports cannot load/)).toBeInTheDocument();
  });
});
