import type {
  Analysis,
  AnalysisResult,
  ComponentName,
  Experience,
  RequirementRow,
  ScoreComponent,
  Suggestion,
} from "@/lib/api";

const COMPONENT_LABELS: Record<ComponentName, string> = {
  must: "Must-haves",
  nice: "Nice-to-haves",
  years: "Experience years",
  semantic: "Semantic similarity",
};
const ORDER: ComponentName[] = ["must", "nice", "years", "semantic"];

/** A CV line id set like a printed line number in the margin. Every claim on the report points at one. */
export function LineRef({ id }: { id: string }) {
  return (
    <span
      className="inline-flex h-5 min-w-8 items-center justify-center rounded-sm bg-margin px-1.5 font-mono text-[11px] font-medium tabular-nums text-ink-soft"
      title={`Line ${id.slice(1)} of your CV`}
    >
      {id}
    </span>
  );
}

function percent(value: number | null): string {
  return value === null ? "–" : `${Math.round(value * 100)}%`;
}

function componentDetail(name: ComponentName, c: ScoreComponent): string {
  if (!c.available) return c.note ?? "Not available.";
  if (name === "years") {
    return c.requiredYears ? `${c.foundYears} of ${c.requiredYears} years found` : "No minimum asked for";
  }
  if (name === "semantic") {
    return c.rawCosine !== undefined ? `Whole JD vs whole CV, cosine ${c.rawCosine.toFixed(2)}` : "Whole JD vs whole CV";
  }
  return `${c.matched ?? 0} of ${c.total ?? 0} matched`;
}

/** The score as a ledger: each part takes its nominal share; the fill is how much of it was earned. */
export function ScoreBreakdown({ result }: { result: AnalysisResult }) {
  const { components, availableWeight } = result.breakdown;
  return (
    <section aria-labelledby="breakdown-title" className="flex flex-col gap-4">
      <h2 id="breakdown-title" className="sr-only">
        Score breakdown
      </h2>
      <div className="flex h-3 w-full gap-0.5 overflow-hidden rounded-sm" aria-hidden="true">
        {ORDER.map((name) => {
          const c = components[name];
          return (
            <div
              key={name}
              className={`relative h-full ${c.available ? "bg-margin" : "hatch bg-field"}`}
              style={{ width: `${c.weight}%` }}
            >
              {c.available && c.value !== null ? (
                <div className="absolute inset-y-0 left-0 bg-ink" style={{ width: `${c.value * 100}%` }} />
              ) : null}
            </div>
          );
        })}
      </div>
      <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-2">
        {ORDER.map((name) => {
          const c = components[name];
          return (
            <div key={name} data-testid={`component-${name}`} className="flex flex-col gap-0.5">
              <dt className="flex items-baseline justify-between gap-3 text-[13px]">
                <span className={c.available ? "font-medium text-ink" : "font-medium text-pencil"}>
                  {COMPONENT_LABELS[name]}
                </span>
                <span className="font-mono text-xs tabular-nums text-pencil">
                  {c.available ? `${percent(c.value)} × ${c.effectiveWeight.toFixed(1)}` : "not available yet"}
                </span>
              </dt>
              <dd className="text-xs text-pencil">
                {componentDetail(name, c)}
                {c.available ? (
                  <span className="text-faint"> · {c.points.toFixed(1)} pts</span>
                ) : (
                  <span className="text-faint"> · weight {c.weight}, not counted</span>
                )}
              </dd>
            </div>
          );
        })}
      </dl>
      {availableWeight < 100 ? (
        <p className="text-xs text-pencil">
          Weights are 50 / 15 / 20 / 15. Only {availableWeight} of 100 could be measured, so those parts are scaled
          up to fill the score.
        </p>
      ) : null}
    </section>
  );
}

const STATUS_STYLE: Record<RequirementRow["status"], string> = {
  matched: "bg-marker-wash text-marker",
  partial: "bg-amber-wash text-amber",
  missing: "bg-redpen-wash text-redpen",
};

