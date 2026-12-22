import { expect, test, type Page } from "@playwright/test";

// Hanami, the default theme (ADR 0057): its scene, its letters, and one lantern per server.
// The servers are mocked: a lantern must follow the state the backend gives, nothing else.

function server(index: number, status: string) {
  return {
    id: String(index).padStart(32, "0"),
    name: `Serveur ${String(index)}`,
    software: "paper",
    minecraft_version: "1.21.4",
    software_build: 12,
    loader_version: null,
    java_major: 21,
    memory_min_mb: 1024,
    memory_max_mb: 2048,
    port: 25565 + index,
    max_players: 20,
    gamemode: "survival",
    difficulty: "normal",
    motd: "Salut",
    jvm_profile: "optimized",
    install_state: "installed",
    eula_accepted_at: "2026-12-04T18:00:00Z",
    running: status === "running",
    status,
    process: null,
    created_at: "2026-12-04T17:00:00Z",
    updated_at: "2026-12-04T17:00:00Z",
    reliability: { restart_on_crash: false, daily_restart_time: null, start_with_app: false },
    open_to_friends: false,
    crash_restart: null,
    crash_restart_abandoned: false,
    scheduled_restart_at: null,
  };
}

async function openDashboard(page: Page, states: string[], appearance = {}) {
  const items = states.map((status, index) => server(index + 1, status));
  const running = states.filter((status) => status === "running").length;
  await page.route("**/api/v1/servers", (route) => route.fulfill({ json: { items, total: items.length, running } }));
  await page.route("**/api/v1/servers/*/metrics**", (route) =>
    route.fulfill({ status: 503, json: { error: { code: "x", message: "x", details: [] } } }));
  await page.addInitScript((saved) => { localStorage.setItem("minecontrol.appearance.v2", saved); }, JSON.stringify(appearance));
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Tableau de bord" })).toBeVisible();
  if (states.length > 0) await expect(page.getByRole("list", { name: "État des serveurs" })).toBeVisible();
}

const lights = (page: Page) => page.locator("[data-light]").evaluateAll((nodes) =>
  nodes.map((node) => Number(node.getAttribute("data-light"))));

test("a first visit opens in Hanami, and the other themes stay one click away", async ({ page }) => {
  await page.goto("/");
  const html = page.locator("html");
  await expect(html).toHaveAttribute("data-theme", "sakura");
  await expect(html).toHaveAttribute("data-accent", "pink");
  await expect(page.locator('main img[src="/themes/sakura.png"]')).toBeVisible();

  await page.goto("/settings");
  await expect(page.getByRole("radio", { name: "Hanami" })).toBeChecked();
  for (const [name, theme] of [["Crépuscule", "dusk"], ["Boréal", "aurora"], ["Obsidienne", "obsidian"]] as const) {
    await page.getByText(name, { exact: true }).click();
    await expect(html).toHaveAttribute("data-theme", theme);
  }
  await page.getByText("Crépuscule", { exact: true }).click();
  await page.reload();
  await expect(html).toHaveAttribute("data-theme", "dusk");
  await expect(page.getByRole("radio", { name: "Crépuscule" })).toBeChecked();
});

test("titles use the letters of Hanami, and Windows' own in the other themes", async ({ page }) => {
  const family = () => page.getByRole("heading", { level: 1 }).evaluate((title) => getComputedStyle(title).fontFamily);
  await openDashboard(page, []);
  expect(await family()).toMatch(/^"Kaisei Tokumin"/);
  // Loaded from MineControl itself: a missing file would silently fall back to another font.
  expect(await page.evaluate(async () => (await document.fonts.load('700 30px "Kaisei Tokumin"')).map((font) => font.status))).toEqual(["loaded"]);

  await page.evaluate(() => { document.documentElement.dataset.theme = "dusk"; });
  expect(await family()).toMatch(/^"Segoe UI/);
});

test("the dashboard hangs one lantern per server, lit by its real state", async ({ page }) => {
  await openDashboard(page, ["running", "stopped", "starting", "stopping"]);

  await expect(page.locator('[data-lanterns="4"]')).toBeVisible();
  expect(await lights(page)).toEqual([1, 0, 0.45, 0.45]);
});

test("past the length of the rope, the lit lanterns come first", async ({ page }) => {
  await openDashboard(page, [...Array<string>(9).fill("stopped"), "running", "starting"]);

  await expect(page.locator('[data-lanterns="8"]')).toBeVisible();
  expect(await lights(page)).toEqual([1, 0.45, 0, 0, 0, 0, 0, 0]);
});

test("without a server there is no rope, and a phone keeps the scene clear", async ({ page }) => {
  await openDashboard(page, []);
  await expect(page.locator("[data-lanterns]")).toHaveCount(0);

  await page.unrouteAll({ behavior: "ignoreErrors" });
  await page.setViewportSize({ width: 390, height: 844 });
  await openDashboard(page, ["running"]);
  await expect(page.locator("[data-lanterns]")).toBeHidden();
});

test("the other themes have neither lanterns nor petals", async ({ page }) => {
  await openDashboard(page, ["running"], { theme: "aurora" });

  await expect(page.locator('main img[src="/themes/aurora.png"]').first()).toBeVisible();
  await expect(page.locator("[data-lanterns], .mc-petal")).toHaveCount(0);
});

test("petals fall once, and never when animations are reduced", async ({ page }) => {
  await openDashboard(page, ["running"]);
  const petals = page.locator(".mc-petal");
  await expect(petals).toHaveCount(12);
  expect(await petals.evaluateAll((nodes) => nodes.every((node) => getComputedStyle(node).animationIterationCount === "2"))).toBe(true);

  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.reload();
  await expect(page.locator('[data-lanterns="1"]')).toBeVisible();
  await expect(petals).toHaveCount(0);
});
