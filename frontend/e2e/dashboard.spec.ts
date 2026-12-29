import { expect, test } from "@playwright/test";

// The page keeps polling: a relayed answer may still be on its way when a test ends.
test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: "ignoreErrors" });
});

interface SystemSnapshot {
  cpu: { logical_cores: number };
  os: { name: string; version: string };
  data_disk: { path: string } | null;
}

test("dashboard shows the real machine resources", async ({ page, request }) => {
  const system = (await (await request.get("/api/v1/system")).json()) as SystemSnapshot;

  await page.goto("/");

  await expect(page.getByRole("heading", { name: "Tableau de bord" })).toBeVisible();
  await expect(page.getByText(`${String(system.cpu.logical_cores)} cœurs logiques`)).toBeVisible();
  await expect(page.getByText(system.os.version, { exact: true })).toBeVisible();
  await expect(page.getByText("Opérationnel")).toBeVisible();
  await expect(page.getByText(/base révision \d{4}/)).toBeVisible();
  await expect(page.getByRole("status").filter({ hasText: "Backend connecté" })).toBeVisible();
  if (system.data_disk) {
    await expect(page.getByText(system.data_disk.path, { exact: false })).toBeVisible();
  }
});

test("usage chart fills in from live measurements", async ({ page }) => {
  await page.goto("/");

  await expect(page.getByText("Collecte des mesures…")).toBeVisible();
  // Two measurements, 3 s apart, are needed to draw a line.
  await expect(page.getByRole("img", { name: /Utilisation CPU et mémoire sur \d+ mesures/ })).toBeVisible({
    timeout: 15_000,
  });
  const curves = page.locator(".recharts-line-curve");
  await expect(curves).toHaveCount(2);
  await expect(curves.first()).toHaveCSS("stroke-dasharray", "none");
  await expect(curves.last()).toHaveAttribute("stroke-dasharray", "6 4");
});

test("system error shows an error state, then recovers on retry", async ({ page }) => {
  await page.route("**/api/v1/system", (route) =>
    route.fulfill({
      status: 500,
      contentType: "application/json",
      body: JSON.stringify({
        error: { code: "internal_error", message: "An unexpected error occurred.", details: [] },
      }),
    }),
  );
  await page.goto("/");

  const alert = page.getByRole("alert");
  await expect(alert).toContainText("Impossible de charger les ressources système");
  await expect(alert).toContainText("An unexpected error occurred.");

  await page.unroute("**/api/v1/system");
  await alert.getByRole("button", { name: "Réessayer" }).click();

  await expect(page.getByText("Processeur")).toBeVisible();
  await expect(page.getByRole("alert")).toHaveCount(0);
});

test("unreachable backend is reported", async ({ page }) => {
  await page.route("**/api/v1/**", (route) => route.abort("connectionrefused"));
  await page.goto("/");

  await expect(page.getByRole("status").filter({ hasText: "Backend injoignable" })).toBeVisible();
  const alerts = page.getByRole("alert");
  await expect(alerts.filter({ hasText: "ressources système" })).toContainText(
    "Le backend MineControl est injoignable.",
  );
  await expect(alerts.filter({ hasText: "événements" })).toBeVisible();
});

test("degraded backend is flagged", async ({ page }) => {
  await page.route("**/api/v1/health", async (route) => {
    const response = await route.fetch();
    const body = (await response.json()) as Record<string, unknown>;
    await route.fulfill({
      response,
      json: { ...body, status: "degraded", database: { status: "error", revision: null } },
    });
  });
  await page.goto("/");

  await expect(page.getByRole("status").filter({ hasText: "Backend dégradé" })).toBeVisible();
  await expect(page.getByText("Dégradé", { exact: true })).toBeVisible();
  await expect(page.getByText(/base en erreur/)).toBeVisible();
});

test("a preview with recovery folders flags both on the dashboard", async ({ page }) => {
  await page.route("**/api/v1/health", async (route) => {
    const response = await route.fetch();
    const body = (await response.json()) as Record<string, unknown>;
    await route.fulfill({ response, json: { ...body, source_profile: true, recovery_folders: 2 } });
  });
  await page.goto("/");
  await expect(page.getByText("Profil de test", { exact: true })).toBeVisible();
  const recovery = page.getByRole("alert").filter({ hasText: "Récupération manuelle à vérifier (2)" });
  await expect(recovery).toContainText("servers/.recovery-…");
  await expect(recovery).toContainText("ne les supprime jamais automatiquement");
});
