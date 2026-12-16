/**
 * Analyses started in this browser, kept for the history list (M6). The delete token is the only
 * proof of ownership, so it lives here and nowhere else. Storage can be unavailable (private
 * mode, quota, disabled cookies): every access is wrapped and failure is never fatal.
 */
export type HistoryEntry = { id: string; deleteToken: string; createdAt: string };

export const HISTORY_KEY = "jobfit.analyses";
const MAX_ENTRIES = 50;

function isEntry(value: unknown): value is HistoryEntry {
  const v = value as Record<string, unknown> | null;
  return (
    typeof v === "object" &&
    v !== null &&
    typeof v.id === "string" &&
    typeof v.deleteToken === "string" &&
    typeof v.createdAt === "string"
  );
}

function storage(): Storage | null {
  try {
    return typeof window === "undefined" ? null : window.localStorage;
  } catch {
    return null;
  }
}

export function readHistory(): HistoryEntry[] {
  try {
    const raw = storage()?.getItem(HISTORY_KEY);
    if (!raw) return [];
    const parsed: unknown = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed.filter(isEntry) : [];
  } catch {
    return [];
  }
}

/** Returns false when the entry could not be stored (the analysis still works). */
export function rememberAnalysis(entry: HistoryEntry): boolean {
  try {
    const store = storage();
    if (!store) return false;
    const rest = readHistory().filter((item) => item.id !== entry.id);
    store.setItem(HISTORY_KEY, JSON.stringify([entry, ...rest].slice(0, MAX_ENTRIES)));
    return true;
  } catch {
    return false;
  }
}

export function forgetAnalysis(id: string): void {
  try {
    storage()?.setItem(HISTORY_KEY, JSON.stringify(readHistory().filter((item) => item.id !== id)));
  } catch {
    // Storage unavailable: nothing to forget.
  }
}
