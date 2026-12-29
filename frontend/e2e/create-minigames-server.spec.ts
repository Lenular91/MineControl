import { expect, test, type Page } from "@playwright/test";

// The page keeps polling: a relayed answer may still be on its way when a test ends.
test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: "ignoreErrors" });
});

// Catalogue and creation are mocked: tests never download anything.
const source = { available: true, fetched_at: "2026-12-14T18:00:00Z", stale: false };
const GIB = 2 ** 30;

function version(id: string, overrides: Record<string, unknown> = {}) {
  return {
    id,
    channel: "release",
    released_at: "2026-09-15T11:23:02Z",
    historical: false,
    log4shell: false,
    paper: true,
    fabric: true,
    neoforge: true,
    forge: true,
    ...overrides,
  };
}

const CATALOG = {
  versions: [version("26.4", { paper: false }), version("26.3"), version("26.1.2")],
  total: 3,
  latest_release: "26.4",
  latest_snapshot: null,
  mojang: source,
  paper: source,
  fabric: source,
  neoforge: source,
  forge: source,
};

const MINIGAMES = {
  minecraft_version: "26.1.2",
  plugins: ["BattleArena", "Akropolis"],
  games: [
    { id: "bedwars", name: "BedWars", category: "PvP", description: "Casse les lits.", min_players: 2, max_players: 20 },
    { id: "tnt_run", name: "TNT Run", category: "Élimination", description: "Le sol disparaît.", min_players: 2, max_players: 20 },
    { id: "spleef", name: "Spleef", category: "Élimination", description: "Casse la neige.", min_players: 2, max_players: 20 },
  ],
};

function detail(id: string) {
  const entry = CATALOG.versions.find((item) => item.id === id) ?? version(id);
  const java = 25;
  const runtime = { required: java, recommended: java, runtime_id: `temurin-jre-${String(java)}` };
  return {
    version: entry,
    java_major: java,
    vanilla: { available: true, sha1: "a".repeat(40), size: 58_000_000 },
    paper: entry.paper
      ? {
          availability: "available",
          support: "supported",
          java_minimum: java,
          build: { number: 42, published_at: "2026-11-01T00:00:00Z", sha256: "b".repeat(64), size: 52_000_000 },
          experimental_builds: 0,
        }
      : { availability: "unavailable", support: null, java_minimum: null, build: null, experimental_builds: 0 },
    fabric: { availability: "unavailable", loader_version: null, libraries: 0 },
    neoforge: { availability: "unavailable", version: null, latest_beta: null, builds: 0 },
    forge: { availability: "unavailable", version: null, latest: null },
    java: runtime,
    paper_java: entry.paper ? runtime : null,
    warnings: [],
  };
}

async function mockBackend(page: Page): Promise<Record<string, unknown>[]> {
  const created: Record<string, unknown>[] = [];
  await page.route("**/api/v1/catalog/versions", (route) => route.fulfill({ json: CATALOG }));
  await page.route("**/api/v1/catalog/versions/*", (route) => {
    const id = decodeURIComponent(new URL(route.request().url()).pathname.split("/").pop() ?? "");
    return route.fulfill({ json: detail(id) });
  });
  await page.route("**/api/v1/catalog/performance?**", (route) =>
    route.fulfill({ json: { loader: null, mods: [], reachable: true } }),
  );
  await page.route("**/api/v1/minigames", (route) => route.fulfill({ json: MINIGAMES }));
  await page.route("**/api/v1/system", async (route) => {
    const response = await route.fetch();
    const body = (await response.json()) as { memory: Record<string, number> };
    body.memory.total_bytes = 16 * GIB;
    return route.fulfill({ response, json: body });
  });
  await page.route("**/api/v1/java", (route) =>
    route.fulfill({ json: { runtimes: [], available: [], adoptium_available: true, detected: [], installs: [] } }),
  );
  await page.route("**/api/v1/servers", (route) => {
    if (route.request().method() !== "POST") {
      return route.fulfill({ json: { items: [], total: 0, running: 0 } });
    }
    const body = route.request().postDataJSON() as Record<string, unknown>;
    created.push(body);
    return route.fulfill({ status: 422, json: { error: { code: "stop_here", message: "Arrêt du test." } } });
  });
  return created;
}

function next(page: Page) {
  return page.getByRole("button", { name: "Suivant" });
}

test("creates a minigames server from its own tab", async ({ page }) => {
  const created = await mockBackend(page);
  await page.goto("/servers/new");
  const categories = page.getByRole("navigation", { name: "Catégorie de serveur" });
  await expect(categories.getByRole("link", { name: "Survie" })).toHaveAttribute("aria-current", "page");
  await expect(page.getByRole("link", { name: /Fallen Kingdom/ })).toBeVisible();

  await categories.getByRole("link", { name: "Mini-jeux" }).click();

  await expect(page).toHaveURL(/\/servers\/new\/minigames$/);
  await expect(page.getByRole("heading", { name: "Nouveau serveur de mini-jeux" })).toBeVisible();
  await expect(page.getByRole("link", { name: /Fallen Kingdom|modpack/ })).toHaveCount(0);
  await expect(page.getByRole("list", { name: "PvP" }).getByRole("listitem")).toHaveCount(1);
  await expect(page.getByRole("list", { name: "Élimination" }).getByRole("listitem")).toHaveCount(2);
  await expect(page.getByText("TNT Run")).toBeVisible();
  // the rules only open on demand: the list stays short whatever the number of games
  await expect(page.getByText("Casse la neige.")).toBeHidden();
  await page.getByText("Spleef").click();
  await expect(page.getByText("Casse la neige.")).toBeVisible();
  await expect(page.getByText("BattleArena et Akropolis")).toBeVisible();
  await expect(page.getByLabel("Version", { exact: true })).toHaveCount(0);
  await next(page).click();

  await page.getByLabel("Nom du serveur").fill("Soirée jeux");
  await expect(page.getByLabel("Mode de jeu")).toHaveCount(0);
  await expect(page.getByLabel("Difficulté")).toHaveCount(0);
  await next(page).click();

  const summary = page.getByLabel("Récapitulatif");
  await expect(summary).toContainText("Mini-jeux");
  await expect(summary).toContainText("Paper 26.1.2");
  await expect(page.getByRole("checkbox", { name: /J'ai lu et j'accepte/ })).not.toBeChecked();
  await page.getByRole("button", { name: "Créer le serveur" }).click();

  await expect.poll(() => created.length).toBe(1);
  expect(created[0]).toMatchObject({
    name: "Soirée jeux",
    software: "paper",
    minecraft_version: "26.1.2",
    minigames: true,
    pregen: false,
    accept_eula: false,
  });
});

test("going back to survival starts a classic server", async ({ page }) => {
  await mockBackend(page);
  await page.goto("/servers/new/minigames");
  await page.getByRole("link", { name: "Survie" }).click();

  await expect(page.getByRole("heading", { name: "Nouveau serveur", exact: true })).toBeVisible();
  await expect(page.getByLabel("Version", { exact: true })).toBeVisible();
});

test("says when the list of games cannot be loaded", async ({ page }) => {
  await mockBackend(page);
  await page.route("**/api/v1/minigames", (route) => route.fulfill({ status: 500, json: {} }));
  await page.goto("/servers/new/minigames");

  await expect(page.getByText("Impossible de charger la liste des mini-jeux")).toBeVisible({ timeout: 15_000 });
});
