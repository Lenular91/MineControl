import { expect, test, type Page } from "@playwright/test";

// Sharing a modded server's mods with its players (ADR 0037). The backend is mocked.
const ID = "d".repeat(32);

function server(software: string) {
  return {
    id: ID,
    name: "Amis",
    software,
    minecraft_version: "1.21.1",
    software_build: software === "paper" ? 120 : null,
    loader_version: software === "paper" ? null : "21.1.77",
    java_major: 21,
    memory_min_mb: 2048,
    memory_max_mb: 4096,
    port: 25570,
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
}

function item(fileName: string, name: string, side: string, overrides: Record<string, unknown> = {}) {
  const included = side !== "server_only";
  return {
    file_name: fileName,
    name,
    size: 2 * 1024 * 1024,
    source: "modrinth",
    side,
    included,
    locked: side === "required" || side === "players_first",
    ...overrides,
  };
}

const VIEW = {
  minecraft: "1.21.1",
  software: "neoforge",
  loader_version: "21.1.77",
  modrinth_reachable: true,
  overrides_bytes: 0,
  items: [
    item("jei.jar", "Just Enough Items", "required"),
    item("map.jar", "Xaero's Minimap", "optional"),
    item("mine.jar", "My Mod", "unknown", { source: "by_hand", size: 4 * 1024 * 1024 }),
    item("lithium.jar", "Lithium", "server_only"),
  ],
};

interface Call {
  method: string;
  body: unknown;
}

async function mockBackend(page: Page, software = "neoforge", view: unknown = VIEW, modpack: unknown = null) {
  const calls: Call[] = [];
  const failure = { status: 503, json: { error: { code: "x", message: "x", details: [] } } };
  let job: unknown = null;
  await page.route("**/api/v1/servers", (route) =>
    route.fulfill({ json: { items: [server(software)], total: 1, running: 0 } }),
  );
  for (const part of ["metrics", "players", "backups", "properties", "recommendations", "files"]) {
    await page.route(`**/api/v1/servers/${ID}/${part}**`, (route) => route.fulfill(failure));
  }
  await page.route(`**/api/v1/servers/${ID}/diagnostics`, (route) =>
    route.fulfill({ json: { run: null, source: "none", findings: [], crash_report: null, crash_description: null } }),
  );
  await page.route(`**/api/v1/servers/${ID}/console/commands`, (route) => route.fulfill({ json: { items: [] } }));
  await page.routeWebSocket(/\/ws\/servers\/[^/]+\/console/, (ws) => {
    ws.send(JSON.stringify({ type: "snapshot", run: 1, live: true, source: "memory", after: 0, lines: [] }));
  });
  for (const kind of ["mods", "plugins"]) {
    await page.route(`**/api/v1/servers/${ID}/${kind}**`, (route) => {
      const path = new URL(route.request().url()).pathname.split(`/${kind}`)[1] ?? "";
      if (path === "/players") return route.fulfill({ json: { items: {}, error_code: null } });
      return route.fulfill({ json: { server_id: ID, supported: true, status: "stopped", items: [] } });
    });
  }
  await page.route(`**/api/v1/servers/${ID}/modpack**`, (route) =>
    modpack === null
      ? route.fulfill({ status: 404, json: { error: { code: "server_has_no_modpack", message: "x", details: [] } } })
      : route.fulfill({ json: modpack }),
  );
  await page.route(`**/api/v1/servers/${ID}/share**`, (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname.split("/share")[1] ?? "";
    if (path === "/job") return route.fulfill({ json: job });
    if (path === "" && request.method() === "POST") {
      const body = request.postDataJSON() as { format: string };
      calls.push({ method: "POST", body });
      job = {
        server_id: ID,
        format: body.format,
        phase: "done",
        done_bytes: 10,
        total_bytes: 10,
        file_name: `Amis-mods.${body.format}`,
        error_code: null,
        error_message: null,
        started_at: "2026-12-10T10:00:00Z",
      };
      return route.fulfill({ status: 202, json: job });
    }
    if (path === "") return route.fulfill({ json: view });
    return route.fulfill(failure);
  });
  return calls;
}

async function openShare(page: Page) {
  await page.goto(`/servers/${ID}?onglet=mods`);
  await page.getByRole("button", { name: "Partager avec les joueurs" }).click();
  return page.getByRole("group", { name: "Partager les mods avec les joueurs" });
}

test("lists the mods the players need", async ({ page }) => {
  await mockBackend(page);
  const share = await openShare(page);

  await expect(share.getByText("Minecraft 1.21.1 · NeoForge 21.1.77")).toBeVisible();
  const required = share.getByRole("checkbox", { name: "Just Enough Items" });
  await expect(required).toBeChecked();
  await expect(required).toBeDisabled();
  await expect(share.getByRole("checkbox", { name: "Xaero's Minimap" })).toBeEnabled();
  await expect(share.getByText("Ajouté à la main : joint au fichier (4,0 Mo)")).toBeVisible();
  await expect(share.getByRole("checkbox", { name: "Lithium" })).toHaveCount(0);
  await expect(share.getByText("Serveur seulement (non inclus)")).toBeVisible();
});

test("an unchecked mod is left out of the file", async ({ page }) => {
  const calls = await mockBackend(page);
  const share = await openShare(page);

  await share.getByRole("checkbox", { name: "Xaero's Minimap" }).uncheck();
  await share.getByRole("button", { name: /Pack pour launcher/ }).click();

  await expect.poll(() => calls.length).toBe(1);
  expect(calls[0]?.body).toEqual({ format: "mrpack", excluded: ["map.jar"] });
  await expect(share.getByRole("link", { name: "Télécharger Amis-mods.mrpack" })).toHaveAttribute(
    "href",
    `/api/v1/servers/${ID}/share/file`,
  );
});

test("a file over 10 MB is flagged for Discord", async ({ page }) => {
  const big = item("big.jar", "Big", "optional", { size: 20 * 1024 * 1024 });
  await mockBackend(page, "neoforge", { ...VIEW, items: [...VIEW.items, big] });
  const share = await openShare(page);

  // The .zip holds 28 MB; the .mrpack only joins My Mod (4 MB).
  await expect(share.getByText(/Plus de 10 Mo : Discord le refusera/)).toHaveCount(1);
  await share.getByRole("checkbox", { name: "Big" }).uncheck();
  await expect(share.getByText(/Plus de 10 Mo/)).toHaveCount(0);
});

test("without Modrinth nothing is left out automatically", async ({ page }) => {
  await mockBackend(page, "neoforge", { ...VIEW, modrinth_reachable: false });
  const share = await openShare(page);

  await expect(share.getByText(/Modrinth ne répond pas/)).toBeVisible();
});

test("a server whose players have nothing to install says so", async ({ page }) => {
  await mockBackend(page, "neoforge", { ...VIEW, items: [item("lithium.jar", "Lithium", "server_only")] });
  const share = await openShare(page);

  await expect(share.getByText("Les joueurs n'ont rien à installer.")).toBeVisible();
});

test("a Paper server has nothing to share", async ({ page }) => {
  await mockBackend(page, "paper");
  await page.goto(`/servers/${ID}?onglet=plugins`);
  await expect(page.getByRole("tabpanel", { name: "Plugins" })).toBeVisible();

  await expect(page.getByRole("button", { name: "Partager avec les joueurs" })).toHaveCount(0);
});

test("the modpack card's players' pack opens the share", async ({ page }) => {
  await mockBackend(page, "neoforge", VIEW, {
    server_id: ID,
    origin: "modrinth",
    project_id: "1KVo5zza",
    version_id: "pack0001",
    name: "Pack",
    version: "1.0",
    minecraft_version: "1.21.1",
    loader_version: "21.1.77",
    file_name: "Pack 1.0.mrpack",
    installed: true,
    files: 4,
    overrides: 0,
    page_url: "https://modrinth.com/modpack/1KVo5zza",
    version_url: "https://modrinth.com/modpack/1KVo5zza/version/pack0001",
    download_url: `/api/v1/servers/${ID}/modpack/file`,
    file_size: 4096,
  });
  await page.goto(`/servers/${ID}?onglet=mods`);

  await page
    .getByRole("region", { name: "Pack des joueurs" })
    .getByRole("button", { name: "Préparer les mods des joueurs" })
    .click();

  await expect(page.getByRole("group", { name: "Partager les mods avec les joueurs" })).toBeVisible();
});
