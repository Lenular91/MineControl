import { expect, test, type Page } from "@playwright/test";

// The backend is mocked; each section answers with an error, enough to tell what was asked.
const ID = "c".repeat(32);

const SERVER = {
  id: ID,
  name: "Onglets",
  software: "paper",
  minecraft_version: "26.3",
  software_build: 12,
  loader_version: null,
  java_major: 25,
  memory_min_mb: 1024,
  memory_max_mb: 2048,
  port: 25565,
  max_players: 10,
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
  vanilla_optimized: false,
  minigames: false,
  fallen_kingdom: null,
  crash_restart: null,
  crash_restart_abandoned: false,
  scheduled_restart_at: null,
};

async function mockBackend(page: Page): Promise<Set<string>> {
  const asked = new Set<string>();
  const failure = { status: 503, json: { error: { code: "x", message: "x", details: [] } } };
  await page.route("**/api/v1/servers", (route) => route.fulfill({ json: { items: [SERVER], total: 1, running: 0 } }));
  await page.route(`**/api/v1/servers/${ID}/**`, (route) => {
    const path = new URL(route.request().url()).pathname.split(`/servers/${ID}/`)[1] ?? "";
    asked.add(path.split("/")[0] ?? path);
    if (path === "console/commands") return route.fulfill({ json: { items: [] } });
    if (path === "diagnostics") {
      return route.fulfill({ json: { run: null, source: "none", findings: [], crash_report: null, crash_description: null } });
    }
    return route.fulfill(failure);
  });
  await page.routeWebSocket(/\/ws\/servers\/[^/]+\/console/, (ws) => {
    ws.send(JSON.stringify({ type: "snapshot", run: 1, live: true, source: "memory", after: 0, lines: [] }));
  });
  return asked;
}

test("the console opens first, and only the open section loads", async ({ page }) => {
  const asked = await mockBackend(page);
  await page.goto(`/servers/${ID}`);

  const tabs = page.getByRole("tablist", { name: "Sections du serveur" });
  await expect(tabs.getByRole("tab", { name: "Console" })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("log")).toBeVisible();
  for (const section of ["players", "worlds", "backups", "properties", "plugins", "files"]) {
    expect(asked.has(section)).toBe(false);
  }

  await tabs.getByRole("tab", { name: "Fichiers" }).click();

  await expect(page).toHaveURL(`/servers/${ID}?onglet=fichiers`);
  await expect(page.getByText("Impossible de lister ce dossier")).toBeVisible();
  expect(asked.has("files")).toBe(true);
  expect(asked.has("plugins")).toBe(false);
});

test("a reload keeps the open section and the server actions available", async ({ page }) => {
  await mockBackend(page);
  await page.goto(`/servers/${ID}?onglet=plugins`);

  await expect(page.getByRole("tab", { name: "Plugins" })).toHaveAttribute("aria-selected", "true");
  await page.reload();
  await expect(page.getByRole("tab", { name: "Plugins" })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("button", { name: "Démarrer" })).toBeVisible();

  await page.getByRole("tab", { name: "Console" }).click();
  await expect(page).toHaveURL(`/servers/${ID}`);
});

test("only a Fallen Kingdom server has the game master's tab", async ({ page }) => {
  await mockBackend(page);
  await page.goto(`/servers/${ID}?onglet=fk`);

  // A classic server: no such tab, the console opens instead.
  await expect(page.getByRole("tab", { name: "Console" })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("tab", { name: "Fallen Kingdom" })).toHaveCount(0);

  const fk = { ...SERVER, fallen_kingdom: { combat: "legacy", expected_players: 10, border_side: 1300 } };
  await page.route("**/api/v1/servers", (route) => route.fulfill({ json: { items: [fk], total: 1, running: 0 } }));
  await page.reload();
  await page.getByRole("tab", { name: "Fallen Kingdom" }).click();
  await expect(page).toHaveURL(`/servers/${ID}?onglet=fk`);
  await expect(page.getByText("Impossible de charger le Fallen Kingdom")).toBeVisible();
});

test("an unknown section falls back to the console", async ({ page }) => {
  await mockBackend(page);
  await page.goto(`/servers/${ID}?onglet=inconnu`);

  await expect(page.getByRole("tab", { name: "Console" })).toHaveAttribute("aria-selected", "true");
});

