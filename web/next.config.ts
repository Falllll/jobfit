import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  /* config options here */
  // No AI-written docs in the repo: stop `next dev` from writing AGENTS.md (it removes it instead).
  agentRules: false,
  experimental: { agentUpgrade: false },
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
