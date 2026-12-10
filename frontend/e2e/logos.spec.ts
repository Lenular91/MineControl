import { expect, test } from "@playwright/test";

// The logos (ADR 0036): MineControl's, and each server software's.

test("the menu shows the MineControl logo", async ({ page }) => {
  await page.goto("/");

  await expect(page.locator('[data-logo="minecontrol"]').first()).toBeVisible();
});

test("the favicon is the MineControl logo", async ({ request }) => {
  const response = await request.get("/favicon.svg");

  expect(response.ok()).toBe(true);
  expect(await response.text()).toContain("27.5 9.4v13.2");
});