test("the whole server navigation fits on one line above the console and tools on desktop", async ({ page }) => {
  await mockBackend(page);
  await page.setViewportSize({ width: 1920, height: 1080 });
  await page.goto(`/servers/${ID}`);
  const tabs = page.getByRole("tablist", { name: "Sections du serveur" });
  const header = page.getByRole("article", { name: "Serveur Onglets" });
  await expect(tabs.getByRole("tab")).toHaveCount(10);
  const rows = await tabs.getByRole("tab").evaluateAll((nodes) =>
    new Set(nodes.map((node) => node.getBoundingClientRect().top)).size,
  );
  expect(rows).toBe(1);
  const box = await tabs.boundingBox();
  const tools = await page.getByRole("complementary", { name: "Outils du serveur" }).boundingBox();
  const start = await header.getByRole("button", { name: "Démarrer" }).boundingBox();
  expect(box && tools && start && start.y < box.y && box.y + box.height <= tools.y).toBe(true);
  expect(box && tools && box.x + box.width >= tools.x + tools.width - 1).toBe(true);
  await expect(header.locator('img[src^="/themes/"]')).toHaveCount(1);
  await page.evaluate(() => { localStorage.setItem("minecontrol.appearance.v2", JSON.stringify({ banner: false })); });
  await page.reload();
  await expect(header).toBeVisible();
  await expect(header.locator('img[src^="/themes/"]')).toHaveCount(0);
});

test("moving straight from one server to another leaves nothing of the first", async ({ page }) => {
  await mockBackend(page);
  const second = { ...SERVER, id: "d".repeat(32), name: "Second" };
  await page.route("**/api/v1/servers", (route) => route.fulfill({ json: { items: [SERVER, second], total: 2, running: 0 } }));
  await page.goto(`/servers/${ID}`);
  const title = page.getByRole("heading", { level: 1 });
  await expect(title).toHaveText("Onglets");
  // As the browser does when a further page of its history is picked: no other page in between.
  await page.evaluate((id) => {
    history.pushState({ idx: 1 }, "", `/servers/${id}`);
    dispatchEvent(new PopStateEvent("popstate", { state: { idx: 1 } }));
  }, second.id);
  await expect(page.getByRole("heading", { level: 1, name: "Second" })).toBeVisible();
  await expect(title).toHaveCount(1);
});

test("a narrow phone with larger text can reach every Fallen Kingdom tab and the server tools", async ({ page }) => {
  await mockBackend(page);
  const server = { ...SERVER, fallen_kingdom: { combat: "legacy", expected_players: 10, border_side: 1300 } };
  await page.route("**/api/v1/servers", (route) => route.fulfill({ json: { items: [server], total: 1, running: 0 } }));
  await page.addInitScript(() => { localStorage.setItem("minecontrol.appearance.v2", JSON.stringify({ scale: 120 })); });
  await page.setViewportSize({ width: 320, height: 740 });
  await page.goto(`/servers/${ID}`);
  const tabs = page.getByRole("tablist", { name: "Sections du serveur" }).getByRole("tab");
  await expect(tabs).toHaveCount(11);
  expect(await tabs.evaluateAll((nodes) => nodes.every((node) => {
    const rect = node.getBoundingClientRect();
    return rect.left >= 0 && rect.right <= window.innerWidth && node.scrollWidth <= node.clientWidth;
  }))).toBe(true);
  await page.getByRole("link", { name: "Accès et monde" }).click();
  await expect(page.getByText("Jouer avec des amis")).toBeInViewport();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
});

const worldsPath = `/servers/${ID}?onglet=mondes`;
const worldsApi = `**/api/v1/servers/${ID}/worlds`;

function world(name: string) {
  return { name, modified_at: "2026-12-19T13:00:00Z", nether: true, end: true };
}

