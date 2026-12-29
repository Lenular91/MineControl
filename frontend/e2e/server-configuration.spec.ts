import { expect, test, type Page } from "@playwright/test";

// The page keeps polling: a relayed answer may still be on its way when a test ends.
test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: "ignoreErrors" });
});

// The backend is mocked, except the machine's description (its memory is fixed here).
const ID = "9".repeat(32);
const OTHER_ID = "8".repeat(32);
const GIB = 2 ** 30;

const SERVER: Record<string, unknown> = {
  id: ID,
  name: "Survie",
  software: "vanilla",
  minecraft_version: "26.3",
  software_build: null,
  loader_version: null,
  java_major: 25,
  memory_min_mb: 1024,
  memory_max_mb: 2048,
  port: 25565,
  max_players: 20,
  gamemode: "survival",
  difficulty: "normal",
  motd: "Salut",
  jvm_profile: "optimized",
  install_state: "installed",
  eula_accepted_at: "2026-12-04T18:00:00Z",
  running: false,
  status: "stopped",
  process: null,
  created_at: "2026-12-04T17:00:00Z",
  updated_at: "2026-12-04T17:00:00Z",
  reliability: { restart_on_crash: false, daily_restart_time: null, start_with_app: false },
  crash_restart: null,
  crash_restart_abandoned: false,
  scheduled_restart_at: null,
};

const OTHER = { ...SERVER, id: OTHER_ID, name: "Créatif", port: 25566 };

const RUNNING = {
  ...SERVER,
  running: true,
  status: "running",
  process: {
    pid: 4242,
    started_at: "2026-12-05T10:00:00Z",
    ready_at: "2026-12-05T10:00:09Z",
    stop_requested_at: null,
    can_force_stop: false,
    graceful_stop_available: true,
    metrics: null,
  },
};

interface Mocks {
  server: Record<string, unknown>;
  patches: Record<string, unknown>[];
}

async function open(page: Page, server: Record<string, unknown> = SERVER, patchError: unknown = null): Promise<Mocks> {
  const mocks: Mocks = { server: { ...server }, patches: [] };
  const failure = { status: 503, json: { error: { code: "x", message: "x", details: [] } } };
  await page.route("**/api/v1/system", async (route) => {
    const response = await route.fetch();
    const body = (await response.json()) as { memory: Record<string, number> };
    body.memory.total_bytes = 8 * GIB;
    return route.fulfill({ response, json: body });
  });
  await page.route("**/api/v1/servers", (route) =>
    route.fulfill({ json: { items: [mocks.server, OTHER], total: 2, running: 0 } }),
  );
  await page.route(`**/api/v1/servers/${ID}`, (route) => {
    if (route.request().method() !== "PATCH") return route.fallback();
    const body = route.request().postDataJSON() as Record<string, unknown>;
    mocks.patches.push(body);
    if (patchError) return route.fulfill({ status: 409, json: patchError });
    mocks.server = { ...mocks.server, ...body };
    return route.fulfill({ json: mocks.server });
  });
  await page.route(`**/api/v1/servers/${ID}/**`, (route) => {
    const part = new URL(route.request().url()).pathname.split(`/servers/${ID}/`)[1] ?? "";
    if (part === "diagnostics") {
      return route.fulfill({ json: { run: null, source: "none", findings: [], crash_report: null, crash_description: null } });
    }
    if (part === "console/commands") return route.fulfill({ json: { items: [] } });
    if (part === "difficulty" && route.request().method() === "PUT") {
      const body = route.request().postDataJSON() as Record<string, unknown>;
      mocks.patches.push(body);
      mocks.server = { ...mocks.server, ...body };
      return route.fulfill({ json: mocks.server });
    }
    if (part === "recommendations") return route.fulfill({ json: { server_id: ID, lagging: false, items: [] } });
    if (part === "properties") {
      return route.fulfill({ json: { server_id: ID, status: "stopped", exists: false, generated: false, items: [] } });
    }
    return route.fulfill(failure);
  });
  await page.routeWebSocket(/\/ws\/servers\/[^/]+\/console/, (ws) => {
    ws.send(JSON.stringify({ type: "snapshot", run: 1, live: false, source: "memory", after: 0, lines: [] }));
  });
  await page.goto(`/servers/${ID}?onglet=reglages`);
  return mocks;
}

