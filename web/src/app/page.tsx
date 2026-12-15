import { SystemStatus } from "@/components/SystemStatus";

export default function Home() {
  return (
    <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col gap-10 px-6 py-20">
      <header className="flex flex-col gap-3">
        <h1 className="text-3xl font-semibold tracking-tight">JobFit</h1>
        <p className="text-stone-600">
          Compare your CV with a job description and get an honest fit report, computed on a model running on this
          machine.
        </p>
      </header>
      <section aria-label="System status" className="rounded-lg border border-stone-200 p-5">
        <SystemStatus />
      </section>
    </main>
  );
}
