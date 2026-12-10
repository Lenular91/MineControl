import { expect, test } from "@playwright/test";

// The logos (ADR 0036): MineControl's, and each server software's.

test("the menu shows the MineControl logo", async ({ page }) => {
  await page.goto("/");

  await expect(page.locator('[data-logo="minecontrol"]').first()).toBeVisible();
});

test("the favicon is the MineControl logo", async ({ request }) => {
  const response = await request.get("/favicon.svg");

  expect(response.ok()).toBe(true);
  expect(await response.text()).toContain("27.5 9.4v13.2");
});

const SOFTWARE = ["vanilla", "paper", "fabric", "neoforge", "forge"] as const;

function server(software: string, index: number) {
  return {
    id: String(index).repeat(32),
    name: `Serveur ${software}`,
    software,
    minecraft_version: "1.21.4",
    software_build: null,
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
    running: software === "forge",
    status: software === "forge" ? "running" : "stopped",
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

async function servers(page: import("@playwright/test").Page) {
  const items = [...SOFTWARE.map((software, index) => server(software, index + 1)), { ...server("vanilla", 6), name: "Autre" }];
  await page.route("**/api/v1/servers", (route) => route.fulfill({ json: { items, total: items.length, running: 1 } }));
  await page.route("**/api/v1/servers/*/metrics**", (route) => route.fulfill({ status: 503, json: { error: { code: "x", message: "x", details: [] } } }));
  await page.goto("/servers");
  await expect(page.getByRole("article", { name: "Serveur Serveur forge" })).toBeVisible();
}

test("each server shows its software logo", async ({ page }) => {
  await servers(page);

  const files = { paper: "/logos/paper.svg", fabric: "/logos/fabric.png", neoforge: "/logos/neoforge.png", forge: "/logos/forge.png" };
  for (const [software, file] of Object.entries(files)) {
    await expect(page.locator(`[data-logo="${software}"] img`).first()).toHaveAttribute("src", file);
  }
  await expect(page.locator('[data-logo="vanilla"] svg').first()).toBeVisible();
});

test("official logos are never distorted", async ({ page }) => {
  await servers(page);

  const styles = await page.locator("[data-logo] img").evaluateAll((images) =>
    images.map((image) => {
      const style = getComputedStyle(image);
      return { fit: style.objectFit, filter: style.filter };
    }),
  );
  expect(styles.length).toBe(4);
  for (const style of styles) expect(style).toEqual({ fit: "contain", filter: "none" });
});

test("a running server's logo glows", async ({ page }) => {
  await servers(page);

  await expect(page.locator("[data-logo][data-running]")).toHaveCount(1);
  await expect(page.locator('[data-logo="forge"][data-running]')).toHaveCount(1);
});

test("two logos keep their own gradients", async ({ page }) => {
  await servers(page);

  const ids = await page.locator("[data-logo] linearGradient").evaluateAll((nodes) => nodes.map((node) => node.id));
  expect(ids.length).toBeGreaterThan(3);
  expect(new Set(ids).size).toBe(ids.length);
});

test("logo files are served", async ({ request }) => {
  for (const file of ["paper.svg", "fabric.png", "neoforge.png", "forge.png"]) {
    expect((await request.get(`/logos/${file}`)).ok(), file).toBe(true);
  }
});
