import { expect, test, type Page } from "@playwright/test";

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

// 26.4 has no stable Paper build: a recent FK starts on 26.3.
const CATALOG = {
  versions: [version("26.4", { paper: false }), version("26.3"), version("1.21.4"), version("1.8.8", { fabric: false })],
  total: 4,
  latest_release: "26.4",
  latest_snapshot: null,
  mojang: source,
  paper: source,
  fabric: source,
  neoforge: source,
  forge: source,
};

function detail(id: string) {
  const entry = CATALOG.versions.find((item) => item.id === id) ?? version(id);
  const java = id === "1.8.8" ? 8 : 25;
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

test("creates a Fallen Kingdom server with the 1.8 combat on a recent version", async ({ page }) => {
  const created = await mockBackend(page);
  await page.goto("/servers/new");
  await page.getByRole("link", { name: /Fallen Kingdom/ }).click();

  await expect(page).toHaveURL(/\/servers\/new\/fallen-kingdom$/);
  await expect(page.getByRole("heading", { name: "Nouveau Fallen Kingdom" })).toBeVisible();
  // Only the versions Paper publishes, newest first; no software list.
  const versions = page.getByLabel("Version", { exact: true });
  await expect(versions).toHaveValue("26.3");
  await expect(versions.locator("option")).toHaveText(["26.3", "1.21.4"]);
  await expect(page.getByRole("radio", { name: /Vanilla/ })).toHaveCount(0);
  await expect(page.getByRole("radio", { name: /^Récent/ }).first()).toBeChecked();

  await page.getByRole("radio", { name: /Récent, combat 1\.8/ }).check();
  await expect(page.getByText(/et OldCombatMechanics/)).toBeVisible();
  await next(page).click();

  // Settings: expected players set the map's size; out of bounds is refused.
  await page.getByLabel("Nom du serveur").fill("FK Noël");
  const players = page.getByLabel("Joueurs prévus");
  await expect(players).toHaveValue("10");
  await expect(page.getByText("Carte de 1300 × 1300 blocs. Modifiable à tout moment.")).toBeVisible();
  await expect(page.getByLabel("Joueurs maximum")).toHaveCount(0);
  await players.fill("41");
  await next(page).click();
  await expect(page.getByText("Entre 2 et 40 joueurs.")).toBeVisible();
  await players.fill("1");
  await expect(page.getByText("Entre 2 et 40 joueurs.")).toBeVisible();
  await players.fill("12");
  await expect(page.getByText("Carte de 1500 × 1500 blocs. Modifiable à tout moment.")).toBeVisible();
  await next(page).click();

  // Summary: combat and map; the EULA is never pre-checked.
  const summary = page.getByLabel("Récapitulatif");
  await expect(summary).toContainText("Fallen Kingdom");
  await expect(summary).toContainText("Récent, combat 1.8");
  await expect(summary).toContainText("1500 × 1500 blocs");
  await expect(summary).toContainText("Joueurs prévus12");
  await expect(summary).toContainText("Paper 26.3");
  await expect(page.getByRole("checkbox", { name: /J'ai lu et j'accepte/ })).not.toBeChecked();
  await expect(page.getByText("Serveur optimisé (recommandé)")).toHaveCount(0);
  await page.getByRole("button", { name: "Créer le serveur" }).click();

  await expect.poll(() => created.length).toBe(1);
  expect(created[0]).toMatchObject({
    name: "FK Noël",
    software: "paper",
    minecraft_version: "26.3",
    max_players: 12,
    optimized: false,
    accept_eula: false,
    fallen_kingdom: { combat: "modern_old_combat", expected_players: 12 },
  });
});

test("the old combat fixes Minecraft 1.8.8 and hides the version list", async ({ page }) => {
  const created = await mockBackend(page);
  await page.goto("/servers/new/fallen-kingdom");

  await page.getByRole("radio", { name: /Ancien \(1\.8\.8\)/ }).check();

  await expect(page.getByLabel("Version", { exact: true })).toHaveCount(0);
  await expect(page.getByText("Java 8 est installé.")).toBeVisible();
  await next(page).click();
  await page.getByLabel("Nom du serveur").fill("FK 1.8");
  await next(page).click();
  await expect(page.getByLabel("Récapitulatif")).toContainText("Paper 1.8.8");
  await expect(page.getByLabel("Récapitulatif")).toContainText("Ancien (1.8.8)");
  await page.getByRole("button", { name: "Créer le serveur" }).click();

  await expect.poll(() => created.length).toBe(1);
  expect(created[0]).toMatchObject({
    software: "paper",
    minecraft_version: "1.8.8",
    max_players: 10,
    fallen_kingdom: { combat: "legacy", expected_players: 10 },
  });

  // Back to a recent combat: a recent Paper version again.
  await page.getByRole("button", { name: "Retour" }).click();
  await page.getByRole("button", { name: "Retour" }).click();
  await page.getByRole("radio", { name: /^Récent/ }).first().check();
  await expect(page.getByLabel("Version", { exact: true })).toHaveValue("26.3");
});

test("a classic server sends no Fallen Kingdom settings", async ({ page }) => {
  const created = await mockBackend(page);
  await page.goto("/servers/new/fallen-kingdom");
  await page.getByRole("link", { name: /Serveur classique/ }).click();

  await expect(page.getByRole("heading", { name: "Nouveau serveur" })).toBeVisible();
  await page.getByLabel("Version", { exact: true }).selectOption("26.3");
  await page.getByRole("radio", { name: /Paper/ }).check();
  await next(page).click();
  await page.getByLabel("Nom du serveur").fill("Classique");
  await next(page).click();
  await page.getByRole("button", { name: "Créer le serveur" }).click();

  await expect.poll(() => created.length).toBe(1);
  expect(created[0]).not.toHaveProperty("fallen_kingdom");
});

test("a host selects a compatible authored map and assigns the teams", async ({ page }) => {
  const created = await mockBackend(page);
  await page.goto("/servers/new/fallen-kingdom");
  await next(page).click();
  await page.getByLabel("Nom du serveur").fill("FK du soir");
  await page.getByLabel("Joueurs prévus").fill("6");
  const count = page.getByLabel("Nombre d’équipes");
  await expect(page.getByText("Fallen Kingdoms Oldschool")).toBeVisible();
  await expect(page.getByText("Flying Island")).toBeVisible();
  await count.selectOption("3");
  await expect(page.getByText("Flying Island")).toHaveCount(0);
  await page.getByRole("radio", { name: /Fallen Kingdoms VIII/ }).check();
  await count.selectOption("4");
  await expect(page.getByText("Angel Kingdoms")).toBeVisible();
  await expect(page.getByText("Fallen Kingdoms Oldschool")).toHaveCount(0);
  await expect(page.getByText("Fallen Kingdoms VIII")).toHaveCount(0);
  await expect(page.getByRole("radio", { name: /Monde généré/ })).toBeChecked();
  await count.selectOption("3");
  await page.getByRole("radio", { name: /Fallen Kingdoms VIII/ }).check();
  await page.getByLabel("Maître du jeu (facultatif)").fill("Arbitre");
  const roster = page.getByLabel("Pseudos des joueurs");
  await roster.fill("Alice, Bob, arbitre");
  await expect(page.getByText(/Un pseudo apparaît/)).toBeVisible();
  await roster.fill("Alice, Bob, Carla, David, Eve, Fred");
  await page.getByRole("button", { name: "Tirage au sort" }).click();
  const values = await page.getByLabel(/^Équipe de /).evaluateAll((els) => els.map(el => (el as HTMLSelectElement).value));
  expect(values.sort()).toEqual(["0","0","1","1","2","2"]);
  for (const [i,name] of ["Alice","Bob","Carla","David","Eve","Fred"].entries()) {
    await page.getByLabel(`Équipe de ${name}`).selectOption(String(Math.floor(i/2)));
  }
  await next(page).click();
  await expect(page.getByLabel("Récapitulatif")).toContainText("Fallen Kingdoms VIII");
  await page.getByRole("button", { name: "Créer le serveur" }).click();
  await expect.poll(() => created.length).toBe(1);
  expect(created[0]).toMatchObject({ max_players: 7, pregen: false, fallen_kingdom: {
    groups: [["Alice","Bob"],["Carla","David"],["Eve","Fred"]], map_id: "fk8", host: "Arbitre", expected_players: 6,
  } });
});
