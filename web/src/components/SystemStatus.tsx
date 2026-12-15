"use client";

import { useEffect, useState } from "react";
import { fetchHealth, readiness, type Health, type Readiness } from "@/lib/api";

const MESSAGES: Record<Readiness, string> = {
  ready: "Local model ready",
  "ollama-down": "Ollama is not running",
  "model-missing": "A model is not pulled",
  "database-down": "Database unreachable",
};

export function SystemStatus() {
  const [health, setHealth] = useState<Health | null>(null);
  const [offline, setOffline] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetchHealth()
      .then((loaded) => {
        if (!cancelled) setHealth(loaded);
      })
      .catch(() => {
        if (!cancelled) setOffline(true);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (offline) {
    return <p role="status" className="text-sm text-red-700">API is not reachable.</p>;
  }

  if (!health) {
    return <p role="status" className="text-sm text-stone-500">Checking the local model…</p>;
  }

  const state = readiness(health);

  return (
    <dl role="status" className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-1 text-sm">
      <dt className="text-stone-500">Status</dt>
      <dd className={state === "ready" ? "text-emerald-700" : "text-amber-700"}>{MESSAGES[state]}</dd>
      <dt className="text-stone-500">Chat model</dt>
      <dd className="font-mono">{health.model}</dd>
      <dt className="text-stone-500">Embeddings</dt>
      <dd className="font-mono">{health.embeddingModel}</dd>
    </dl>
  );
}
