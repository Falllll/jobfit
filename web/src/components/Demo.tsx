"use client";

import { useEffect, useState } from "react";
import { fetchDemo, type Demo as DemoData } from "@/lib/api";
import { Report } from "./Report";

type State = { kind: "loading" } | { kind: "ready"; demo: DemoData } | { kind: "offline" };

export function Demo({ fetcher = fetch }: { fetcher?: typeof fetch }) {
  const [state, setState] = useState<State>({ kind: "loading" });
  const [selected, setSelected] = useState(0);

  useEffect(() => {
    let cancelled = false;
    fetchDemo(fetcher).then(
      (demo) => !cancelled && setState({ kind: "ready", demo }),
      () => !cancelled && setState({ kind: "offline" }),
    );
    return () => {
      cancelled = true;
    };
  }, [fetcher]);

  if (state.kind === "loading") return <p className="text-sm text-pencil" role="status">Loading…</p>;
  if (state.kind === "offline") {
    return <p className="text-sm text-amber">The API is not reachable, so the demo reports cannot load.</p>;
  }
  const { reports, note } = state.demo;
  if (reports.length === 0) return <p className="text-sm text-pencil">No demo reports are installed.</p>;
  const current = reports[Math.min(selected, reports.length - 1)];

  return (
    <div className="flex flex-col gap-8">
      <p className="max-w-2xl rounded-md bg-field px-4 py-3 text-sm text-ink-soft">
        <span className="font-medium text-ink">Demo.</span> {note} Every person and company in them is invented.
        This page works with the model switched off.
      </p>
      <div role="tablist" aria-label="Demo reports" className="flex flex-wrap gap-2 border-b border-rule">
        {reports.map((report, index) => {
          const active = index === selected;
          return (
            <button
              key={report.id}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => setSelected(index)}
              className={`-mb-px flex min-h-11 items-baseline gap-2 border-b-2 px-3 py-2 text-left text-sm transition-colors ${
                active ? "border-ink text-ink" : "border-transparent text-pencil hover:text-ink"
              }`}
            >
              <span className="font-mono tabular-nums">{report.result?.score ?? "–"}</span>
              <span className={active ? "font-medium" : ""}>{report.jobTitle ?? "Fit report"}</span>
            </button>
          );
        })}
      </div>
      {current.result ? <Report analysis={current} result={current.result} /> : null}
    </div>
  );
}
