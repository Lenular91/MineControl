import { expect, test } from "@playwright/test";

// The tests run the production build: the design reference must not be in it.
test("the design reference is left out of the installed application", async ({ page }) => {
  await page.goto("/design");

  await expect(page.getByRole("heading", { name: "Page introuvable" })).toBeVisible();
});