function form(page: Page) {
  return page.getByRole("form", { name: "Configuration du serveur" });
}

test("a stopped server's memory and port are changed, and only what changed is sent", async ({ page }) => {
  const mocks = await open(page);
  const configuration = form(page);

  await expect(configuration.getByLabel("Nom du serveur")).toHaveValue("Survie");
  await expect(configuration.getByText("Aucun changement.")).toBeVisible();
  await configuration.getByLabel("Mémoire maximale (Mo)").fill("4096");
  await configuration.getByLabel("Port").fill("25570");
  await expect(configuration.getByText("2 changements à enregistrer.")).toBeVisible();
  await configuration.getByRole("button", { name: "Enregistrer" }).click();

  await expect(configuration.getByRole("status")).toContainText("Configuration enregistrée");
  expect(mocks.patches).toEqual([{ memory_max_mb: 4096, port: 25570 }]);
  const header = page.getByRole("article", { name: "Serveur Survie" });
  await expect(header.getByText("Vanilla 26.3", { exact: true })).toBeVisible();
  await expect(header.getByText("Port 25570", { exact: true })).toBeVisible();
  await expect(header.getByText("Port 25565", { exact: true })).toHaveCount(0);
  await expect(configuration.getByLabel("Mémoire maximale (Mo)")).toHaveValue("4096");
});

test("values another server or the machine cannot accept are refused before sending", async ({ page }) => {
  const mocks = await open(page);
  const configuration = form(page);

  await configuration.getByLabel("Port").fill("25566");
  await expect(configuration.getByText("Un autre serveur utilise déjà ce port.")).toBeVisible();
  await configuration.getByLabel("Nom du serveur").fill("créatif");
  await expect(configuration.getByText("Un autre serveur porte déjà ce nom.")).toBeVisible();
  await configuration.getByLabel("Mémoire maximale (Mo)").fill("16384");
  await expect(configuration.getByText("Entre 512 et 8192 Mo (mémoire de la machine).")).toBeVisible();
  await expect(configuration.getByRole("button", { name: "Enregistrer" })).toBeDisabled();

  await configuration.getByRole("button", { name: "Annuler les changements" }).click();
  await expect(configuration.getByLabel("Port")).toHaveValue("25565");
  expect(mocks.patches).toEqual([]);
});

test("a running server's configuration is read only", async ({ page }) => {
  await open(page, RUNNING);
  const configuration = form(page);

  await expect(configuration.getByText("Arrêtez le serveur pour modifier le reste de sa configuration")).toBeVisible();
  await expect(configuration.getByLabel("Mémoire maximale (Mo)")).toBeDisabled();
  await expect(configuration.getByRole("button", { name: "Enregistrer" })).toBeDisabled();
});

test("the difficulty of a running server changes at once", async ({ page }) => {
  const mocks = await open(page, RUNNING);
  const configuration = form(page);

  await configuration.getByLabel("Difficulté en jeu").selectOption("hard");

  await expect(configuration.getByText("Difficulté changée en jeu et gardée pour le prochain démarrage.")).toBeVisible();
  expect(mocks.patches).toEqual([{ difficulty: "hard" }]);
  await expect(configuration.getByLabel("Difficulté en jeu")).toHaveValue("hard");
});

test("a refusal from the backend is explained", async ({ page }) => {
  await open(page, SERVER, { error: { code: "port_taken", message: "x", details: [] } });
  const configuration = form(page);

  await configuration.getByLabel("Joueurs maximum").fill("8");
  await configuration.getByRole("button", { name: "Enregistrer" }).click();

  await expect(configuration.getByRole("alert")).toHaveText("Un autre serveur utilise déjà ce port.");
});