export function RequirementsTable({ rows }: { rows: RequirementRow[] }) {
  if (rows.length === 0) {
    return <p className="text-sm text-pencil">No requirements could be read from this job description.</p>;
  }
  const sorted = [...rows].sort((a, b) => (a.kind === b.kind ? 0 : a.kind === "must" ? -1 : 1));
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[40rem] border-collapse text-left text-sm">
        <thead>
          <tr className="text-[11px] font-medium uppercase tracking-wide text-pencil">
            <th scope="col" className="py-2 pr-4 font-medium">
              Requirement
            </th>
            <th scope="col" className="py-2 pr-4 font-medium">
              Kind
            </th>
            <th scope="col" className="py-2 pr-4 font-medium">
              Status
            </th>
            <th scope="col" className="py-2 font-medium">
              Where your CV shows it
            </th>
          </tr>
        </thead>
        <tbody>
          {sorted.map((row, index) => (
            <tr key={`${row.text}-${index}`} className="border-t border-rule-soft align-top">
              <td className="py-3 pr-4 font-medium text-ink">{row.text}</td>
              <td className="py-3 pr-4 text-xs text-ink-soft">{row.kind === "must" ? "Must" : "Nice"}</td>
              <td className="py-3 pr-4">
                <span className={`inline-block rounded-sm px-1.5 py-0.5 text-xs font-medium ${STATUS_STYLE[row.status]}`}>
                  {row.status}
                </span>
                {row.matchMethod === "semantic" && row.similarity != null ? (
                  <span className="mt-1 block font-mono text-[11px] tabular-nums text-pencil" title="Matched by meaning (embedding similarity), not by an exact skill name">
                    by meaning · {row.similarity.toFixed(2)}
                  </span>
                ) : null}
              </td>
              <td className="py-3">
                {row.evidence.length > 0 ? (
                  <ul className="flex flex-col gap-1.5">
                    {row.evidence.map((evidence) => (
                      <li key={evidence.lineId} className="flex items-start gap-2">
                        <LineRef id={evidence.lineId} />
                        <span className="text-[13px] leading-5 text-ink-soft">{evidence.text}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <span className="text-[13px] text-faint">Not found in your CV</span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function formatMonth(iso: string): string {
  const [year, month] = iso.split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, 1)).toLocaleDateString("en-US", {
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
}

export function ExperienceCheck({ experience }: { experience: Experience }) {
  const { requiredYears, foundYears, meetsRequirement, entries } = experience;
  return (
    <div className="flex flex-col gap-4">
      <p className="flex items-baseline gap-3">
        <span className="text-2xl font-semibold tabular-nums tracking-tight text-ink">{foundYears}</span>
        <span className="text-sm text-ink-soft">
          years found
          {requiredYears ? (
            <>
              {" "}
              · {requiredYears} asked for ·{" "}
              <span className={meetsRequirement ? "text-marker" : "text-redpen"}>
                {meetsRequirement ? "meets it" : "below it"}
              </span>
            </>
          ) : (
            " · no minimum asked for"
          )}
        </span>
      </p>
      {entries.length > 0 ? (
        <ul className="flex flex-col gap-2">
          {entries.map((entry) => (
            <li key={`${entry.lineId}-${entry.start}`} className="flex items-start gap-2 text-[13px]">
              <LineRef id={entry.lineId} />
              <span className="flex flex-col">
                <span className="text-ink-soft">{entry.text}</span>
                <span className="font-mono text-xs tabular-nums text-pencil">
                  {formatMonth(entry.start)} – {entry.present ? "present" : formatMonth(entry.end)} · {entry.years} y
                </span>
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-pencil">No dated jobs were found in an experience section.</p>
      )}
      <p className="text-xs text-pencil">Overlapping jobs are counted once.</p>
    </div>
  );
}

export function Suggestions({ items }: { items: Suggestion[] }) {
  if (items.length === 0) return <p className="text-sm text-pencil">Nothing to suggest.</p>;
  return (
    <ul className="flex flex-col gap-3">
      {items.map((item, index) => (
        <li key={index} className="grid grid-cols-[5.5rem_1fr] items-baseline gap-3">
          <span
            className={`text-[11px] font-medium uppercase tracking-wide ${
              item.type === "highlight" ? "text-marker" : "text-redpen"
            }`}
          >
            {item.type === "highlight" ? "Highlight" : "Missing"}
          </span>
          <span className="flex flex-col gap-1.5">
            <span className="text-sm leading-6 text-ink">{item.text}</span>
            {item.lineIds.length > 0 ? (
              <span className="flex flex-wrap gap-1">
                {item.lineIds.map((id) => (
                  <LineRef key={id} id={id} />
                ))}
              </span>
            ) : null}
          </span>
        </li>
      ))}
    </ul>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="flex flex-col gap-4 border-t border-rule pt-6">
      <h2 className="text-[13px] font-semibold uppercase tracking-wide text-ink-soft">{title}</h2>
      {children}
    </section>
  );
}

export function Report({ analysis, result }: { analysis: Analysis; result: AnalysisResult }) {
  const method = result.extraction.method;
  return (
    <article className="flex flex-col gap-10">
      <header className="flex flex-col gap-1">
        <p className="text-[13px] text-pencil">
          <span className="break-all">{analysis.cvFilename}</span>
          {analysis.modelName ? <span> · {analysis.modelName}</span> : null}
        </p>
        <h1 className="text-2xl font-semibold tracking-tight text-ink">{analysis.jobTitle ?? "Fit report"}</h1>
      </header>

      <section aria-labelledby="score-title" className="grid gap-8 md:grid-cols-[12rem_1fr] md:items-start">
        <div className="flex flex-col">
          <h2 id="score-title" className="text-[11px] font-medium uppercase tracking-wide text-pencil">
            Fit score
          </h2>
          <p className="flex items-baseline gap-1">
            <span data-testid="score" className="text-7xl font-semibold tabular-nums tracking-[-0.04em] text-ink">
              {result.score}
            </span>
            <span className="text-lg text-faint">/100</span>
          </p>
          <p className="text-xs text-pencil">Computed in code from the parts on the right. The model never sets it.</p>
        </div>
        <ScoreBreakdown result={result} />
      </section>

      <p className="max-w-3xl text-[15px] leading-7 text-ink-soft">{result.summary}</p>

      {result.warnings.length > 0 ? (
        <div role="note" className="flex flex-col gap-1 rounded-md bg-amber-wash px-4 py-3 text-sm text-amber">
          {result.warnings.map((warning) => (
            <p key={warning.code}>{warning.message}</p>
          ))}
        </div>
      ) : null}

      <Section title="Requirements">
        <RequirementsTable rows={result.requirements} />
        {method ? (
          <p className="text-xs text-pencil">
            {method === "llm"
              ? "Requirements read by the local model; skills normalised by the taxonomy."
              : result.extraction.fallbackReason
                ? "The local model's answer could not be used, so requirements were found by the skills taxonomy instead."
                : "Requirements found by the skills taxonomy (no model)."}
          </p>
        ) : null}
      </Section>

      <div className="grid gap-10 md:grid-cols-2">
        <Section title="Experience check">
          <ExperienceCheck experience={result.experience} />
        </Section>
        <Section title="Suggestions">
          <Suggestions items={result.suggestions} />
          {result.guardrailDrops > 0 ? (
            <p className="mt-4 text-xs text-pencil" data-testid="guardrail-drops">
              {result.guardrailDrops === 1
                ? "1 suggestion from the model was removed: it named a skill without a CV line that shows it."
                : `${result.guardrailDrops} suggestions from the model were removed: they named skills without a CV line that shows them.`}
            </p>
          ) : null}
        </Section>
      </div>
    </article>
  );
}
