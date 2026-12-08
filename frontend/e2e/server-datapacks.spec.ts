import { expect, test, type Page } from "@playwright/test";

// The backend is mocked: datapacks from Modrinth (ADR 0034).
const ID = "7".repeat(32);

const SERVER = {
  id: ID,
  name: "Survie",
  software: "vanilla",
  minecraft_version: "1.21.4",
  software_build: null,
  loader_version: null,
  java_major: 21,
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
  open_to_friends: false,
  crash_restart: null,
  crash_restart_abandoned: false,
  scheduled_restart_at: null,
};

function pack(fileName: string, overrides: Record<string, unknown> = {}) {
  return {
    file_name: fileName,
    enabled: true,
    is_folder: false,
    size_bytes: 20_480,
    description: "Plus de recettes",
    pack_format: 61,
    worldgen: false,
    problem: null,
    origin: null,
    ...overrides,
  };
}

function entry(id: string, name: string, worldgen: boolean) {
  const project = {
    source: "modrinth",
    project_id: id,
    name,
    description: `${name} description`,
    author: "auteur",
    downloads: 1_000_000,
    icon_url: null,
    page_url: `https://modrinth.com/datapack/${id}`,
    updated: "2026-11-28T10:00:00Z",
    created: "2024-01-01T10:00:00Z",
    categories: worldgen ? ["world"] : ["gameplay"],
    players: "unknown",
    worldgen,
  };
  return {
    name,
    description: project.description,
    author: project.author,
    icon_url: null,
    categories: project.categories,
    downloads: project.downloads,
    updated: project.updated,
    projects: [project],
    players: "unknown",
    worldgen,
  };
}

interface Call {
  method: string;
  path: string;
  query: string;
  body: unknown;
}

interface State {
  supported?: boolean;
  world_exists?: boolean;
  status?: string;
  items?: ReturnType<typeof pack>[];
  pending?: { worldgen: boolean } | null;
}

async function mockBackend(page: Page, start: State = {}) {
  const state: Required<State> = {
    supported: true,
    world_exists: true,
    status: "stopped",
    items: [pack("graves.zip"), pack("terre", { is_folder: true, size_bytes: 0, worldgen: true })],
    pending: null,
    ...start,
  };
  const server = { ...SERVER, status: state.status, running: state.status === "running" };
  const calls: Call[] = [];
  const failure = { status: 503, json: { error: { code: "x", message: "x", details: [] } } };
  const listing = () => ({ server_id: ID, ...state, items: [...state.items] });
  await page.route("**/api/v1/servers", (route) => route.fulfill({ json: { items: [server], total: 1, running: 0 } }));
  for (const part of ["metrics", "players", "backups", "properties", "plugins", "friends", "stats"]) {
    await page.route(`**/api/v1/servers/${ID}/${part}**`, (route) => route.fulfill(failure));
  }
  await page.route(`**/api/v1/servers/${ID}/diagnostics`, (route) =>
    route.fulfill({ json: { run: null, source: "none", findings: [], crash_report: null, crash_description: null } }),
  );
  await page.route(`**/api/v1/servers/${ID}/recommendations`, (route) =>
    route.fulfill({ json: { server_id: ID, lagging: false, items: [] } }),
  );
  await page.route(`**/api/v1/servers/${ID}/console/commands`, (route) => route.fulfill({ json: { items: [] } }));
  await page.routeWebSocket(/\/ws\/servers\/[^/]+\/console/, (ws) => {
    ws.send(JSON.stringify({ type: "snapshot", run: 1, live: true, source: "memory", after: 0, lines: [] }));
  });
  await page.route(`**/api/v1/servers/${ID}/restart`, (route) => {
    calls.push({ method: "POST", path: "restart", query: "", body: null });
    state.pending = null;
    return route.fulfill({ json: server });
  });
  await page.route(`**/api/v1/servers/${ID}/datapacks**`, (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const method = request.method();
    const path = url.pathname.split("/datapacks")[1] ?? "";
    const body = method === "POST" || method === "PUT" ? (request.postDataJSON() as unknown) : null;
    calls.push({ method, path, query: url.searchParams.toString(), body });
    const running = state.status === "running";
    if (method === "GET" && path === "") return route.fulfill({ json: listing() });
    if (path === "/catalog") {
      return route.fulfill({
        json: {
          minecraft_version: "1.21.4",
          offset: 0,
          page_size: 20,
          category: null,
          sort: "downloads",
          sources: [{ source: "modrinth", total: 2, error_code: null, skipped: false }],
          items: [entry("Tweakss1", "Tweaks", false), entry("Terralth", "Terralith", true)],
        },
      });
    }
    if (path.startsWith("/catalog/")) {
      return route.fulfill({
        json: {
          source: "modrinth",
          project_id: "Tweakss1",
          minecraft_version: "1.21.4",
          items: [
            {
              version_id: "r1",
              name: "1.0",
              channel: "release",
              published: "2026-11-01T10:00:00Z",
              file: { name: "tweaks-1.zip", size: 20_000, algorithm: "sha512", digest: "ab".repeat(64) },
              external_url: null,
              dependencies: [],
            },
          ],
        },
      });
    }
    if (path === "/install") {
      state.items = [
        ...state.items,
        pack("tweaks-1.zip", {
          origin: { project_id: "Tweakss1", project_name: "Tweaks", version_id: "r1", version_name: "1.0" },
        }),
      ];
      if (running) state.pending = { worldgen: state.pending?.worldgen ?? false };
      return route.fulfill({ json: { ...listing(), installed: "tweaks-1.zip", missing_dependencies: [] } });
    }
    if (path === "/state") {
      const { file_name: name, enabled } = body as { file_name: string; enabled: boolean };
      const changed = state.items.find((item) => item.file_name === name);
      state.items = state.items.map((item) =>
        item.file_name === name
          ? { ...item, enabled, file_name: item.is_folder ? name : enabled ? name.replace(/\.disabled$/, "") : `${name}.disabled` }
          : item,
      );
      if (running) state.pending = { worldgen: Boolean(state.pending?.worldgen) || Boolean(changed?.worldgen) };
      return route.fulfill({ json: listing() });
    }
    if (method === "DELETE") {
      state.items = state.items.filter((item) => item.file_name !== url.searchParams.get("file"));
      return route.fulfill({ json: listing() });
    }
    if (path === "/reload") {
      state.pending = null;
      return route.fulfill({ json: listing() });
    }
    return route.fulfill(failure);
  });
  return calls;
}

