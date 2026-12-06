import { expect, test, type Page } from "@playwright/test";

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
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/");
  await expect(page.getByText("Processeur")).toBeVisible();

  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(0);
});

test("on a phone, the navigation is a drawer with its labels", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/");
  await expect(page.getByRole("navigation", { name: "Navigation principale" })).toHaveCount(0);

  await page.getByRole("button", { name: "Ouvrir le menu" }).click();
  const menu = page.getByRole("dialog", { name: "Menu" });
  for (const label of ["Tableau de bord", "Serveurs", "Versions", "Java"]) {
    await expect(menu.getByRole("link", { name: label, exact: true })).toBeVisible();
  }
  await menu.getByRole("link", { name: "Serveurs", exact: true }).click();
  await expect(page).toHaveURL(/\/servers$/);
  await expect(menu).toHaveCount(0); // closed once a page is chosen

  await page.getByRole("button", { name: "Ouvrir le menu" }).click();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog", { name: "Menu" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Ouvrir le menu" })).toBeFocused();
});

test("the keyboard reaches the content first, past the menu", async ({ page }) => {
  await page.goto("/servers");
  await expect(page.getByRole("heading", { name: "Serveurs", exact: true })).toBeVisible();

  await page.keyboard.press("Tab");
  const skip = page.getByRole("link", { name: "Aller au contenu" });
  await expect(skip).toBeFocused();
  await expect(skip).toBeVisible(); // hidden until reached
  await page.keyboard.press("Enter");
  await expect(page.locator("main")).toBeFocused();

  await page.keyboard.press("Tab"); // the next stop is in the page, not in the menu
  const inMain = await page.evaluate(() => document.querySelector("main")?.contains(document.activeElement));
  expect(inMain).toBe(true);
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

function moving(page: Page) {
  return page.evaluate(
    () =>
      document.getAnimations().filter((animation) => {
        const timing = animation.effect?.getComputedTiming();
        return timing?.iterations === Infinity || Number(timing?.duration ?? 0) > 1;
      }).length,
  );
}

test("nothing moves when the system asks for less motion", async ({ page }) => {
  await page.route("**/api/v1/system", () => undefined); // never answers: the skeletons stay
  await page.goto("/");
  await expect(page.locator("[data-slot=skeleton]").first()).toBeVisible();
  expect(await moving(page)).toBeGreaterThan(0); // they pulse by default

  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.reload();
  await expect(page.locator("[data-slot=skeleton]").first()).toBeVisible();
  expect(await moving(page)).toBe(0);
});
