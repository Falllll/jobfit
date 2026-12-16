import { Suspense } from "react";
import { AnalysisFromUrl } from "@/components/AnalysisView";

export default function AnalysisPage() {
  return (
    <main className="mx-auto w-full max-w-5xl flex-1 px-6 py-12">
      {/* The id is only known at request time; with cacheComponents, useParams must sit inside Suspense. */}
      <Suspense fallback={<p className="text-sm text-pencil">Loading…</p>}>
        <AnalysisFromUrl />
      </Suspense>
    </main>
  );
}
