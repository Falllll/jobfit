import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, type TestInfo } from "@playwright/test";

/** Fail the test on console errors and on any 5xx response. */
export function watchForErrors(page: Page) {
  const problems: string[] = [];
  page.on("console", (message) => {
    if (message.type() === "error") problems.push(`console: ${message.text()}`);
  });
  page.on("pageerror", (error) => problems.push(`page error: ${error.message}`));
  page.on("response", (response) => {
    if (response.status() >= 500) problems.push(`${response.status()} ${response.url()}`);
  });
  return () => expect(problems, problems.join("\n")).toEqual([]);
}

/** axe scan of the current screen: no serious or critical violations. */
export async function expectAccessible(page: Page, testInfo: TestInfo, screen: string) {
  const results = await new AxeBuilder({ page }).analyze();
  const bad = results.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  const { writeFileSync } = await import("node:fs");
  writeFileSync(testInfo.outputPath(`axe-${screen}.json`), JSON.stringify(bad, null, 1));
  await testInfo.attach(`axe-${screen}.json`, { body: JSON.stringify(results.violations, null, 1), contentType: "application/json" });
  expect(bad.map((v) => `${v.id}: ${v.help} (${v.nodes.length})`), `axe on ${screen}`).toEqual([]);
}
