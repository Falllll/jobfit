import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { doneAnalysis } from "@/test/sample";
import { Report } from "./Report";

const result = doneAnalysis.result!;

describe("Report", () => {
  it("shows the score and every part of the breakdown, including semantic as not available yet", () => {
    render(<Report analysis={doneAnalysis} result={result} />);
    expect(screen.getByTestId("score")).toHaveTextContent("78");
    expect(within(screen.getByTestId("component-must")).getByText("5 of 6 matched", { exact: false })).toBeInTheDocument();
    const semantic = screen.getByTestId("component-semantic");
    expect(within(semantic).getByText("not available yet")).toBeInTheDocument();
    expect(within(semantic).getByText(/weight 15, not counted/)).toBeInTheDocument();
    expect(screen.getByText(/Only 85 of 100 could be measured/)).toBeInTheDocument();
  });

  it("lists requirements with kind, status and the CV evidence lines, must-haves first", () => {
    render(<Report analysis={doneAnalysis} result={result} />);
    const rows = screen.getAllByRole("row").slice(1);
    expect(rows.map((row) => within(row).getAllByRole("cell")[0].textContent)).toEqual(["PostgreSQL", "Kubernetes", "Kafka"]);
    const postgres = rows[0];
    expect(within(postgres).getByText("matched")).toBeInTheDocument();
    expect(within(postgres).getByText("L7")).toHaveAttribute("title", "Line 7 of your CV");
    expect(within(rows[1]).getByText("Not found in your CV")).toBeInTheDocument();
  });

  it("shows the experience check and the suggestions", () => {
    render(<Report analysis={doneAnalysis} result={result} />);
    expect(screen.getByText("7.8")).toBeInTheDocument();
    expect(screen.getByText("meets it")).toBeInTheDocument();
    expect(screen.getByText(/Nov 2023 – present/)).toBeInTheDocument();
    expect(screen.getByText("Highlight PostgreSQL: your CV shows it on L7.")).toBeInTheDocument();
    expect(screen.getByText("Missing must-have: Kubernetes.")).toBeInTheDocument();
  });

  it("shows extraction warnings and the job title", () => {
    const warned = { ...result, warnings: [{ code: "interleaved_dates", message: "Two columns were merged." }] };
    render(<Report analysis={doneAnalysis} result={warned} />);
    expect(screen.getByRole("note")).toHaveTextContent("Two columns were merged.");
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Backend Engineer");
  });
});

describe("extraction path", () => {
  it("says when the model's answer was not usable", () => {
    const fellBack = { ...result, extraction: { method: "deterministic" as const, fallbackReason: "schema" } };
    render(<Report analysis={doneAnalysis} result={fellBack} />);
    expect(screen.getByText(/could not be used/)).toBeInTheDocument();
  });

  it("credits the model when it was used", () => {
    render(<Report analysis={doneAnalysis} result={{ ...result, extraction: { method: "llm" } }} />);
    expect(screen.getByText(/read by the local model/)).toBeInTheDocument();
  });
});

describe("semantic matching", () => {
  it("shows the cosine and marks requirements matched by meaning", () => {
    const semantic = {
      ...result,
      breakdown: {
        availableWeight: 100,
        components: {
          ...result.breakdown.components,
          semantic: { weight: 15, available: true, value: 0.85, effectiveWeight: 15, points: 12.75, note: null, rawCosine: 0.74 },
        },
      },
      requirements: [
        {
          text: "REST API design",
          kind: "must" as const,
          status: "partial" as const,
          skills: [],
          matchedSkills: [],
          matchMethod: "semantic" as const,
          similarity: 0.55,
          evidence: [{ lineId: "L7", text: "- Built REST APIs.", similarity: 0.55 }],
        },
      ],
    };
    render(<Report analysis={doneAnalysis} result={semantic} />);
    expect(within(screen.getByTestId("component-semantic")).getByText(/cosine 0.74/)).toBeInTheDocument();
    expect(screen.getByText("by meaning · 0.55")).toBeInTheDocument();
    expect(screen.queryByText(/could be measured/)).not.toBeInTheDocument();
  });
});

describe("guardrail drops", () => {
  it("says how many model suggestions were removed", () => {
    render(<Report analysis={doneAnalysis} result={{ ...result, guardrailDrops: 2 }} />);
    expect(screen.getByTestId("guardrail-drops")).toHaveTextContent("2 suggestions from the model were removed");
  });

  it("says nothing when none were removed", () => {
    render(<Report analysis={doneAnalysis} result={{ ...result, guardrailDrops: 0 }} />);
    expect(screen.queryByTestId("guardrail-drops")).not.toBeInTheDocument();
  });
});
