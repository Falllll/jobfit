import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { AnalysisProgress, stepIndex } from "./AnalysisProgress";

describe("AnalysisProgress", () => {
  it("marks earlier steps done and the current one", () => {
    render(<AnalysisProgress status="matching" />);
    const current = screen.getByRole("listitem", { current: "step" });
    expect(current).toHaveTextContent("Matching");
    expect(screen.getAllByText("✓")).toHaveLength(3);
  });

  it("orders statuses", () => {
    expect(stepIndex("queued")).toBe(0);
    expect(stepIndex("writing")).toBe(4);
    expect(stepIndex("done")).toBe(5);
  });
});
