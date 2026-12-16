import type { Metadata } from "next";
import { History } from "@/components/History";

export const metadata: Metadata = { title: "History · JobFit" };

export default function HistoryPage() {
  return (
    <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-6 px-6 py-12">
      <header className="flex flex-col gap-1">
        <h1 className="text-2xl font-semibold tracking-tight text-ink">Your analyses</h1>
        <p className="text-sm text-pencil">
          Kept in this browser only. Deleting removes the report and the job description from the server.
        </p>
      </header>
      <History />
    </main>
  );
}
