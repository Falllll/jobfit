import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { HISTORY_KEY, readHistory } from "@/lib/history";
import { doneAnalysis } from "@/test/sample";
import { History } from "./History";

const entry = (id: string) => ({ id, deleteToken: `token-${id}`, createdAt: "2026-12-16T08:00:00Z" });

beforeEach(() => {
  window.localStorage.clear();
});

describe("History", () => {
  it("says when there is nothing yet", async () => {
    render(<History fetcher={vi.fn<typeof fetch>()} />);
    expect(await screen.findByText("No analyses in this browser yet.")).toBeInTheDocument();
  });

  it("lists analyses with their score and deletes one with its token after a confirm step", async () => {
    window.localStorage.setItem(HISTORY_KEY, JSON.stringify([entry("a1"), entry("gone1")]));
    const fetcher = vi.fn<typeof fetch>(async (input, init) => {
      const url = String(input);
      if (init?.method === "DELETE") return new Response(null, { status: 204 });
      if (url.includes("gone1")) return Response.json({ detail: "Analysis not found." }, { status: 404 });
      return Response.json({ ...doneAnalysis, id: "a1" });
    });
    render(<History fetcher={fetcher} />);

    const list = await screen.findByRole("list", { name: "Your analyses" });
    await waitFor(() => expect(within(list).getByText(doneAnalysis.jobTitle!)).toBeInTheDocument());
    expect(within(list).getByText("78")).toBeInTheDocument();
    expect(within(list).getByText("No longer on the server.")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: `Delete ${doneAnalysis.jobTitle}` }));
    expect(fetcher).not.toHaveBeenCalledWith(expect.anything(), expect.objectContaining({ method: "DELETE" }));
    fireEvent.click(screen.getByRole("button", { name: "Delete for good" }));

    await waitFor(() => expect(screen.queryByText(doneAnalysis.jobTitle!)).not.toBeInTheDocument());
    const call = fetcher.mock.calls.find(([, init]) => init?.method === "DELETE");
    expect(String(call?.[0])).toContain("/api/analyses/a1");
    expect(call?.[1]?.headers).toEqual({ "X-Delete-Token": "token-a1" });
    expect(readHistory().map((e) => e.id)).toEqual(["gone1"]);

    fireEvent.click(screen.getByRole("button", { name: "Remove from list" }));
    expect(readHistory()).toEqual([]);
  });

  it("keeps the entry when the delete fails", async () => {
    window.localStorage.setItem(HISTORY_KEY, JSON.stringify([entry("a1")]));
    const fetcher = vi.fn<typeof fetch>(async (_input, init) =>
      init?.method === "DELETE"
        ? Response.json({ detail: "This delete token does not match the analysis." }, { status: 403 })
        : Response.json({ ...doneAnalysis, id: "a1" }),
    );
    render(<History fetcher={fetcher} />);
    fireEvent.click(await screen.findByRole("button", { name: `Delete ${doneAnalysis.jobTitle}` }));
    fireEvent.click(screen.getByRole("button", { name: "Delete for good" }));
    expect(await screen.findByText("Could not delete.")).toBeInTheDocument();
    expect(readHistory()).toHaveLength(1);
  });

  it("can cancel the delete", async () => {
    window.localStorage.setItem(HISTORY_KEY, JSON.stringify([entry("a1")]));
    const fetcher = vi.fn<typeof fetch>(async () => Response.json({ ...doneAnalysis, id: "a1" }));
    render(<History fetcher={fetcher} />);
    fireEvent.click(await screen.findByRole("button", { name: `Delete ${doneAnalysis.jobTitle}` }));
    fireEvent.click(screen.getByRole("button", { name: "Keep" }));
    expect(screen.getByRole("button", { name: `Delete ${doneAnalysis.jobTitle}` })).toBeInTheDocument();
    expect(fetcher).toHaveBeenCalledTimes(1);
  });
});
