import { expect, test, type Page } from "@playwright/test";

// The page keeps polling: a relayed answer may still be on its way when a test ends.
test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: "ignoreErrors" });
});

// The optimized server option (ADR 0038). Catalogue, Modrinth and the creation are mocked.
const source = { available: true, fetched_at: "2026-12-04T18:00:00Z", stale: false };
const GIB = 2 ** 30;
const SERVER_ID = "c".repeat(32);
const MODS = [
  { project_id: "gvQqBUqZ", name: "Lithium" },
  { project_id: "uXXizFIs", name: "FerriteCore" },
  { project_id: "fQEb0iXm", name: "Krypton" },
  { project_id: "nmDcB62a", name: "ModernFix" },
];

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
  versions: [version("26.3"), version("1.12.2", { paper: false, fabric: false, neoforge: false, forge: false })],
  total: 2,
  latest_release: "26.3",
  latest_snapshot: null,
  mojang: source,
  paper: source,
  fabric: source,
  neoforge: source,
  forge: source,
};

function detail(id: string) {
  const entry = CATALOG.versions.find((item) => item.id === id) ?? version(id);
  const java = { required: 25, recommended: 25, runtime_id: "temurin-jre-25" };
  return {
    version: entry,
    java_major: 25,
    vanilla: { available: true, sha1: "a".repeat(40), size: 58_000_000 },
    paper: entry.paper
      ? {
          availability: "available",
          support: "supported",
          java_minimum: 25,
          build: { number: 42, published_at: "2026-11-01T00:00:00Z", sha256: "b".repeat(64), size: 52_000_000 },
          experimental_builds: 0,
        }
      : { availability: "unavailable", support: null, java_minimum: null, build: null, experimental_builds: 0 },
    fabric: entry.fabric
      ? { availability: "available", loader_version: "0.20.1", libraries: 12 }
      : { availability: "unavailable", loader_version: null, libraries: 0 },
    neoforge: entry.neoforge
      ? { availability: "available", version: "26.3.0.118", latest_beta: null, builds: 12 }
      : { availability: "unavailable", version: null, latest_beta: null, builds: 0 },
    forge: entry.forge
      ? { availability: "available", version: "66.1.9", latest: null }
      : { availability: "not_supported", version: null, latest: null },
    java,
    paper_java: entry.paper ? java : null,
    warnings: [],
  };
}

function server(overrides: Record<string, unknown> = {}) {
  return {
    id: SERVER_ID,
    name: "Survie",
    software: "fabric",
    minecraft_version: "26.3",
    software_build: null,
    loader_version: "0.20.1",
    java_major: 25,
    memory_min_mb: 1024,
    memory_max_mb: 2048,
    port: 25566,
    max_players: 20,
    gamemode: "survival",
    difficulty: "normal",
    motd: "Salut",
    jvm_profile: "optimized",
    install_state: "installed",
    eula_accepted_at: null,
    running: false,
    status: "stopped",
    process: null,
    created_at: "2026-12-04T17:00:00Z",
    updated_at: "2026-12-04T17:00:00Z",
    reliability: { restart_on_crash: false, daily_restart_time: null, start_with_app: false },
    open_to_friends: false,
    vanilla_optimized: true,
    fallen_kingdom: null,
    crash_restart: null,
    crash_restart_abandoned: false,
    scheduled_restart_at: null,
    ...overrides,
  };
}

interface Options {
  /** Modrinth could not be asked. */
  unreachable?: boolean;
}

async function mockBackend(page: Page, options: Options = {}): Promise<Record<string, unknown>[]> {
  const created: Record<string, unknown>[] = [];
  await page.route("**/api/v1/catalog/versions", (route) => route.fulfill({ json: CATALOG }));
  await page.route("**/api/v1/catalog/versions/*", (route) => {
    const id = decodeURIComponent(new URL(route.request().url()).pathname.split("/").pop() ?? "");
    return route.fulfill({ json: detail(id) });
  });
  await page.route("**/api/v1/catalog/performance?**", (route) => {
    const params = new URL(route.request().url()).searchParams;
    const software = params.get("software") ?? "";
    const covered = params.get("minecraft_version") === "26.3";
    if (!covered || software === "paper") return route.fulfill({ json: { loader: null, mods: [], reachable: true } });
    const loader = software === "vanilla" ? "fabric" : software;
    const mods = MODS.filter((mod) => loader === "fabric" || mod.name !== "Krypton")
      .filter((mod) => loader !== "forge" || mod.name !== "Lithium")
      .map((mod) => ({ ...mod, available: !options.unreachable }));
    return route.fulfill({ json: { loader, mods, reachable: !options.unreachable } });
  });
  await page.route("**/api/v1/system", async (route) => {
    const response = await route.fetch();
    const body = (await response.json()) as { memory: Record<string, number> };
    body.memory.total_bytes = 16 * GIB;
    return route.fulfill({ response, json: body });
  });
  await page.route("**/api/v1/servers", (route) => {
    if (route.request().method() !== "POST") return route.fulfill({ json: { items: [], total: 0, running: 0 } });
    const body = route.request().postDataJSON() as Record<string, unknown>;
    created.push(body);
    return route.fulfill({ status: 201, json: server({ name: body.name, install_state: "installing" }) });
  });
  await page.route(`**/api/v1/servers/${SERVER_ID}/install`, (route) =>
    route.fulfill({
      json: {
        server_id: SERVER_ID,
        phase: "done",
        downloaded_bytes: 0,
        total_bytes: 0,
        error_code: null,
        error_message: null,
        started_at: "2026-12-04T18:00:00Z",
      },
    }),
  );
  return created;
}

