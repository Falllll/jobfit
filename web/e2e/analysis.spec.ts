import { readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test } from "@playwright/test";
import { expectAccessible, watchForErrors } from "./helpers";

const API = "http://127.0.0.1:8100";
const CV = join(__dirname, "fixtures", "fictional_cv.pdf");
// Fictional posting, same as the API tests' SAMPLE_JD.
const JD = readFileSync(join(__dirname, "fixtures", "sample_jd.txt"), "utf-8");

test("upload -> progress -> report -> history -> delete", async ({ page, request }, testInfo) => {
  const noErrors = watchForErrors(page);

  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Does your CV fit this job?" })).toBeVisible();
  const submit = page.getByRole("button", { name: "Check the fit" });
  await expect(submit).toBeDisabled(); // nothing chosen yet
  await expectAccessible(page, testInfo, "upload");

  await page.getByLabel("Your CV").setInputFiles(CV);
  await page.getByLabel("Job description").fill(JD);
  await expect(submit).toBeEnabled({ timeout: 15_000 }); // inputs valid and health says ready
  await submit.click();

  await expect(page).toHaveURL(/\/analyses\/[0-9a-f-]{36}$/);
  const id = page.url().split("/").pop()!;

  // Progress, then the report (LLM_BACKEND=fake: deterministic extraction, template prose).
  await expect(page.getByTestId("score")).toHaveText(/^\d{1,3}$/, { timeout: 30_000 });
  await expect(page.getByRole("heading", { name: "Requirements" })).toBeVisible();
  await expect(page.getByTitle(/Line \d+ of your CV/).first()).toBeVisible();
  await expect(page.getByText("Kubernetes").first()).toBeVisible();
  await expectAccessible(page, testInfo, "report");

  // History lists it; delete needs a confirm step and removes it on the server.
  await page.getByRole("link", { name: "History" }).click();
  const list = page.getByRole("list", { name: "Your analyses" });
  await expect(list.getByRole("listitem")).toHaveCount(1);
  await expect(list.getByRole("link")).toBeVisible();
  await expect(list.getByText(/^\d{1,3}$/)).toBeVisible(); // its score
  await expectAccessible(page, testInfo, "history");

  await list.getByRole("button", { name: /^Delete / }).click();
  await list.getByRole("button", { name: "Delete for good" }).click();
  await expect(page.getByText("No analyses in this browser yet.")).toBeVisible();
  expect((await request.get(`${API}/api/analyses/${id}`)).status()).toBe(404);

  noErrors();
});

test("a wrong delete token is refused", async ({ request }) => {
  const created = await request.post(`${API}/api/analyses`, {
    multipart: {
      cv: { name: "cv.pdf", mimeType: "application/pdf", buffer: readFileSync(CV) },
      jd: JD,
    },
  });
  expect(created.status()).toBe(202);
  const { id } = await created.json();
  const refused = await request.delete(`${API}/api/analyses/${id}`, { headers: { "X-Delete-Token": "not-it" } });
  expect(refused.status()).toBe(403);
  expect((await request.get(`${API}/api/analyses/${id}`)).status()).toBe(200);
});

test("the progress page streams status over SSE", async ({ request }) => {
  const created = await request.post(`${API}/api/analyses`, {
    multipart: { cv: { name: "cv.pdf", mimeType: "application/pdf", buffer: readFileSync(CV) }, jd: JD },
  });
  const { id } = await created.json();
  const events = await request.get(`${API}/api/analyses/${id}/events`, { timeout: 30_000 });
  expect(events.headers()["content-type"]).toContain("text/event-stream");
  const body = await events.text();
  expect(body).toContain('"status": "done"');
});
