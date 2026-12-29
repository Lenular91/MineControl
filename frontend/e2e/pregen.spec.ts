import { expect, test, type Page } from "@playwright/test";

// The page keeps polling: a relayed answer may still be on its way when a test ends.
test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: "ignoreErrors" });
});

// World pre-generation (ADR 0039): in the wizard and on the server page. The backend is mocked.
const source = { available: true, fetched_at: "2026-12-10T18:00:00Z", stale: false };
const GIB = 2 ** 30;
const ID = "d".repeat(32);
const RADII = [1000, 2000, 3000, 5000];

function version(id: string) {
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
  };
}

const CATALOG = {
  versions: [version("26.3")],
  total: 1,
  latest_release: "26.3",
  latest_snapshot: null,
  mojang: source,
  paper: source,
  fabric: source,
  neoforge: source,
  forge: source,
};

function detail(id: string) {
  const java = { required: 25, recommended: 25, runtime_id: "temurin-jre-25" };
  return {
    version: version(id),
    java_major: 25,
    vanilla: { available: true, sha1: "a".repeat(40), size: 58_000_000 },
    paper: {
      availability: "available",
      support: "supported",
      java_minimum: 25,
      build: { number: 42, published_at: "2026-11-01T00:00:00Z", sha256: "b".repeat(64), size: 52_000_000 },
      experimental_builds: 0,
    },
    fabric: { availability: "available", loader_version: "0.20.1", libraries: 12 },
    neoforge: { availability: "available", version: "26.3.0.118", latest_beta: null, builds: 12 },
    forge: { availability: "available", version: "66.1.9", latest: null },
    java,
    paper_java: java,
    warnings: [],
  };
}

function server(overrides: Record<string, unknown> = {}) {
  return {
    id: ID,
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
    created_at: "2026-12-10T17:00:00Z",
    updated_at: "2026-12-10T17:00:00Z",
    reliability: { restart_on_crash: false, daily_restart_time: null, start_with_app: false },
    open_to_friends: false,
    vanilla_optimized: false,
  minigames: false,
    fallen_kingdom: null,
    crash_restart: null,
    crash_restart_abandoned: false,
    scheduled_restart_at: null,
    ...overrides,
  };
}

function job(phase: string) {
  return {
    server_id: ID,
    phase,
    downloaded_bytes: 0,
    total_bytes: 0,
    error_code: null,
    error_message: null,
    started_at: "2026-12-10T18:00:00Z",
  };
}

// ------------------------------------------------------------------ wizard

