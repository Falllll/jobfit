"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { ApiError, eventsUrl, fetchAnalysis, isFinished, type Analysis, type StatusEvent } from "@/lib/api";
import { AnalysisProgress } from "./AnalysisProgress";
import { Report } from "./Report";

export const POLL_INTERVAL_MS = 1500;

type State =
  | { kind: "loading" }
  | { kind: "ready"; analysis: Analysis; retrying: boolean }
  | { kind: "not-found" }
  | { kind: "offline" };

/** The parts of EventSource this view uses (so tests can pass a fake one). */
export type EventSourceLike = {
  addEventListener(type: string, listener: (event: MessageEvent<string>) => void): void;
  onerror: ((event: Event) => void) | null;
  close(): void;
};
export type OpenEvents = (url: string) => EventSourceLike;

const browserEvents: OpenEvents | null =
  typeof EventSource === "undefined" ? null : (url) => new EventSource(url) as unknown as EventSourceLike;

/**
 * Loads the analysis once, then follows its progress over server-sent events
 * (GET /api/analyses/{id}/events), fetching the full result when it finishes. Falls back to polling
 * every ~1.5 s when EventSource is missing or the stream errors.
 */
export function useAnalysis(
  id: string,
  { fetcher = fetch, openEvents = browserEvents, intervalMs = POLL_INTERVAL_MS }: {
    fetcher?: typeof fetch;
    openEvents?: OpenEvents | null;
    intervalMs?: number;
  } = {},
): State {
  const [state, setState] = useState<State>({ kind: "loading" });

  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let source: EventSourceLike | undefined;

    function stopEvents() {
      source?.close();
      source = undefined;
    }

    async function load(): Promise<Analysis | null> {
      try {
        const analysis = await fetchAnalysis(id, fetcher);
        if (!cancelled) setState({ kind: "ready", analysis, retrying: false });
        return analysis;
      } catch (error) {
        if (cancelled) return null;
        if (error instanceof ApiError && (error.status === 404 || error.status === 422)) {
          setState({ kind: "not-found" });
          return null;
        }
        setState((previous) => (previous.kind === "ready" ? { ...previous, retrying: true } : { kind: "offline" }));
        throw error;
      }
    }

    async function poll() {
      try {
        const analysis = await load();
        if (analysis && !isFinished(analysis.status) && !cancelled) timer = setTimeout(poll, intervalMs);
      } catch {
        if (!cancelled) timer = setTimeout(poll, intervalMs * 2);
      }
    }

    function follow() {
      if (!openEvents) {
        timer = setTimeout(poll, intervalMs);
        return;
      }
      source = openEvents(eventsUrl(id));
      source.addEventListener("status", (message) => {
        if (cancelled) return;
        const update = JSON.parse(message.data) as StatusEvent;
        setState((previous) =>
          previous.kind === "ready"
            ? { kind: "ready", retrying: false, analysis: { ...previous.analysis, ...update } }
            : previous,
        );
        if (isFinished(update.status)) {
          stopEvents();
          void poll(); // one fetch for the full result (or the stored error)
        }
      });
      source.addEventListener("gone", () => {
        stopEvents();
        if (!cancelled) setState({ kind: "not-found" });
      });
      source.onerror = () => {
        // The browser would reconnect on its own; polling is simpler to reason about.
        stopEvents();
        if (!cancelled) timer = setTimeout(poll, intervalMs);
      };
    }

    async function start() {
      try {
        const analysis = await load();
        if (analysis && !isFinished(analysis.status) && !cancelled) follow();
      } catch {
        if (!cancelled) timer = setTimeout(poll, intervalMs * 2);
      }
    }

    void start();
    return () => {
      cancelled = true;
      stopEvents();
      if (timer) clearTimeout(timer);
    };
  }, [id, fetcher, openEvents, intervalMs]);

  return state;
}

function Notice({ title, children }: { title: string; children?: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-3">
      <h1 className="text-xl font-semibold tracking-tight text-ink">{title}</h1>
      {children}
      <Link href="/" className="text-sm font-medium text-ink underline decoration-rule-strong underline-offset-4 hover:decoration-ink">
        Start a new analysis
      </Link>
    </div>
  );
}

export function AnalysisView({
  id,
  fetcher,
  openEvents,
}: {
  id: string;
  fetcher?: typeof fetch;
  openEvents?: OpenEvents | null;
}) {
  const state = useAnalysis(id, { fetcher, openEvents });

  if (state.kind === "loading") return <p className="text-sm text-pencil" role="status">Loading…</p>;
  if (state.kind === "not-found") return <Notice title="This analysis does not exist" />;
  if (state.kind === "offline") {
    return (
      <Notice title="The API is not reachable">
        <p className="text-sm text-ink-soft">Retrying… Check that the API is running on this machine.</p>
      </Notice>
    );
  }

  const { analysis, retrying } = state;
  if (analysis.status === "failed") {
    return (
      <Notice title="The analysis failed">
        <p role="alert" className="max-w-xl text-sm text-redpen">
          {analysis.error ?? "Something went wrong."}
        </p>
      </Notice>
    );
  }
  if (analysis.status === "done" && analysis.result) {
    return <Report analysis={analysis} result={analysis.result} />;
  }

  return (
    <div className="flex max-w-md flex-col gap-6">
      <div className="flex flex-col gap-1">
        <h1 className="text-xl font-semibold tracking-tight text-ink">Checking the fit</h1>
        <p className="text-sm text-pencil">
          <span className="break-all">{analysis.cvFilename}</span> · a minute or two on the local model
        </p>
      </div>
      <AnalysisProgress status={analysis.status} warming={analysis.warming ?? false} />
      {retrying ? (
        <p role="status" className="text-xs text-amber">
          Lost contact with the API; retrying…
        </p>
      ) : null}
    </div>
  );
}

export function AnalysisFromUrl() {
  const params = useParams<{ id: string }>();
  return <AnalysisView id={params.id} />;
}
