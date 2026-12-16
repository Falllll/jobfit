import { expect, test } from "@playwright/test";
import { expectAccessible, watchForErrors } from "./helpers";

test("demo mode shows three precomputed reports", async ({ page }, testInfo) => {
  const noErrors = watchForErrors(page);
  await page.goto("/");
  await page.getByRole("link", { name: "Demo" }).click();

  await expect(page.getByText(/Every person and company in them is invented/)).toBeVisible();
  const tabs = page.getByRole("tab");
  await expect(tabs).toHaveCount(3);
  await expect(tabs.first()).toHaveAttribute("aria-selected", "true");
  const first = await page.getByTestId("score").textContent();

  await tabs.nth(2).click();
  await expect(tabs.nth(2)).toHaveAttribute("aria-selected", "true");
  await expect(page.getByTestId("score")).not.toHaveText(first ?? "");
  await expect(page.getByRole("heading", { name: "Requirements" })).toBeVisible();
  await expectAccessible(page, testInfo, "demo");
  noErrors();
});