test("duplicating keeps the current world until an explicit, confirmed switch", async ({ page }) => {
  await mockBackend(page);
  const library = { current: "Survie", worlds: [world("Survie")], busy: false, pregen_pending: false };
  const writes: unknown[] = [];
  await page.route(worldsApi, (route) => route.fulfill({ json: library }));
  await page.route(`${worldsApi}/duplicate`, (route) => {
    writes.push([route.request().method(), route.request().postDataJSON()]);
    library.worlds.push(world("Copie"));
    return route.fulfill({ status: 201, json: { name: "Copie", ignored_files: 0 } });
  });
  await page.route(`${worldsApi}/current`, (route) => {
    writes.push([route.request().method(), route.request().postDataJSON()]);
    library.current = "Copie";
    return route.fulfill({ status: 204 });
  });
  await page.goto(worldsPath);
  const selected = page.getByRole("article", { name: "Monde sélectionné" });
  await expect(selected).toContainText("Nether");
  await selected.getByRole("button", { name: "Dupliquer" }).click();
  const name = page.getByLabel("Nom du nouveau monde");
  await expect(name).toHaveValue("Survie - Copie");
  await name.fill("SURVIE");
  await expect(page.getByText("Un monde porte déjà ce nom.")).toBeVisible();
  const duplicate = page.getByRole("button", { name: "Créer la copie" });
  await expect(duplicate).toBeDisabled();
  await name.fill("Copie");
  await duplicate.click();
  await expect(page.getByText(/Copie « Copie » créée/)).toBeVisible();
  await expect(selected).toContainText("Survie");
  const use = page.getByRole("button", { name: "Utiliser", exact: true });
  await use.click();
  await expect(page.getByRole("dialog")).toContainText("L’ancien dossier sera conservé");
  await page.getByRole("button", { name: "Annuler" }).click();
  await expect(use).toBeFocused();
  expect(writes).toEqual([["POST", { source: "Survie", name: "Copie" }]]);
  await use.click();
  await page.getByRole("button", { name: "Utiliser ce monde" }).click();
  await expect(selected).toContainText("Copie");
  expect(writes[1]).toEqual(["PUT", { name: "Copie", expected_current: "Survie" }]);
  await expect(page.getByRole("heading", { name: "Survie" })).toBeVisible();
});

test("mobile ZIP import reserves the ungenerated world, reports errors and keeps the original selection", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await page.addInitScript(() => { localStorage.setItem("minecontrol.appearance.v2", JSON.stringify({ scale: 120 })); });
  await mockBackend(page);
  const worlds: ReturnType<typeof world>[] = [];
  const uploads: unknown[] = [];
  await page.route(worldsApi, (route) => route.fulfill({ json: { current: "world", worlds, busy: false, pregen_pending: false } }));
  await page.route(`${worldsApi}/import?*`, (route) => {
    const req = route.request();
    uploads.push([req.method(), Object.fromEntries(new URL(req.url()).searchParams), req.postDataBuffer()?.toString()]);
    if (uploads.length === 1) {
      return route.fulfill({ status: 422, json: { error: { code: "invalid_world_zip", message: "Invalid ZIP", details: [] } } });
    }
    worlds.push(world("Mon île"));
    return route.fulfill({ status: 201, json: { name: "Mon île", ignored_files: 2 } });
  });
  await page.goto(worldsPath);
  await expect(page.getByText(/Aucun fichier level.dat/)).toBeVisible();
  await page.getByRole("button", { name: "Importer une carte" }).click();
  const file = page.getByLabel("Carte au format ZIP");
  const submit = page.getByRole("button", { name: "Importer", exact: true });
  await file.setInputFiles({ name: "world.zip", mimeType: "application/zip", buffer: Buffer.from("bad") });
  await expect(page.getByLabel("Nom du nouveau monde")).toHaveValue("world (2)");
  await submit.click();
  await expect(page.getByRole("dialog")).toContainText("Choisissez un ZIP de monde Java valide");
  await file.setInputFiles({ name: "Mon île.zip", mimeType: "application/zip", buffer: Buffer.from("data") });
  await submit.click();
  await expect(page.getByText(/2 fichiers ignorés/)).toBeVisible();
  expect(uploads[1]).toEqual(["POST", { name: "Mon île", size: "4" }, "data"]);
  await expect(page.getByRole("article", { name: "Monde sélectionné" })).toContainText("world");
  await expect(page.getByRole("heading", { name: "Mon île" })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
});

test("world actions are read-only while running and selection waits for pre-generation", async ({ page }) => {
  await mockBackend(page);
  const library = { current: "A", worlds: [world("A"), world("B")], busy: false, pregen_pending: true };
  await page.route(worldsApi, (route) => route.fulfill({ json: library }));
  await page.goto(worldsPath);
  const use = page.getByRole("button", { name: "Utiliser", exact: true });
  const create = page.getByRole("button", { name: "Importer une carte" });
  await expect(use).toBeDisabled();
  await expect(create).toBeEnabled();
  await expect(page.getByText(/Terminez la pré-génération/)).toBeVisible();
  await page.route("**/api/v1/servers", (route) => route.fulfill({
    json: { items: [{ ...SERVER, running: true, status: "running" }], total: 1, running: 1 },
  }));
  library.pregen_pending = false;
  await page.reload();
  await expect(page.getByText(/Arrêtez le serveur pour importer/)).toBeVisible();
  await expect(use).toBeDisabled();
  await expect(create).toBeDisabled();
  await expect(page.getByRole("button", { name: "Dupliquer" }).first()).toBeDisabled();
});
