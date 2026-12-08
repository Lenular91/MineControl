import { expect, test, type Page } from "@playwright/test";

// The backend is mocked: a Fabric server made from a Modrinth modpack.
const ID = "e".repeat(32);

const SERVER = {
  id: ID,
  name: "Pack",
  software: "fabric",
  minecraft_version: "1.21.4",
  software_build: null,
  loader_version: "0.16.10",
  java_major: 21,
  memory_min_mb: 2048,
  memory_max_mb: 4096,
  port: 25569,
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

const MODPACK = {
  server_id: ID,
  origin: "modrinth",
  project_id: "1KVo5zza",
  version_id: "pack0001",
  name: "Fabulously Optimized",
  version: "6.4.0",
  minecraft_version: "1.21.4",
  loader_version: "0.16.10",
  file_name: "Fabulously Optimized 6.4.0.mrpack",
  installed: true,
  files: 42,
  overrides: 3,
  page_url: "https://modrinth.com/modpack/1KVo5zza",
  version_url: "https://modrinth.com/modpack/1KVo5zza/version/pack0001",
  download_url: `/api/v1/servers/${ID}/modpack/file`,
  file_size: 61_440,
};

const PLAN = {
  name: "Fabulously Optimized",
  version_from: "6.4.0",
  version_to: "6.5.0",
  loader_from: "0.16.10",
  loader_to: "0.16.14",
  changes: [
    { path: "mods/sodium-0.6.jar", kind: "update", override: false },
    { path: "mods/entityculling.jar", kind: "add", override: false },
    { path: "mods/old.jar", kind: "remove", override: false },
  ],
  kept: [{ path: "config/lithium.properties", reason: "modified" }],
  settings: ["view-distance"],
  download_bytes: 3_500_000,
};

function mod(fileName: string, name: string, fromModpack: boolean) {
  return {
    file_name: fileName,
    enabled: true,
    size: 2_400_000,
    modified: "2026-12-01T10:00:00Z",
    name,
    version: null,
    description: null,
    authors: [],
    website: null,
    api_version: null,
    depend: [],
    soft_depend: [],
    paper_plugin: false,
    problem: null,
    missing_dependencies: [],
    duplicate: false,
    origin: null,
    mod_id: null,
    client_only: false,
    from_modpack: fromModpack,
  };
}

function job(phase: string) {
  return {
    server_id: ID,
    phase,
    downloaded_bytes: phase === "done" ? 3_500_000 : 0,
    total_bytes: 3_500_000,
    error_code: null,
    error_message: null,
    started_at: "2026-12-06T10:00:00Z",
  };
}

interface Call {
  method: string;
  path: string;
  body: unknown;
}

async function mockBackend(page: Page, server: Record<string, unknown> = SERVER, modpack: unknown = MODPACK) {
  const calls: Call[] = [];
  const failure = { status: 503, json: { error: { code: "x", message: "x", details: [] } } };
  let installPolls: string[] = ["done"];
  await page.route("**/api/v1/servers", (route) => route.fulfill({ json: { items: [server], total: 1, running: 0 } }));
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
  await page.route(`**/api/v1/servers/${ID}/mods**`, (route) => {
    const path = new URL(route.request().url()).pathname.split("/mods")[1] ?? "";
    if (path === "/players") return route.fulfill({ json: { items: {}, error_code: null } });
    return route.fulfill({
      json: {
        server_id: ID,
        supported: true,
        status: "stopped",
        items: [mod("sodium-0.6.jar", "Sodium", true), mod("handmade.jar", "Handmade", false)],
      },
    });
  });
  await page.route(`**/api/v1/servers/${ID}/install`, (route) =>
    route.fulfill({ json: job(installPolls.length > 1 ? (installPolls.shift() ?? "done") : (installPolls[0] ?? "done")) }),
  );
  await page.route(`**/api/v1/servers/${ID}/modpack**`, (route) => {
    const request = route.request();
    const method = request.method();
    const path = new URL(request.url()).pathname.split("/modpack")[1] ?? "";
    calls.push({ method, path, body: method === "POST" ? (request.postDataJSON() as unknown) : null });
    if (path === "" && modpack === null) {
      return route.fulfill({
        status: 404,
        json: { error: { code: "server_has_no_modpack", message: "No modpack.", details: [] } },
      });
    }
    if (path === "") return route.fulfill({ json: modpack });
    if (path === "/plan") return route.fulfill({ json: PLAN });
    if (path === "/update") {
      installPolls = ["backing_up", "downloading", "done"];
      return route.fulfill({ status: 202, json: job("backing_up") });
    }
    return route.fulfill(failure);
  });
  await page.route("**/api/v1/modpacks/**", (route) => {
    const request = route.request();
    const method = request.method();
    const path = new URL(request.url()).pathname.replace("/api/v1/modpacks", "");
    calls.push({ method, path, body: null });
    if (path === "/catalog/1KVo5zza/versions") {
      return route.fulfill({
        json: {
          project_id: "1KVo5zza",
          items: [
            {
              project_id: "1KVo5zza",
              version_id: "pack0002",
              name: "6.5.0",
              channel: "release",
              published: "2026-12-01T10:00:00Z",
              game_versions: ["1.21.4"],
              loaders: ["fabric"],
              installable: true,
              size_bytes: 62_000,
            },
            {
              project_id: "1KVo5zza",
              version_id: "pack0001",
              name: "6.4.0",
              channel: "release",
              published: "2026-11-01T10:00:00Z",
              game_versions: ["1.21.4"],
              loaders: ["fabric"],
              installable: true,
              size_bytes: 61_440,
            },
          ],
        },
      });
    }
    if (path.endsWith("/download")) {
      return route.fulfill({
        json: {
          upload_id: "a".repeat(32),
          origin: "modrinth",
          project_id: "1KVo5zza",
          version_id: "pack0002",
          file_name: "Fabulously Optimized 6.5.0.mrpack",
          name: "Fabulously Optimized",
          version: "6.5.0",
          summary: null,
          minecraft_version: "1.21.4",
          loader: "fabric",
          loader_version: "0.16.14",
          files: 43,
          download_bytes: 3_500_000,
          client_only: 0,
          overrides: 3,
          settings: ["view-distance"],
        },
      });
    }
    if (method === "DELETE") return route.fulfill({ status: 204 });
    return route.fulfill(failure);
  });
  return calls;
}

test("shows the server's modpack, its players' pack and the mods it put there", async ({ page }) => {
  await mockBackend(page);
  await page.goto(`/servers/${ID}?onglet=mods`);

  await expect(page.getByText("Fabulously Optimized", { exact: true })).toBeVisible();
  await expect(page.getByText("Minecraft 1.21.4 · Fabric 0.16.10", { exact: false })).toBeVisible();
  await expect(page.getByRole("link", { name: "Page sur Modrinth" })).toHaveAttribute("href", MODPACK.page_url);
  await expect(page.getByRole("link", { name: "Cette version" })).toHaveAttribute("href", MODPACK.version_url);
  const pack = page.getByRole("link", { name: "Télécharger le pack (60,0 Ko)" });
  await expect(pack).toHaveAttribute("href", MODPACK.download_url);
  await expect(pack).toHaveAttribute("download", MODPACK.file_name);
  const list = page.getByRole("list", { name: "Mods installés" });
  await expect(list.getByRole("listitem", { name: "Sodium" }).getByText("Du modpack")).toBeVisible();
  await expect(list.getByRole("listitem", { name: "Handmade" }).getByText("Ajouté à la main")).toBeVisible();
});

test("updates the modpack after showing what changes", async ({ page }) => {
  const calls = await mockBackend(page);
  await page.goto(`/servers/${ID}?onglet=mods`);

  await page.getByRole("button", { name: "Mettre à jour le modpack…" }).click();
  const versions = page.getByRole("dialog", { name: "Versions de Fabulously Optimized" });
  await expect(versions.getByText("Version actuelle")).toBeVisible();
  await versions.getByRole("button", { name: "Choisir la version 6.5.0" }).click();

  const plan = page.getByRole("dialog", { name: "Mettre à jour Fabulously Optimized" });
  await expect(plan.getByText("Fabric 0.16.10 → 0.16.14", { exact: false })).toBeVisible();
  await expect(plan.getByRole("list", { name: "Ajoutés" })).toContainText("mods/entityculling.jar");
  await expect(plan.getByRole("list", { name: "Mis à jour" })).toContainText("mods/sodium-0.6.jar");
  await expect(plan.getByRole("list", { name: "Retirés" })).toContainText("mods/old.jar");
  await expect(plan.getByRole("list", { name: "Vos changements gardés" })).toContainText(
    "config/lithium.properties — modifié par vous : gardé tel quel",
  );
  await expect(plan.getByText("view-distance")).toBeVisible();
  await plan.getByRole("button", { name: "Sauvegarder puis mettre à jour" }).click();

  await expect(plan).toHaveCount(0);
  await expect(page.getByText("Modpack mis à jour.", { exact: false })).toBeVisible({ timeout: 10_000 });
  const body = { upload_id: "a".repeat(32) };
  expect(calls.find((call) => call.path === "/plan")?.body).toEqual(body);
  expect(calls.find((call) => call.path === "/update")?.body).toEqual(body);
  expect(calls.some((call) => call.method === "DELETE")).toBe(false);
});

test("cancelling the update forgets the downloaded version", async ({ page }) => {
  const calls = await mockBackend(page);
  await page.goto(`/servers/${ID}?onglet=mods`);

  await page.getByRole("button", { name: "Mettre à jour le modpack…" }).click();
  await page.getByRole("button", { name: "Choisir la version 6.5.0" }).click();
  const plan = page.getByRole("dialog", { name: "Mettre à jour Fabulously Optimized" });
  await expect(plan.getByRole("list", { name: "Ajoutés" })).toBeVisible();
  await plan.getByRole("button", { name: "Annuler" }).click();

  await expect(plan).toHaveCount(0);
  await expect.poll(() => calls.some((call) => call.method === "DELETE" && call.path === `/uploads/${"a".repeat(32)}`)).toBe(true);
  expect(calls.some((call) => call.path === "/update")).toBe(false);
});

test("a running server cannot update its modpack", async ({ page }) => {
  await mockBackend(page, { ...SERVER, running: true, status: "running" });
  await page.goto(`/servers/${ID}?onglet=mods`);

  await expect(page.getByRole("button", { name: "Mettre à jour le modpack…" })).toBeDisabled();
  await expect(page.getByText("Arrêtez le serveur pour mettre à jour le modpack.")).toBeVisible();
});

test("a server made without a modpack has no modpack card", async ({ page }) => {
  await mockBackend(page, SERVER, null);
  await page.goto(`/servers/${ID}?onglet=mods`);

  await expect(page.getByRole("list", { name: "Mods installés" })).toBeVisible();
  await expect(page.getByText("Pour les joueurs")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Mettre à jour le modpack…" })).toHaveCount(0);
});

test("a Forge server shows its modpack, and its update runs Forge's installer again", async ({ page }) => {
  await mockBackend(page, { ...SERVER, software: "forge", loader_version: "0.16.10" });
  await page.goto(`/servers/${ID}?onglet=mods`);

  await expect(page.getByText("Minecraft 1.21.4 · Forge 0.16.10", { exact: false })).toBeVisible();
  const versionsRequest = page.waitForRequest((request) => request.url().includes("/versions?loader=forge"));
  await page.getByRole("button", { name: "Mettre à jour le modpack…" }).click();
  await versionsRequest;
  await page
    .getByRole("dialog", { name: "Versions de Fabulously Optimized" })
    .getByRole("button", { name: "Choisir la version 6.5.0" })
    .click();

  const plan = page.getByRole("dialog", { name: "Mettre à jour Fabulously Optimized" });
  await expect(plan.getByText("Forge 0.16.10 → 0.16.14", { exact: false })).toBeVisible();
  await expect(plan.getByText("L'installateur officiel de Forge sera relancé pour la version 0.16.14")).toBeVisible();
});
