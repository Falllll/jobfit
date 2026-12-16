"use client";

import { useRouter } from "next/navigation";
import { useId, useState, type FormEvent } from "react";
import { ApiError, LIMITS, createAnalysis } from "@/lib/api";
import { rememberAnalysis } from "@/lib/history";

const numberFormat = new Intl.NumberFormat("en-US");

export function formatBytes(bytes: number): string {
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  return `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

/** Client-side mirror of the API's checks; the API still enforces all of them. */
export function fileProblem(file: File | null): string | null {
  if (!file) return null;
  const looksPdf = file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf");
  if (!looksPdf) return "Choose a PDF file.";
  if (file.size > LIMITS.maxPdfBytes) return `This PDF is ${formatBytes(file.size)}; the limit is 5 MB.`;
  return null;
}

export function jdProblem(length: number): string | null {
  if (length === 0) return null;
  if (length < LIMITS.jdMinChars) return `${LIMITS.jdMinChars - length} more characters needed.`;
  if (length > LIMITS.jdMaxChars) return `${numberFormat.format(length - LIMITS.jdMaxChars)} characters over the limit.`;
  return null;
}

export function UploadForm() {
  const router = useRouter();
  const fileId = useId();
  const jdId = useId();
  const [file, setFile] = useState<File | null>(null);
  const [jd, setJd] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const jdLength = jd.trim().length;
  const fileIssue = fileProblem(file);
  const jdIssue = jdProblem(jdLength);
  const ready = file !== null && !fileIssue && jdLength >= LIMITS.jdMinChars && !jdIssue && !submitting;

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!ready || !file) return;
    setSubmitting(true);
    setError(null);
    try {
      const created = await createAnalysis(file, jd);
      rememberAnalysis({ ...created, createdAt: new Date().toISOString() });
      router.push(`/analyses/${created.id}`);
    } catch (caught) {
      setError(
        caught instanceof ApiError ? caught.message : "The API is not reachable. Is it running on this machine?",
      );
      setSubmitting(false);
    }
  }

  const counterTone = jdIssue && jdLength > LIMITS.jdMaxChars ? "text-redpen" : jdIssue ? "text-amber" : "text-pencil";

  return (
    <form onSubmit={onSubmit} noValidate className="grid gap-6 md:grid-cols-[17rem_1fr]">
      {/* The CV: a narrow slot, like the sheet you lay beside the posting */}
      <div className="flex flex-col gap-2">
        <span className="text-[13px] font-medium text-ink-soft" id={`${fileId}-label`}>
          Your CV
        </span>
        <label
          htmlFor={fileId}
          className="group flex min-h-44 cursor-pointer flex-col justify-between rounded-lg bg-sheet p-4 shadow-[0_0_0_1px_var(--color-rule),0_1px_2px_rgba(28,25,23,0.05)] transition-shadow duration-150 hover:shadow-[0_0_0_1px_var(--color-rule-strong),0_2px_6px_rgba(28,25,23,0.06)] focus-within:shadow-[0_0_0_2px_var(--color-ink)]"
        >
          <input
            id={fileId}
            type="file"
            accept="application/pdf,.pdf"
            aria-labelledby={`${fileId}-label`}
            aria-describedby={`${fileId}-hint`}
            className="sr-only"
            onChange={(event) => {
              setFile(event.target.files?.[0] ?? null);
              setError(null);
            }}
          />
          {file ? (
            <span className="flex flex-col gap-1">
              <span className="break-all text-sm font-medium text-ink">{file.name}</span>
              <span className="font-mono text-xs tabular-nums text-pencil">{formatBytes(file.size)}</span>
            </span>
          ) : (
            <span className="flex flex-col gap-1">
              <span className="text-sm font-medium text-ink">Choose a PDF</span>
              <span className="text-xs text-pencil">Text-based, not a scan</span>
            </span>
          )}
          <span className="text-xs font-medium text-ink-soft underline decoration-rule-strong underline-offset-4 group-hover:decoration-ink">
            {file ? "Choose another file" : "Browse files"}
          </span>
        </label>
        <p id={`${fileId}-hint`} className={`text-xs ${fileIssue ? "text-redpen" : "text-pencil"}`}>
          {fileIssue ?? "PDF up to 5 MB. Deleted as soon as it has been read."}
        </p>
      </div>

      {/* The job description: the main field */}
      <div className="flex flex-col gap-2">
        <div className="flex items-baseline justify-between gap-4">
          <label htmlFor={jdId} className="text-[13px] font-medium text-ink-soft">
            Job description
          </label>
          <span
            className={`font-mono text-xs tabular-nums ${counterTone}`}
            aria-live="polite"
            data-testid="jd-counter"
          >
            {numberFormat.format(jdLength)} / {numberFormat.format(LIMITS.jdMaxChars)}
          </span>
        </div>
        <textarea
          id={jdId}
          value={jd}
          onChange={(event) => {
            setJd(event.target.value);
            setError(null);
          }}
          rows={14}
          placeholder="Paste the whole posting: title, responsibilities, requirements, nice-to-haves."
          aria-describedby={`${jdId}-hint`}
          aria-invalid={jdIssue !== null}
          className="min-h-72 w-full resize-y rounded-lg bg-field px-4 py-3 text-sm leading-6 text-ink shadow-[inset_0_0_0_1px_var(--color-rule)] outline-none placeholder:text-faint focus:shadow-[inset_0_0_0_2px_var(--color-ink)]"
        />
        <p id={`${jdId}-hint`} className={`text-xs ${jdIssue ? counterTone : "text-pencil"}`}>
          {jdIssue ??
            `${numberFormat.format(LIMITS.jdMinChars)} to ${numberFormat.format(LIMITS.jdMaxChars)} characters. English only for now.`}
        </p>
      </div>

      <div className="flex flex-col-reverse items-start gap-3 md:col-span-2 md:flex-row md:items-center md:justify-between">
        <p className="text-xs text-pencil">
          {LIMITS.analysesPerHour} analyses per hour. The model runs on this machine; nothing leaves it.
        </p>
        <button
          type="submit"
          disabled={!ready}
          className="h-10 rounded-md bg-ink px-5 text-sm font-medium text-paper transition-[transform,opacity] duration-150 ease-[cubic-bezier(0.23,1,0.32,1)] hover:bg-ink-soft active:scale-[0.97] disabled:cursor-not-allowed disabled:opacity-35 disabled:active:scale-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink"
        >
          {submitting ? "Uploading…" : "Check the fit"}
        </button>
      </div>

      {error ? (
        <p role="alert" className="rounded-md bg-redpen-wash px-4 py-3 text-sm text-redpen md:col-span-2">
          {error}
        </p>
      ) : null}
    </form>
  );
}
