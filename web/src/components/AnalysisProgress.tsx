import type { AnalysisStatus } from "@/lib/api";

export const STEPS: { status: AnalysisStatus; label: string; detail: string }[] = [
  { status: "queued", label: "Queued", detail: "Waiting for the worker" },
  { status: "parsing", label: "Reading the CV", detail: "Numbering every line; the PDF is deleted after this" },
  { status: "extracting", label: "Reading the job", detail: "Finding must-haves, nice-to-haves and years" },
  { status: "matching", label: "Matching", detail: "Looking for each requirement in your CV lines" },
  { status: "writing", label: "Writing the report", detail: "Score, evidence and suggestions" },
];

export function stepIndex(status: AnalysisStatus): number {
  if (status === "done") return STEPS.length;
  return STEPS.findIndex((step) => step.status === status);
}

export const WARMING_DETAIL =
  "Warming up the model: the first analysis after a pause loads it into GPU memory, which can take a minute";

export function AnalysisProgress({ status, warming = false }: { status: AnalysisStatus; warming?: boolean }) {
  const current = stepIndex(status);
  return (
    <ol aria-label="Analysis progress" className="flex flex-col">
      {STEPS.map((step, index) => {
        const state = index < current ? "done" : index === current ? "current" : "todo";
        return (
          <li
            key={step.status}
            aria-current={state === "current" ? "step" : undefined}
            className="grid grid-cols-[2.5rem_1fr] items-baseline gap-3 py-2"
          >
            <span
              className={`text-right font-mono text-xs tabular-nums ${
                state === "todo" ? "text-faint" : state === "current" ? "text-ink" : "text-marker"
              }`}
            >
              {state === "done" ? "✓" : String(index + 1).padStart(2, "0")}
            </span>
            <span className="flex flex-col">
              <span
                className={`text-sm ${
                  state === "current" ? "font-semibold text-ink" : state === "done" ? "text-ink-soft" : "text-faint"
                }`}
              >
                {step.label}
                {state === "current" ? <span className="ml-2 inline-block animate-pulse text-pencil">…</span> : null}
              </span>
              {state === "current" ? (
                warming && step.status === "extracting" ? (
                  <span role="status" className="text-xs text-amber">
                    {WARMING_DETAIL}
                  </span>
                ) : (
                  <span className="text-xs text-pencil">{step.detail}</span>
                )
              ) : null}
            </span>
          </li>
        );
      })}
    </ol>
  );
}
