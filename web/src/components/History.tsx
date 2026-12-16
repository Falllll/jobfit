"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ApiError, deleteAnalysis, fetchAnalysis, type Analysis } from "@/lib/api";
import { forgetAnalysis, readHistory, type HistoryEntry } from "@/lib/history";

type Row =
  | { kind: "loading"; entry: HistoryEntry }
  | { kind: "ready"; entry: HistoryEntry; analysis: Analysis }
  | { kind: "gone"; entry: HistoryEntry }
  | { kind: "offline"; entry: HistoryEntry };

const DATE = new Intl.DateTimeFormat("en-GB", { day: "2-digit", month: "short", year: "numeric" });

function shortDate(iso: string): string {
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? "" : DATE.format(date);
}

async function loadRow(entry: HistoryEntry, fetcher: typeof fetch): Promise<Row> {
  try {
    return { kind: "ready", entry, analysis: await fetchAnalysis(entry.id, fetcher) };
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return { kind: "gone", entry };
    return { kind: "offline", entry };
  }
}

function DeleteControl({ onDelete, label }: { onDelete: () => Promise<void>; label: string }) {
  const [step, setStep] = useState<"idle" | "confirm" | "busy" | "error">("idle");

  if (step === "idle" || step === "error") {
    return (
      <span className="flex items-center gap-2">
        {step === "error" ? <span className="text-xs text-redpen">Could not delete.</span> : null}
        <button
          type="button"
          onClick={() => setStep("confirm")}
          aria-label={`Delete ${label}`}
          className="min-h-10 rounded-sm px-2 text-xs font-medium text-pencil transition-colors hover:text-redpen focus-visible:outline-2 focus-visible:outline-ink"
        >
          Delete
        </button>
      </span>
    );
  }
  return (
    <span className="flex items-center gap-1">
      <button
        type="button"
        disabled={step === "busy"}
        onClick={async () => {
          setStep("busy");
          try {
            await onDelete();
          } catch {
            setStep("error");
          }
        }}
        className="min-h-10 rounded-sm bg-redpen-wash px-2 text-xs font-semibold text-redpen transition-transform active:scale-[0.97] disabled:opacity-60"
      >
        {step === "busy" ? "Deleting…" : "Delete for good"}
      </button>
      <button
        type="button"
        disabled={step === "busy"}
        onClick={() => setStep("idle")}
        className="min-h-10 rounded-sm px-2 text-xs text-pencil hover:text-ink"
      >
        Keep
      </button>
    </span>
  );
}

function Score({ row }: { row: Row }) {
  if (row.kind === "ready" && row.analysis.status === "done" && row.analysis.result) {
    return (
      <span className="text-right font-mono text-2xl font-semibold tabular-nums tracking-tight text-ink">
        {row.analysis.result.score}
      </span>
    );
  }
  return <span className="text-right font-mono text-2xl text-faint">–</span>;
}

function Detail({ row }: { row: Row }) {
  if (row.kind === "loading") return <span className="text-pencil">Loading…</span>;
  if (row.kind === "gone") return <span className="text-pencil">No longer on the server.</span>;
  if (row.kind === "offline") return <span className="text-amber">API not reachable.</span>;
  const { analysis } = row;
  if (analysis.status === "failed") return <span className="text-redpen">Failed: {analysis.error ?? "unknown error"}</span>;
  if (analysis.status !== "done") return <span className="text-amber">In progress: {analysis.status}</span>;
  return <span className="break-all text-pencil">{analysis.cvFilename}</span>;
}

export function History({ fetcher = fetch }: { fetcher?: typeof fetch }) {
  const [rows, setRows] = useState<Row[] | null>(null);

  useEffect(() => {
    let cancelled = false;
    const entries = readHistory();
    void Promise.all(entries.map((entry) => loadRow(entry, fetcher))).then((loaded) => {
      if (!cancelled) setRows(loaded);
    });
    return () => {
      cancelled = true;
    };
  }, [fetcher]);

  if (rows === null) return <p className="text-sm text-pencil">Loading…</p>;
  if (rows.length === 0) {
    return (
      <div className="flex flex-col gap-2 border-t border-rule pt-6">
        <p className="text-sm text-ink-soft">No analyses in this browser yet.</p>
        <p className="text-sm text-pencil">
          <Link href="/" className="font-medium text-ink underline decoration-rule-strong underline-offset-4 hover:decoration-ink">
            Check a CV
          </Link>{" "}
          or open the{" "}
          <Link href="/demo" className="font-medium text-ink underline decoration-rule-strong underline-offset-4 hover:decoration-ink">
            demo reports
          </Link>
          .
        </p>
      </div>
    );
  }

  async function remove(entry: HistoryEntry) {
    await deleteAnalysis(entry.id, entry.deleteToken, fetcher);
    forgetAnalysis(entry.id);
    setRows((current) => current?.filter((row) => row.entry.id !== entry.id) ?? null);
  }

  return (
    <ol aria-label="Your analyses" className="flex flex-col border-t border-rule">
      {rows.map((row) => {
        const title = row.kind === "ready" ? (row.analysis.jobTitle ?? "Untitled job") : "Analysis";
        return (
          <li
            key={row.entry.id}
            className="grid grid-cols-[3.5rem_1fr_auto] items-center gap-4 border-b border-rule-soft py-3"
          >
            <Score row={row} />
            <span className="flex min-w-0 flex-col gap-0.5">
              {row.kind === "gone" ? (
                <span className="text-sm font-medium text-ink-soft">{title}</span>
              ) : (
                <Link
                  href={`/analyses/${row.entry.id}`}
                  className="truncate text-sm font-medium text-ink underline decoration-transparent underline-offset-4 hover:decoration-rule-strong"
                >
                  {title}
                </Link>
              )}
              <span className="flex flex-wrap gap-x-2 text-xs">
                <span className="font-mono tabular-nums text-faint">{shortDate(row.entry.createdAt)}</span>
                <Detail row={row} />
              </span>
            </span>
            {row.kind === "gone" ? (
              <button
                type="button"
                onClick={() => {
                  forgetAnalysis(row.entry.id);
                  setRows((current) => current?.filter((r) => r.entry.id !== row.entry.id) ?? null);
                }}
                className="min-h-10 rounded-sm px-2 text-xs font-medium text-pencil hover:text-ink"
              >
                Remove from list
              </button>
            ) : (
              <DeleteControl label={title} onDelete={() => remove(row.entry)} />
            )}
          </li>
        );
      })}
    </ol>
  );
}
