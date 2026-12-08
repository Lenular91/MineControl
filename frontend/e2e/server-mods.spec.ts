import { expect, test, type Page } from "@playwright/test";

// The backend is mocked: a Fabric server's mods/ folder held in memory.
const ID = "f".repeat(32);

const SERVER = {
  id: ID,
  name: "Modé",
  software: "fabric",
  minecraft_version: "1.21.4",
  software_build: null,
  loader_version: "0.20.1",
  java_major: 21,
  memory_min_mb: 1024,
  memory_max_mb: 4096,
  port: 25568,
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

function mod(fileName: string, overrides: Record<string, unknown> = {}) {
  return {
    file_name: fileName,
    enabled: true,
    size: 2_400_000,
    modified: "2026-12-01T10:00:00Z",
    name: null,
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
    ...overrides,
  };
}

function project(id: string, name: string, players: string) {
  return {
    source: "modrinth",
    project_id: id,
    name,
    description: `${name} description`,
    author: "auteur",
    downloads: 1_000_000,
    icon_url: null,
    page_url: `https://modrinth.com/mod/${id}`,
    updated: "2026-11-28T10:00:00Z",
    created: "2024-01-01T10:00:00Z",
    categories: ["optimization"],
    players,
  };
}

function entry(id: string, name: string, players = "optional") {
  const item = project(id, name, players);
  return {
    name,
    description: item.description,
    author: item.author,
    icon_url: null,
    categories: item.categories,
    downloads: item.downloads,
    updated: item.updated,
    projects: [item],
    players,
  };
}

interface Call {
  method: string;
  path: string;
  query: string;
  body: unknown;
}

async function mockBackend(
  page: Page,
  server: Record<string, unknown> = SERVER,
  extra: ReturnType<typeof mod>[] = [],
) {
  const mods = [
    ...extra,
    mod("fabric-api-0.119.0.jar", { name: "Fabric API", mod_id: "fabric-api", version: "0.119.0" }),
    mod("waystones.jar", { name: "Waystones", mod_id: "waystones", missing_dependencies: ["cloth-config"] }),
    mod("minimap.jar", { name: "Minimap", mod_id: "minimap", client_only: true }),
  ];
  const calls: Call[] = [];
  const failure = { status: 503, json: { error: { code: "x", message: "x", details: [] } } };
  const listing = () => ({ server_id: ID, supported: true, status: "stopped", items: [...mods] });
  await page.route("**/api/v1/servers", (route) => route.fulfill({ json: { items: [server], total: 1, running: 0 } }));
  for (const part of ["metrics", "players", "backups", "properties", "recommendations", "files"]) {
    await page.route(`**/api/v1/servers/${ID}/${part}**`, (route) => route.fulfill(failure));
  }
  await page.route(`**/api/v1/servers/${ID}/diagnostics`, (route) =>
    route.fulfill({ json: { run: null, source: "none", findings: [], crash_report: null, crash_description: null } }),
  );
  await page.route(`**/api/v1/servers/${ID}/console/commands`, (route) => route.fulfill({ json: { items: [] } }));
  await page.route(`**/api/v1/servers/${ID}/modpack`, (route) =>
    route.fulfill({
      status: 404,
      json: { error: { code: "server_has_no_modpack", message: "No modpack.", details: [] } },
    }),
  );
  await page.routeWebSocket(/\/ws\/servers\/[^/]+\/console/, (ws) => {
    ws.send(JSON.stringify({ type: "snapshot", run: 1, live: true, source: "memory", after: 0, lines: [] }));
  });
  await page.route(`**/api/v1/servers/${ID}/mods**`, (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const method = request.method();
    const path = url.pathname.split("/mods")[1] ?? "";
    const body = method === "POST" || method === "PUT" ? (request.postDataJSON() as unknown) : null;
    calls.push({ method, path, query: url.searchParams.toString(), body });
    if (method === "GET" && path === "") return route.fulfill({ json: listing() });
    if (path === "/players") {
      return route.fulfill({
        json: { items: { "fabric-api-0.119.0.jar": "optional", "minimap.jar": "players_first" }, error_code: null },
      });
    }
    if (path === "/catalog") {
      return route.fulfill({
        json: {
          minecraft_version: "1.21.4",
          offset: 0,
          page_size: 20,
          category: null,
          sort: "downloads",
          sources: [{ source: "modrinth", total: 2, error_code: null, skipped: false }],
          items: [entry("gvQqBUqZ", "Lithium", "server_only"), entry("9eGKb6K1", "Simple Voice Chat", "required")],
        },
      });
    }
    if (path.startsWith("/catalog/")) {
      return route.fulfill({
        json: {
          source: "modrinth",
          project_id: "gvQqBUqZ",
          minecraft_version: "1.21.4",
          items: [
            {
              version_id: "lith0001",
              name: "0.15.1",
              channel: "release",
              published: "2026-11-01T10:00:00Z",
              file: { name: "lithium-0.15.1.jar", size: 700_000, algorithm: "sha512", digest: "ab".repeat(64) },
              external_url: null,
              dependencies: [{ name: "Fabric API", project_id: "P7dR8mSH" }],
            },
          ],
        },
      });
    }
    if (path === "/install") {
      mods.push(mod("lithium-0.15.1.jar", { name: "Lithium", mod_id: "lithium", version: "0.15.1" }));
      return route.fulfill({ json: { ...listing(), installed: "lithium-0.15.1.jar", missing_dependencies: [] } });
    }
    return route.fulfill(failure);
  });
  return calls;
}

test("a Fabric server has a Mods tab instead of Plugins", async ({ page }) => {
  await mockBackend(page);
  await page.goto(`/servers/${ID}?onglet=mods`);

  await expect(page.getByRole("tab", { name: "Mods" })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("tab", { name: "Plugins" })).toHaveCount(0);
  const list = page.getByRole("list", { name: "Mods installés" });
  await expect(list.getByRole("listitem", { name: "Fabric API" })).toBeVisible();
  await expect(list.getByText("Demande cloth-config, absent ou désactivé.")).toBeVisible();
  await expect(list.getByText(/ne tourne que dans le jeu des joueurs/)).toBeVisible();
  await expect(list.getByRole("listitem", { name: "Fabric API" }).getByText("Facultatif chez les joueurs")).toBeVisible();
  await expect(list.getByRole("listitem", { name: "Minimap" }).getByText("Surtout chez les joueurs")).toBeVisible();
  await expect(list.getByRole("listitem", { name: "Waystones" }).getByText(/chez les joueurs|Serveur seulement/)).toHaveCount(0);
});

test("a Paper server keeps its Plugins tab and has no Mods", async ({ page }) => {
  await mockBackend(page, { ...SERVER, software: "paper", loader_version: null });
  await page.goto(`/servers/${ID}?onglet=mods`);

  await expect(page.getByRole("tab", { name: "Plugins" })).toBeVisible();
  await expect(page.getByRole("tab", { name: "Mods" })).toHaveCount(0);
  await expect(page.getByRole("tab", { name: "Console" })).toHaveAttribute("aria-selected", "true");
});

test("a NeoForge server has a Mods tab, for NeoForge's mods", async ({ page }) => {
  const neoforge = { ...SERVER, software: "neoforge", minecraft_version: "1.21.1", loader_version: "21.1.77" };
  const calls = await mockBackend(page, neoforge, [
    mod("sodium.jar", { name: null, problem: "other_loader" }),
  ]);
  await page.goto(`/servers/${ID}?onglet=mods`);

  await expect(page.getByRole("tab", { name: "Mods" })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("tab", { name: "Plugins" })).toHaveCount(0);
  await expect(page.getByText("Ce fichier est fait pour Fabric, Quilt ou Forge : NeoForge ne le chargera pas.")).toBeVisible();
  expect(calls.some((call) => call.path === "/players")).toBe(true);

  await page.getByRole("button", { name: "Catalogue" }).click();
  await expect(page.getByText("Compatibles avec NeoForge 1.21.4.")).toBeVisible();
});

test("a Forge server has a Mods tab, for Forge's mods", async ({ page }) => {
  const forge = { ...SERVER, software: "forge", minecraft_version: "1.20.1", loader_version: "47.4.28" };
  await mockBackend(page, forge, [mod("neo.jar", { name: null, problem: "other_loader" })]);
  await page.goto(`/servers/${ID}?onglet=mods`);

  await expect(page.getByRole("tab", { name: "Mods" })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("tab", { name: "Plugins" })).toHaveCount(0);
  await expect(page.getByText("Ce fichier est fait pour NeoForge, Fabric ou Quilt : Forge ne le chargera pas.")).toBeVisible();

  await page.getByRole("button", { name: "Catalogue" }).click();
  await expect(page.getByText("Compatibles avec Forge 1.21.4.")).toBeVisible();
});

test("installs a mod from Modrinth", async ({ page }) => {
  const calls = await mockBackend(page);
  await page.goto(`/servers/${ID}?onglet=mods`);
  await page.getByRole("button", { name: "Catalogue" }).click();

  const voice = page.getByRole("listitem", { name: "Simple Voice Chat" });
  await expect(voice.getByText("Obligatoire chez les joueurs")).toBeVisible();
  await expect(page.getByRole("listitem", { name: "Lithium" }).getByText("Serveur seulement")).toBeVisible();
  await expect(page.getByRole("group", { name: "Source" })).toHaveCount(0); // Modrinth only
  await expect(page.getByText("Compatibles avec Fabric 1.21.4.")).toBeVisible();
  const search = calls.find((call) => call.path === "/catalog");
  expect(search?.query).not.toContain("source=");

  await page.getByRole("listitem", { name: "Lithium" }).getByRole("button", { name: "Versions" }).click();
  await expect(page.getByText("Rien à installer chez les joueurs", { exact: false })).toBeVisible();
  await page.getByRole("button", { name: "Installer la version 0.15.1" }).click();

  await expect(page.getByText("lithium-0.15.1.jar installé.")).toBeVisible();
  expect(calls.some((call) => call.path === "/catalog/gvQqBUqZ/versions")).toBe(true);
  expect(calls.find((call) => call.path === "/install")?.body).toEqual({
    source: "modrinth",
    project_id: "gvQqBUqZ",
    version_id: "lith0001",
  });
});
