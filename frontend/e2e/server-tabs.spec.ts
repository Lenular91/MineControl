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
  for (const section of ["players", "backups", "properties", "plugins", "files"]) {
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
  await expect(tabs.getByRole("tab")).toHaveCount(9);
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
  await page.evaluate(() => { localStorage.setItem("minecontrol.appearance.v1", JSON.stringify({ banner: false })); });
  await page.reload();
  await expect(header).toBeVisible();
  await expect(header.locator('img[src^="/themes/"]')).toHaveCount(0);
});

test("a narrow phone with larger text can reach every Fallen Kingdom tab and the server tools", async ({ page }) => {
  await mockBackend(page);
  const server = { ...SERVER, fallen_kingdom: { combat: "legacy", expected_players: 10, border_side: 1300 } };
  await page.route("**/api/v1/servers", (route) => route.fulfill({ json: { items: [server], total: 1, running: 0 } }));
  await page.addInitScript(() => { localStorage.setItem("minecontrol.appearance.v1", JSON.stringify({ scale: 120 })); });
  await page.setViewportSize({ width: 320, height: 740 });
  await page.goto(`/servers/${ID}`);
  const tabs = page.getByRole("tablist", { name: "Sections du serveur" }).getByRole("tab");
  await expect(tabs).toHaveCount(10);
  expect(await tabs.evaluateAll((nodes) => nodes.every((node) => {
    const rect = node.getBoundingClientRect();
    return rect.left >= 0 && rect.right <= window.innerWidth && node.scrollWidth <= node.clientWidth;
  }))).toBe(true);
  await page.getByRole("link", { name: "Accès et monde" }).click();
  await expect(page.getByText("Jouer avec des amis")).toBeInViewport();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
});
