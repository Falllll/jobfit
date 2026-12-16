import { SystemStatus } from "@/components/SystemStatus";
import { UploadForm } from "@/components/UploadForm";

export default function Home() {
  return (
    <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col gap-10 px-6 py-12">
      <header className="flex max-w-2xl flex-col gap-2">
        <h1 className="text-3xl font-semibold tracking-[-0.02em] text-ink">Does your CV fit this job?</h1>
        <p className="text-[15px] leading-7 text-ink-soft">
          An honest fit report: every requirement is checked against a numbered line of your CV, and nothing is
          claimed that the CV does not show.
        </p>
      </header>
      <UploadForm />
      <section aria-label="System status" className="border-t border-rule pt-6">
        <SystemStatus />
      </section>
    </main>
  );
}
