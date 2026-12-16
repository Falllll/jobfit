import { afterEach, describe, expect, it, vi } from "vitest";
import { HISTORY_KEY, readHistory, rememberAnalysis } from "./history";

afterEach(() => {
  vi.restoreAllMocks();
  window.localStorage.clear();
});

describe("history", () => {
  it("stores newest first without duplicates", () => {
    rememberAnalysis({ id: "a", deleteToken: "t1", createdAt: "2026-12-16T00:00:00Z" });
    rememberAnalysis({ id: "b", deleteToken: "t2", createdAt: "2026-12-16T00:01:00Z" });
    rememberAnalysis({ id: "a", deleteToken: "t1", createdAt: "2026-12-16T00:02:00Z" });
    expect(readHistory().map((entry) => entry.id)).toEqual(["a", "b"]);
  });

  it("ignores corrupt storage", () => {
    window.localStorage.setItem(HISTORY_KEY, "{not json");
    expect(readHistory()).toEqual([]);
    window.localStorage.setItem(HISTORY_KEY, JSON.stringify([{ id: 1 }, { id: "x", deleteToken: "t", createdAt: "c" }]));
    expect(readHistory()).toEqual([{ id: "x", deleteToken: "t", createdAt: "c" }]);
  });

  it("survives storage that throws", () => {
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new DOMException("quota", "QuotaExceededError");
    });
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new DOMException("denied", "SecurityError");
    });
    expect(rememberAnalysis({ id: "a", deleteToken: "t", createdAt: "c" })).toBe(false);
    expect(readHistory()).toEqual([]);
  });
});