async function mockWizard(page: Page, phases: string[] = ["done"]) {
  const created: Record<string, unknown>[] = [];
  const skipped: string[] = [];
  const queue = [...phases];
  await page.route("**/api/v1/catalog/versions", (route) => route.fulfill({ json: CATALOG }));
  await page.route("**/api/v1/catalog/versions/*", (route) => {
    const id = decodeURIComponent(new URL(route.request().url()).pathname.split("/").pop() ?? "");
    return route.fulfill({ json: detail(id) });
  });
  await page.route("**/api/v1/catalog/performance?**", (route) => {
    const software = new URL(route.request().url()).searchParams.get("software") ?? "";
    const loader = software === "vanilla" ? "fabric" : software;
    return route.fulfill({
      json: { loader, mods: [{ project_id: "gvQqBUqZ", name: "Lithium", available: true }], reachable: true },
    });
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
  await page.route(`**/api/v1/servers/${ID}/install`, (route) => {
    const phase = queue.length > 1 ? queue.shift() : queue[0];
    return route.fulfill({ json: job(phase ?? "done") });
  });
  await page.route(`**/api/v1/servers/${ID}/install/skip-world`, (route) => {
    skipped.push(route.request().method());
    queue.splice(0, queue.length, "done");
    return route.fulfill({ status: 204 });
  });
  return { created, skipped };
}

function pregen(page: Page) {
  return page.getByRole("checkbox", { name: /Pré-générer le monde/ });
}

async function toConfirmation(page: Page) {
  await page.getByRole("button", { name: "Suivant" }).click();
  await page.getByLabel("Nom du serveur").fill("Survie");
  await page.getByRole("button", { name: "Suivant" }).click();
}

test("pre-generation is checked, its text follows the EULA", async ({ page }) => {
  const { created } = await mockWizard(page);
  await page.goto("/servers/new");
  await toConfirmation(page);

  await expect(pregen(page)).toBeChecked();
  await expect(page.getByText(/Le monde sera préparé automatiquement au premier lancement/)).toBeVisible();
  await page.getByRole("checkbox", { name: /J'ai lu et j'accepte/ }).check();
  await expect(page.getByText(/Le serveur démarrera environ une minute pour préparer le monde/)).toBeVisible();

  await page.getByRole("button", { name: "Créer le serveur" }).click();
  await expect(page.getByText("Le serveur « Survie » est installé.")).toBeVisible();
  expect(created[0]).toMatchObject({ software: "vanilla", optimized: true, pregen: true, accept_eula: true });
});

test("pre-generation can be left out", async ({ page }) => {
  const { created } = await mockWizard(page);
  await page.goto("/servers/new");
  await toConfirmation(page);

  await pregen(page).uncheck();
  await page.getByRole("button", { name: "Créer le serveur" }).click();
  await expect(page.getByText("Le serveur « Survie » est installé.")).toBeVisible();
  expect(created[0]).toMatchObject({ pregen: false });
});

test("plain Vanilla has no pre-generation", async ({ page }) => {
  const { created } = await mockWizard(page);
  await page.goto("/servers/new");

  await page.getByRole("checkbox", { name: /Serveur optimisé/ }).uncheck();
  await toConfirmation(page);
  await expect(pregen(page)).toHaveCount(0);
  await page.getByRole("button", { name: "Créer le serveur" }).click();
  await expect(page.getByText("Le serveur « Survie » est installé.")).toBeVisible();
  expect(created[0]).toMatchObject({ pregen: false });
});

test("the world's preparation can be skipped", async ({ page }) => {
  const { skipped } = await mockWizard(page, ["preparing_world"]);
  await page.goto("/servers/new");
  await toConfirmation(page);
  await page.getByRole("checkbox", { name: /J'ai lu et j'accepte/ }).check();
  await page.getByRole("button", { name: "Créer le serveur" }).click();

  await expect(page.getByText(/Préparation du monde/)).toBeVisible();
  await page.getByRole("button", { name: "Passer" }).click();

  await expect(page.getByText("Le serveur « Survie » est installé.")).toBeVisible();
  expect(skipped).toEqual(["POST"]);
});

// ------------------------------------------------------------------ server page

interface PregenBody {
  available: boolean;
  installed: boolean;
  released: boolean | null;
  radius_blocks: number | null;
  chunks: number;
  percent: number;
  state: string | null;
  estimated_bytes: number | null;
  radii: number[];
}

const RUNNING: PregenBody = {
  available: true,
  installed: true,
  released: null,
  radius_blocks: 2000,
  chunks: 12_345,
  percent: 19.6,
  state: "running",
  estimated_bytes: 774_156_288,
  radii: RADII,
};

async function mockServerPage(page: Page, body: PregenBody, overrides: Record<string, unknown> = {}) {
  let current = body;
  const calls: { method: string; path: string; body: unknown }[] = [];
  const failure = { status: 503, json: { error: { code: "x", message: "x", details: [] } } };
  await page.route("**/api/v1/servers", (route) =>
    route.fulfill({ json: { items: [server(overrides)], total: 1, running: 0 } }),
  );
  for (const part of ["metrics", "players", "backups", "properties", "plugins", "mods", "friends"]) {
    await page.route(`**/api/v1/servers/${ID}/${part}`, (route) => route.fulfill(failure));
  }
  await page.route(`**/api/v1/servers/${ID}/recommendations`, (route) =>
    route.fulfill({ json: { server_id: ID, lagging: false, items: [] } }),
  );
  await page.route(`**/api/v1/servers/${ID}/diagnostics`, (route) =>
    route.fulfill({ json: { run: null, source: "none", findings: [], crash_report: null, crash_description: null } }),
  );
  await page.route(`**/api/v1/servers/${ID}/console/commands`, (route) => route.fulfill({ json: { items: [] } }));
  await page.routeWebSocket(/\/ws\/servers\/[^/]+\/console/, (ws) => {
    ws.send(JSON.stringify({ type: "snapshot", run: 1, live: true, source: "memory", after: 0, lines: [] }));
  });
  await page.route(`**/api/v1/servers/${ID}/pregen**`, (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    if (request.method() !== "GET") {
      calls.push({ method: request.method(), path, body: request.postDataJSON() as unknown });
      if (path.endsWith("/pause")) current = { ...current, state: "paused_user" };
      else if (path.endsWith("/resume")) current = { ...current, state: "waiting" };
      else {
        const radius = (request.postDataJSON() as { radius_blocks: number }).radius_blocks;
        current = { ...current, installed: true, radius_blocks: radius, chunks: 0, percent: 0, state: "waiting" };
      }
    }
    return route.fulfill({ json: current });
  });
  return calls;
}

function card(page: Page) {
  return page.locator('[data-slot="card"]').filter({ hasText: "Pré-génération du monde" });
}

test("the card shows the progress, pauses and resumes", async ({ page }) => {
  const calls = await mockServerPage(page, RUNNING);
  await page.goto(`/servers/${ID}`);

  const pregenCard = card(page);
  await expect(pregenCard.getByText("En cours")).toBeVisible();
  await expect(pregenCard.getByText(/19,6 %/)).toBeVisible();
  await expect(pregenCard.getByText(/12\s345 chunks/)).toBeVisible();
  await expect(pregenCard.getByText(/≈ 0,7 Go/)).toBeVisible();

  await pregenCard.getByRole("button", { name: "Mettre en pause" }).click();
  await expect(pregenCard.getByText("En pause", { exact: true })).toBeVisible();
  await pregenCard.getByRole("button", { name: "Reprendre" }).click();
  await expect(pregenCard.getByText("En attente du lancement")).toBeVisible();
  expect(calls.map((call) => call.path.split("/").pop())).toEqual(["pause", "resume"]);
});

test("the zone can be changed", async ({ page }) => {
  const calls = await mockServerPage(page, RUNNING);
  await page.goto(`/servers/${ID}`);

  await card(page).getByLabel("Zone à pré-générer").selectOption("5000");

  await expect(card(page).getByText("En attente du lancement")).toBeVisible();
  expect(calls).toEqual([{ method: "PUT", path: `/api/v1/servers/${ID}/pregen`, body: { radius_blocks: 5000 } }]);
});

test("a server without Chunky can turn it on, stopped only", async ({ page }) => {
  const off: PregenBody = {
    ...RUNNING,
    installed: false,
    radius_blocks: null,
    chunks: 0,
    percent: 0,
    state: null,
    estimated_bytes: null,
  };
  const calls = await mockServerPage(page, off);
  await page.goto(`/servers/${ID}`);

  await card(page).getByRole("button", { name: "Activer la pré-génération" }).click();

  await expect(card(page).getByText("En attente du lancement")).toBeVisible();
  expect(calls).toEqual([{ method: "PUT", path: `/api/v1/servers/${ID}/pregen`, body: { radius_blocks: 2000 } }]);
});

test("no Chunky yet for the version: the button waits", async ({ page }) => {
  const off: PregenBody = {
    ...RUNNING,
    installed: false,
    released: false,
    radius_blocks: null,
    state: null,
    estimated_bytes: null,
  };
  await mockServerPage(page, off);
  await page.goto(`/servers/${ID}`);

  await expect(card(page).getByRole("button", { name: "Activer la pré-génération" })).toBeDisabled();
  await expect(card(page).getByText(/Chunky n'existe pas encore pour Minecraft 26\.3/)).toBeVisible();
});

test("turning it on waits for the server to stop", async ({ page }) => {
  const off: PregenBody = { ...RUNNING, installed: false, radius_blocks: null, state: null, estimated_bytes: null };
  await mockServerPage(page, off, { running: true, status: "running" });
  await page.goto(`/servers/${ID}`);

  await expect(card(page).getByRole("button", { name: "Activer la pré-génération" })).toBeDisabled();
  await expect(card(page).getByText(/Arrêtez le serveur/)).toBeVisible();
});

test("plain Vanilla explains why there is none", async ({ page }) => {
  const none: PregenBody = {
    available: false,
    installed: false,
    released: null,
    radius_blocks: null,
    chunks: 0,
    percent: 0,
    state: null,
    estimated_bytes: null,
    radii: RADII,
  };
  await mockServerPage(page, none, { software: "vanilla", loader_version: null });
  await page.goto(`/servers/${ID}`);

  await expect(card(page).getByText(/Vanilla pur/)).toBeVisible();
  await expect(card(page).getByRole("button")).toHaveCount(0);
});
