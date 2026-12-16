// Starts a throwaway API + worker for the e2e suite: fresh SQLite file, LLM_BACKEND=fake (no model).
import { spawn, spawnSync } from "node:child_process";
import { mkdirSync, rmSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const apiDir = resolve(here, "..", "..", "api");
const work = resolve(here, ".run");
const python = join(apiDir, ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");

rmSync(work, { recursive: true, force: true });
mkdirSync(join(work, "uploads"), { recursive: true });

const env = {
  ...process.env,
  LLM_BACKEND: "fake",
  DATABASE_URL: `sqlite:///${join(work, "e2e.db").replaceAll("\\", "/")}`,
  UPLOAD_DIR: join(work, "uploads"),
  WEB_ORIGIN: "http://localhost:3100",
  RATE_LIMIT_PER_HOUR: "1000",
  WORKER_POLL_SECONDS: "0.2",
  PYTHONUNBUFFERED: "1",
};

const migrate = spawnSync(python, ["-m", "alembic", "upgrade", "head"], { cwd: apiDir, env, stdio: "inherit" });
if (migrate.status !== 0) process.exit(migrate.status ?? 1);

const children = [
  spawn(python, ["-m", "uvicorn", "app.main:app", "--port", "8100"], { cwd: apiDir, env, stdio: "inherit" }),
  spawn(python, ["-m", "app.worker"], { cwd: apiDir, env, stdio: "inherit" }),
];
const stop = () => {
  for (const child of children) child.kill();
  process.exit(0);
};
process.on("SIGINT", stop);
process.on("SIGTERM", stop);
for (const child of children) child.on("exit", (code) => code && stop());
