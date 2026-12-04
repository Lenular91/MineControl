import { expect, test } from "@playwright/test";

test("sidebar navigates between pages", async ({ page }) => {
  await page.goto("/");
  const nav = page.getByRole("navigation", { name: "Navigation principale" });

  await nav.getByRole("link", { name: "Serveurs" }).click();
  await expect(page).toHaveURL(/\/servers$/);
  await expect(page.getByRole("heading", { name: "Aucun serveur" })).toBeVisible();

  await nav.getByRole("link", { name: "Tableau de bord" }).click();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole("heading", { name: "Tableau de bord" })).toBeVisible();
});

test("client routes load directly (backend serves index.html)", async ({ page }) => {
  await page.goto("/servers");

  await expect(page.getByRole("heading", { name: "Serveurs", exact: true })).toBeVisible();
});

test("unknown pages show a not-found page with a way back", async ({ page }) => {
  await page.goto("/does-not-exist");

  await expect(page.getByRole("heading", { name: "Page introuvable" })).toBeVisible();
  await page.getByRole("link", { name: "Retour au tableau de bord" }).click();
  await expect(page.getByRole("heading", { name: "Tableau de bord" })).toBeVisible();
});

test("mobile layout has no horizontal overflow", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(page.getByText("Processeur")).toBeVisible();

  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(0);
  await expect(page.getByRole("link", { name: "Serveurs", exact: true })).toBeVisible();
});

test("the API rejects requests from a foreign web page", async ({ request }) => {
  const response = await request.get("/api/v1/health", {
    headers: { Origin: "http://evil.example" },
  });

  expect(response.status()).toBe(403);
  expect(((await response.json()) as { error: { code: string } }).error.code).toBe(
    "origin_not_allowed",
  );
});
