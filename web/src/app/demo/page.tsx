import type { Metadata } from "next";
import { Demo } from "@/components/Demo";

export const metadata: Metadata = { title: "Demo · JobFit" };

export default function DemoPage() {
  return (
    <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col gap-6 px-6 py-12">
      <Demo />
    </main>
  );
}
