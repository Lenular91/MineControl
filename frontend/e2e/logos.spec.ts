import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

// The logos: MineControl's (ADR 0057), and each server software's (ADR 0036).

async function faviconAddress(page: Page) {
  return (await page.locator('link[rel="icon"]').getAttribute("href")) ?? "";
}

async function faviconDrawing(page: Page, request: APIRequestContext) {
  return (await request.get(await faviconAddress(page))).text();
}

test("the menu shows the MineControl logo", async ({ page }) => {
  await page.goto("/");

  await expect(page.locator('[data-logo="minecontrol"]').first()).toBeVisible();
});

// Firefox does not ask again for an icon whose address did not change: after a
// new logo, the tab kept the old one until the user pressed Ctrl+F5.
test("a new favicon has a new address", async ({ page, request }) => {
  await page.goto("/");
  const address = await faviconAddress(page);

  expect(address).toMatch(/^\/assets\/favicon-[\w-]{8}\.svg$/);
  const icon = await request.get(address);
  expect(icon.headers()["content-type"]).toContain("image/svg+xml");
  expect(await icon.text()).toContain("<svg");
});

test("the MineControl logo has no background tile", async ({ page, request }) => {
  await page.goto("/");

  await expect(page.locator('[data-logo="minecontrol"] rect[width="32"]')).toHaveCount(0);
  expect(await faviconDrawing(page, request)).not.toContain('width="32"');
});

test("the favicon is the same drawing as the MineControl logo", async ({ page, request }) => {
  await page.goto("/");
  const favicon = await faviconDrawing(page, request);
  const drawing = await page.locator('[data-logo="minecontrol"]').first().locator("path")
    .evaluateAll((paths) => paths.map((path) => path.getAttribute("d") ?? ""));

  expect(drawing.length).toBeGreaterThan(5);
  for (const path of drawing) expect(favicon).toContain(`d="${path}"`);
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

test("every logo fills its square tile", async ({ page }) => {
  await servers(page);

  const boxes = await page.locator("[data-logo]:not([data-logo=minecontrol])").evaluateAll((tiles) =>
    tiles.map((tile) => {
      const outer = tile.getBoundingClientRect();
      const inner = tile.querySelector("img, svg")?.getBoundingClientRect().width ?? 0;
      return { logo: tile.getAttribute("data-logo"), width: outer.width, height: outer.height, fill: inner / outer.width };
    }),
  );
  expect(boxes.length).toBe(6);
  for (const box of boxes) {
    expect(box.width, box.logo ?? "").toBe(32);
    expect(box.height, box.logo ?? "").toBe(32);
    expect(box.fill, box.logo ?? "").toBeGreaterThanOrEqual(0.75);
  }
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