function optimized(page: Page) {
  return page.getByRole("checkbox", { name: /Serveur optimisé/ });
}

async function createFromVersionStep(page: Page) {
  await page.getByRole("button", { name: "Suivant" }).click();
  await page.getByLabel("Nom du serveur").fill("Survie");
  await page.getByRole("button", { name: "Suivant" }).click();
}

test("the optimized option is checked and names the mods", async ({ page }) => {
  const created = await mockBackend(page);
  await page.goto("/servers/new");

  await expect(optimized(page)).toBeChecked();
  await expect(page.getByText(/Installe Lithium, FerriteCore, Krypton et ModernFix/)).toBeVisible();
  await expect(page.getByText(/vos amis se connectent avec le launcher officiel/)).toBeVisible();
  await expect(page.getByRole("checkbox", { name: /Installer Fabric API/ })).toHaveCount(0);

  await createFromVersionStep(page);
  await expect(page.getByLabel("Récapitulatif")).toContainText(
    "Lithium, FerriteCore, Krypton, ModernFix · vue 12",
  );
  await page.getByRole("button", { name: "Créer le serveur" }).click();
  await expect(page.getByText("Le serveur « Survie » est installé.")).toBeVisible();
  expect(created[0]).toMatchObject({ software: "vanilla", optimized: true, fabric_api: false });
});

test("the option can be left out", async ({ page }) => {
  const created = await mockBackend(page);
  await page.goto("/servers/new");

  await optimized(page).uncheck();
  await createFromVersionStep(page);
  await expect(page.getByLabel("Récapitulatif")).toContainText(/Optimisation\s*Non/);
  await page.getByRole("button", { name: "Créer le serveur" }).click();
  await expect(page.getByText("Le serveur « Survie » est installé.")).toBeVisible();
  expect(created[0]).toMatchObject({ software: "vanilla", optimized: false });
});

test("each loader lists its own mods, Paper has no option", async ({ page }) => {
  await mockBackend(page);
  await page.goto("/servers/new");

  await page.locator('input[name="software"][value="forge"]').check();
  await expect(page.getByText(/Installe FerriteCore et ModernFix/)).toBeVisible();
  await page.locator('input[name="software"][value="paper"]').check();
  await expect(optimized(page)).toHaveCount(0);
});

test("a version without performance mods greys the option", async ({ page }) => {
  const created = await mockBackend(page);
  await page.goto("/servers/new");

  await page.getByRole("checkbox", { name: /Versions historiques/ }).check();
  await page.getByLabel("Version", { exact: true }).selectOption("1.12.2");
  await expect(optimized(page)).toBeDisabled();
  await expect(optimized(page)).not.toBeChecked();
  await expect(page.getByText("Aucun mod de performance n'existe encore pour 1.12.2 : le serveur sera Vanilla standard.")).toBeVisible();

  await createFromVersionStep(page);
  await page.getByRole("button", { name: "Créer le serveur" }).click();
  await expect(page.getByText("Le serveur « Survie » est installé.")).toBeVisible();
  expect(created[0]).toMatchObject({ minecraft_version: "1.12.2", optimized: false });
});

test("Modrinth unreachable keeps the option, checked at install", async ({ page }) => {
  const created = await mockBackend(page, { unreachable: true });
  await page.goto("/servers/new");

  await expect(optimized(page)).toBeChecked();
  await expect(page.getByText("Liste vérifiée à l'installation.")).toBeVisible();
  await createFromVersionStep(page);
  await page.getByRole("button", { name: "Créer le serveur" }).click();
  await expect(page.getByText("Le serveur « Survie » est installé.")).toBeVisible();
  expect(created[0]).toMatchObject({ optimized: true });
});

test("a Vanilla optimisé server shows as Vanilla", async ({ page }) => {
  await page.route("**/api/v1/servers", (route) =>
    route.fulfill({ json: { items: [server({ install_state: "installed" })], total: 1, running: 0 } }),
  );
  await page.route("**/api/v1/servers/*/metrics**", (route) =>
    route.fulfill({ status: 503, json: { error: { code: "x", message: "x", details: [] } } }),
  );
  await page.goto("/servers");

  const card = page.getByRole("article", { name: "Serveur Survie" });
  await expect(card).toContainText("Vanilla optimisé 26.3");
  await expect(card.locator('[data-logo="vanilla"]')).toBeVisible();
});
