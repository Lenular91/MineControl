import { expect, test, type Page } from "@playwright/test";

// The catalogue comes from Mojang and Paper: tests never depend on the network.
const source = { available: true, fetched_at: "2026-12-04T18:00:00Z", stale: false };

function version(id: string, overrides: Record<string, unknown> = {}) {
  return {
    id,
    channel: "release",
    released_at: "2026-09-15T11:23:02Z",
    historical: false,
    log4shell: false,
    paper: true,
    ...overrides,
  };
}

const CATALOG = {
  versions: [
    version("26.4-rc-1", { channel: "snapshot", paper: false }),
    version("26.3"),
    version("1.21.11"),
    version("1.18", { log4shell: true, paper: false }),
    version("1.7.10", { log4shell: true, historical: true }),
  ],
  total: 5,
  latest_release: "26.3",
  latest_snapshot: "26.4-rc-1",
  mojang: source,
  paper: source,
};

const DETAIL = {
  version: version("1.7.10", { log4shell: true, historical: true }),
  java_major: 8,
  vanilla: { available: true, sha1: "a".repeat(40), size: 9_605_030 },
  paper: {
    availability: "available",
    support: "unsupported",
    java_minimum: 6,
    build: { number: 2025, published_at: "2020-01-01T00:00:00Z", sha256: "b".repeat(64), size: 20_000_000 },
    experimental_builds: 0,
  },
  java: { required: 8, recommended: 8, runtime_id: null },
  paper_java: { required: 8, recommended: 8, runtime_id: "temurin-jdk8u514-b01-x64" },
  warnings: ["log4shell", "historical"],
};

async function mockCatalog(page: Page, catalog: unknown = CATALOG) {
  await page.route("**/api/v1/catalog/versions?refresh=true", (route) => route.fulfill({ json: catalog }));
  await page.route("**/api/v1/catalog/versions", (route) => route.fulfill({ json: catalog }));
  await page.route("**/api/v1/catalog/versions/*", (route) => route.fulfill({ json: DETAIL }));
}

function listedIds(page: Page) {
  return page.getByRole("list", { name: "Versions" }).getByRole("listitem");
}

test("lists modern releases by default and filters", async ({ page }) => {
  await mockCatalog(page);
  await page.goto("/versions");

  await expect(page.getByRole("heading", { name: "Versions Minecraft" })).toBeVisible();
  await expect(listedIds(page)).toHaveCount(3); // 26.3, 1.21.11, 1.18
  await expect(listedIds(page).filter({ hasText: "1.18" })).toContainText("Log4Shell");

  await page.getByRole("button", { name: "Snapshots" }).click();
  await expect(listedIds(page)).toHaveCount(1);
  await expect(listedIds(page)).toContainText("26.4-rc-1");

  await page.getByRole("button", { name: "Toutes" }).click();
  await page.getByRole("button", { name: "Versions historiques" }).click();
  await expect(listedIds(page)).toHaveCount(5);

  await page.getByRole("button", { name: "Paper uniquement" }).click();
  await expect(listedIds(page)).toHaveCount(3);

  await page.getByRole("searchbox", { name: "Rechercher une version" }).fill("1.21");
  await expect(listedIds(page)).toHaveCount(1);

  await page.getByRole("searchbox", { name: "Rechercher une version" }).fill("zzz");
  await expect(page.getByRole("heading", { name: "Aucune version" })).toBeVisible();
});

test("shows a version's detail with its warnings", async ({ page }) => {
  await mockCatalog(page);
  await page.goto("/versions");
  await page.getByRole("button", { name: "Versions historiques" }).click();
  await page.getByRole("button", { name: /^1\.7\.10/ }).click();

  await expect(page).toHaveURL(/\?version=1\.7\.10$/);
  const detail = page.getByRole("region", { name: "Détail de la version 1.7.10" });
  await expect(detail).toContainText("Vulnérable à Log4Shell");
  await expect(detail).toContainText("Version historique");
  await expect(detail).toContainText("Java requis8");
  await expect(detail).toContainText("VanillaJava 8 : à installer");
  await expect(detail).toContainText("PaperJava 8 : installé");
  await expect(detail).toContainText("n° 2025");
  await expect(detail).toContainText("Plus supportée par Paper");

  await detail.getByRole("button", { name: "Fermer le détail" }).click();
  await expect(detail).toHaveCount(0);
  await expect(page).toHaveURL(/\/versions$/);
});

test("offline catalogue and unreachable Paper are reported", async ({ page }) => {
  await mockCatalog(page, {
    ...CATALOG,
    versions: CATALOG.versions.map((item) => ({ ...item, paper: null })),
    mojang: { ...source, stale: true },
    paper: { available: false, fetched_at: null, stale: false },
  });
  await page.goto("/versions");

  await expect(page.getByText("Hors ligne")).toBeVisible();
  await expect(page.getByText("La disponibilité de Paper est inconnue")).toBeVisible();
  await expect(page.getByRole("button", { name: "Paper uniquement" })).toBeDisabled();
});

test("unreachable sources without cache show an error in French", async ({ page }) => {
  await page.route("**/api/v1/catalog/versions", (route) =>
    route.fulfill({
      status: 503,
      json: { error: { code: "source_unreachable", message: "The source could not be reached.", details: [] } },
    }),
  );
  await page.goto("/versions");

  const alert = page.getByRole("alert");
  await expect(alert).toContainText("Impossible de charger le catalogue");
  await expect(alert).toContainText("(Mojang, Paper, Adoptium, Modrinth ou Hangar) est injoignable");
});

test("refresh asks the backend to download the catalogue again", async ({ page }) => {
  await mockCatalog(page);
  let refreshed = false;
  await page.route("**/api/v1/catalog/versions?refresh=true", (route) => {
    refreshed = true;
    return route.fulfill({ json: { ...CATALOG, mojang: { ...source, fetched_at: "2026-12-05T09:30:00Z" } } });
  });
  await page.goto("/versions");
  await expect(listedIds(page)).toHaveCount(3);

  await page.getByRole("button", { name: "Actualiser" }).click();

  await expect(page.getByText(/Liste du 05\/12\/2026/)).toBeVisible();
  expect(refreshed).toBe(true);
});