test("the Java options can be set back to standard", async ({ page }) => {
  const mocks = await open(page);
  const configuration = form(page);

  const options = configuration.getByLabel("Options Java");
  await expect(options).toHaveValue("optimized");
  await expect(configuration.getByText("Ramasse-miettes G1 réglé pour Minecraft")).toBeVisible();
  await options.selectOption("standard");
  await expect(configuration.getByText("Seulement la mémoire : Java choisit le reste.")).toBeVisible();
  await configuration.getByRole("button", { name: "Enregistrer" }).click();

  await expect(configuration.getByRole("status")).toContainText("Configuration enregistrée");
  expect(mocks.patches).toEqual([{ jvm_profile: "standard" }]);
  await expect(page.getByText("25 · options standard")).toBeVisible();
});

test("the MOTD is edited with & codes and saved with Minecraft's", async ({ page }) => {
  const mocks = await open(page, { ...SERVER, motd: "§6Or\n§aVert" });
  const configuration = form(page);

  await expect(configuration.getByLabel("Ligne 1 du message")).toHaveValue("&6Or");
  await expect(configuration.getByLabel("Ligne 2 du message")).toHaveValue("&aVert");
  await expect(configuration.getByText("Aucun changement.")).toBeVisible();
  await configuration.getByLabel("Ligne 2 du message").fill("&bBleu");
  await configuration.getByRole("button", { name: "Enregistrer" }).click();

  await expect(configuration.getByRole("status")).toContainText("Configuration enregistrée");
  expect(mocks.patches).toEqual([{ motd: "§6Or\n§bBleu" }]);
});

test("the icon card sends a new icon and removes it", async ({ page }) => {
  const PNG = Buffer.from(
    "iVBORw0KGgoAAAANSUhEUgAAAAgAAAAGCAIAAABxZ0isAAAAFElEQVR4nGM8ISfHgA0wYRWlkwQAmxQBECiKgAAAAAAASUVORK5CYII=",
    "base64",
  );
  const mocks = await open(page, { ...SERVER, icon_version: null });
  const methods: string[] = [];
  await page.route(`**/api/v1/servers/${ID}/icon**`, (route) => {
    const method = route.request().method();
    if (method === "GET") return route.fulfill({ body: PNG, contentType: "image/png" });
    methods.push(method);
    if (method === "DELETE") {
      mocks.server = { ...mocks.server, icon_version: null };
      return route.fulfill({ status: 204 });
    }
    mocks.server = { ...mocks.server, icon_version: 7 };
    return route.fulfill({ json: mocks.server });
  });
  const card = page.locator('[data-slot="card"]').filter({ hasText: "Icône du serveur" });

  await card.getByLabel("Image de l'icône").setInputFiles({ name: "logo.png", mimeType: "image/png", buffer: PNG });
  await card.getByRole("button", { name: "Enregistrer l'icône" }).click();
  await expect(card.getByRole("button", { name: "Retirer l'icône" })).toBeVisible();
  await card.getByRole("button", { name: "Retirer l'icône" }).click();

  await expect(card.getByRole("button", { name: "Retirer l'icône" })).toHaveCount(0);
  expect(methods).toEqual(["PUT", "DELETE"]);
  // The icon change refreshes the queries: the real /system call may still be on its way.
  await page.unrouteAll({ behavior: "ignoreErrors" });
});

test("a running server's new icon shows at the next start", async ({ page }) => {
  await open(page, RUNNING);

  const card = page.locator('[data-slot="card"]').filter({ hasText: "Icône du serveur" });
  await expect(card.getByText(/visible dans Minecraft au prochain démarrage/)).toBeVisible();
  await expect(form(page)).toBeVisible(); // the mocked /system has answered before the test ends
});
