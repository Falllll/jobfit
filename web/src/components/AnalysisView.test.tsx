import { act, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Analysis } from "@/lib/api";
import { doneAnalysis } from "@/test/sample";
import { AnalysisView, POLL_INTERVAL_MS, type EventSourceLike } from "./AnalysisView";

const running = (status: Analysis["status"]): Analysis => ({ ...doneAnalysis, status, result: null, finishedAt: null });

afterEach(() => vi.useRealTimers());

describe("AnalysisView", () => {
  it("polls every ~1.5 s until the report is ready", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const replies = [running("parsing"), running("matching"), doneAnalysis];
    const fetcher = vi.fn<typeof fetch>(async () => Response.json(replies.shift() ?? doneAnalysis));

    render(<AnalysisView id={doneAnalysis.id} fetcher={fetcher} />);

    expect(await screen.findByText("Reading the CV")).toBeInTheDocument();
    await vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS);
    await waitFor(() => expect(screen.getByRole("listitem", { current: "step" })).toHaveTextContent("Matching"));
    await vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS);
    expect(await screen.findByTestId("score")).toHaveTextContent("78");

    await vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS * 3);
    expect(fetcher).toHaveBeenCalledTimes(3); // stops once done
  });

  it("shows a failed analysis with its readable error", async () => {
    const failed = { ...running("failed"), error: "Please upload a text-based PDF." };
    render(<AnalysisView id="x" fetcher={vi.fn<typeof fetch>(async () => Response.json(failed))} />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Please upload a text-based PDF.");
  });

  it("says when the analysis does not exist", async () => {
    const fetcher = vi.fn<typeof fetch>(async () => Response.json({ detail: "Analysis not found." }, { status: 404 }));
    render(<AnalysisView id="missing" fetcher={fetcher} />);
    expect(await screen.findByText("This analysis does not exist")).toBeInTheDocument();
  });

  it("says when the API is down", async () => {
    const fetcher = vi.fn<typeof fetch>(async () => Promise.reject(new TypeError("fetch failed")));
    render(<AnalysisView id="x" fetcher={fetcher} />);
    expect(await screen.findByText("The API is not reachable")).toBeInTheDocument();
  });
});

class FakeEvents implements EventSourceLike {
  static opened: FakeEvents[] = [];
  listeners = new Map<string, (event: MessageEvent<string>) => void>();
  onerror: ((event: Event) => void) | null = null;
  closed = false;
  constructor(public url: string) {
    FakeEvents.opened.push(this);
  }
  addEventListener(type: string, listener: (event: MessageEvent<string>) => void) {
    this.listeners.set(type, listener);
  }
  close() {
    this.closed = true;
  }
  emit(type: string, data: unknown) {
    this.listeners.get(type)?.(new MessageEvent(type, { data: JSON.stringify(data) }));
  }
}

describe("AnalysisView over server-sent events", () => {
  afterEach(() => {
    FakeEvents.opened = [];
  });
  const openEvents = (url: string) => new FakeEvents(url);

  it("follows status events, says when the model is warming up, then fetches the report once", async () => {
    const replies = [running("queued"), doneAnalysis];
    const fetcher = vi.fn<typeof fetch>(async () => Response.json(replies.shift() ?? doneAnalysis));
    render(<AnalysisView id={doneAnalysis.id} fetcher={fetcher} openEvents={openEvents} />);

    expect(await screen.findByText("Queued")).toBeInTheDocument();
    await waitFor(() => expect(FakeEvents.opened).toHaveLength(1));
    const source = FakeEvents.opened[0];
    expect(source.url).toContain(`/api/analyses/${doneAnalysis.id}/events`);

    act(() => source.emit("status", { status: "extracting", warming: true, error: null }));
    expect(await screen.findByText(/Warming up the model/)).toBeInTheDocument();

    act(() => source.emit("status", { status: "matching", warming: false, error: null }));
    await waitFor(() => expect(screen.getByRole("listitem", { current: "step" })).toHaveTextContent("Matching"));
    expect(screen.queryByText(/Warming up the model/)).not.toBeInTheDocument();
    expect(fetcher).toHaveBeenCalledTimes(1); // no polling while the stream is open

    act(() => source.emit("status", { status: "done", warming: false, error: null }));
    expect(await screen.findByTestId("score")).toHaveTextContent("78");
    expect(source.closed).toBe(true);
    expect(fetcher).toHaveBeenCalledTimes(2);
  });

  it("falls back to polling when the stream errors", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const replies = [running("parsing"), doneAnalysis];
    const fetcher = vi.fn<typeof fetch>(async () => Response.json(replies.shift() ?? doneAnalysis));
    render(<AnalysisView id={doneAnalysis.id} fetcher={fetcher} openEvents={openEvents} />);

    await waitFor(() => expect(FakeEvents.opened).toHaveLength(1));
    act(() => FakeEvents.opened[0].onerror?.(new Event("error")));
    expect(FakeEvents.opened[0].closed).toBe(true);
    await vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS);
    expect(await screen.findByTestId("score")).toHaveTextContent("78");
  });

  it("does not open a stream for a finished analysis", async () => {
    render(<AnalysisView id="x" fetcher={vi.fn<typeof fetch>(async () => Response.json(doneAnalysis))} openEvents={openEvents} />);
    expect(await screen.findByTestId("score")).toBeInTheDocument();
    expect(FakeEvents.opened).toHaveLength(0);
  });
});