test("a vanilla server has a datapacks tab listing packs, folders and worldgen", async ({ page }) => {
  await mockBackend(page);
  await page.goto(`/servers/${ID}?onglet=datapacks`);

  const list = page.getByRole("list", { name: "Datapacks installés" });
  await expect(list.getByRole("listitem", { name: "graves.zip" })).toContainText("Ajouté à la main");
  const terre = list.getByRole("listitem", { name: "terre" });
  await expect(terre.getByText("Génération du monde")).toBeVisible();
  await expect(terre.getByText("Ne change que les zones jamais explorées", { exact: false })).toBeVisible();
});

test("installs from the catalogue then applies now with a reload", async ({ page }) => {
  const calls = await mockBackend(page, { status: "running" });
  await page.goto(`/servers/${ID}?onglet=datapacks`);
  await page.getByRole("button", { name: "Catalogue" }).click();

  await expect(page.getByRole("listitem", { name: "Terralith" }).getByText("Génération du monde")).toBeVisible();
  await expect(page.getByRole("listitem", { name: "Tweaks" }).getByText("Génération du monde")).toHaveCount(0);
  await expect(page.getByText("Compatibles avec Minecraft 1.21.4.")).toBeVisible();
  await page.getByRole("listitem", { name: "Tweaks" }).getByRole("button", { name: "Versions" }).click();
  await page.getByRole("button", { name: "Installer la version 1.0" }).click();

  await expect(page.getByText("tweaks-1.zip installé.")).toBeVisible();
  expect(calls.find((call) => call.path === "/install")?.body).toEqual({
    source: "modrinth",
    project_id: "Tweakss1",
    version_id: "r1",
  });
  await expect(page.getByText("Changements à appliquer")).toBeVisible();
  await page.getByRole("button", { name: "Appliquer maintenant" }).click();

  await expect(page.getByText("Changements à appliquer")).toHaveCount(0);
  expect(calls.some((call) => call.method === "POST" && call.path === "/reload")).toBe(true);
});

test("a worldgen change asks for a restart", async ({ page }) => {
  const calls = await mockBackend(page, { status: "running" });
  await page.goto(`/servers/${ID}?onglet=datapacks`);

  await page.getByRole("button", { name: "Désactiver terre" }).click();

  await expect(page.getByText("Redémarrez le serveur pour appliquer ces changements.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Appliquer maintenant" })).toHaveCount(0);
  await page.getByRole("button", { name: "Redémarrer le serveur" }).click();

  await expect(page.getByText("Changements à appliquer")).toHaveCount(0);
  expect(calls.some((call) => call.path === "restart")).toBe(true);
});

test("disable then delete with confirmation", async ({ page }) => {
  const calls = await mockBackend(page);
  await page.goto(`/servers/${ID}?onglet=datapacks`);

  await page.getByRole("button", { name: "Désactiver graves.zip" }).click();
  const disabled = page.getByRole("listitem", { name: "graves.zip.disabled" });
  await expect(disabled.getByText("Désactivé")).toBeVisible();
  await expect(page.getByText("Changements à appliquer")).toHaveCount(0); // stopped: loaded at the next start

  await disabled.getByRole("button", { name: "Supprimer graves.zip.disabled" }).click();
  await page.getByRole("button", { name: "Supprimer", exact: true }).click();

  await expect(page.getByRole("listitem", { name: "graves.zip.disabled" })).toHaveCount(0);
  const removal = calls.find((call) => call.method === "DELETE");
  expect(removal?.query).toBe("file=graves.zip.disabled&confirm=graves.zip.disabled");
});

test("a world not created yet says the packs apply at its creation", async ({ page }) => {
  await mockBackend(page, { world_exists: false, items: [] });
  await page.goto(`/servers/${ID}?onglet=datapacks`);

  await expect(page.getByText("Le monde n'existe pas encore", { exact: false })).toBeVisible();
  await expect(page.getByText("Aucun datapack")).toBeVisible();
});

test("a server before 1.13 explains datapacks do not exist yet", async ({ page }) => {
  await mockBackend(page, { supported: false, items: [] });
  await page.goto(`/servers/${ID}?onglet=datapacks`);

  await expect(page.getByText("Les datapacks existent à partir de Minecraft 1.13.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Catalogue" })).toHaveCount(0);
});
