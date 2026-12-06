import { expect, test, type Page, type Route } from "@playwright/test";

// The backend is mocked: a Paper server's plugins/ folder held in memory.
const ID = "b".repeat(32);

const SERVER = {
  id: ID,
  name: "Cache-cache",
  software: "paper",
  minecraft_version: "26.3",
  software_build: 12,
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
};

interface Plugin {
  file_name: string;
  enabled: boolean;
  name: string | null;
  version: string | null;
  origin: { source: string; project_id: string; project_name: string; version_id: string; version_name: string } | null;
  missing_dependencies?: string[];
}

function item(plugin: Plugin) {
  return {
    size: 1_500_000,
    modified: "2026-12-05T09:00:00Z",
    description: null,
    authors: [],
    website: null,
    api_version: "1.21",
    paper_plugin: false,
    depend: [],
    soft_depend: [],
    problem: null,
    missing_dependencies: [],
    duplicate: false,
    ...plugin,
  };
}

function fresh(): Plugin[] {
  return [
    {
      file_name: "LuckPerms-5.5.0.jar",
      enabled: true,
      name: "LuckPerms",
      version: "5.5.0",
      origin: {
        source: "modrinth",
        project_id: "Vebnzrzj",
        project_name: "LuckPerms",
        version_id: "v1",
        version_name: "5.5.0",
      },
    },
    {
      file_name: "Essentials.jar",
      enabled: true,
      name: "Essentials",
      version: "2.20",
      origin: null,
      missing_dependencies: ["Vault"],
    },
  ];
}

const VERSION = (id: string, name: string, file = true) => ({
  version_id: id,
  name,
  channel: "release",
  published: "2026-11-20T10:00:00Z",
  file: file ? { name: `HideSeek-${name}.jar`, size: 250_000, algorithm: "sha256", digest: "ab".repeat(32) } : null,
  external_url: file ? null : "https://github.com/example/releases",
  dependencies: [{ name: "ProtocolLib", project_id: null }],
});

interface Call {
  method: string;
  url: string;
  body: unknown;
}

function error(route: Route, status: number, code: string) {
  return route.fulfill({ status, json: { error: { code, message: code, details: [] } } });
}

async function mockBackend(page: Page, server: Record<string, unknown> = SERVER, installError: string | null = null) {
  const plugins = fresh();
  const calls: Call[] = [];
  const failure = { status: 503, json: { error: { code: "x", message: "x", details: [] } } };
  const listing = () => ({
    server_id: ID,
    supported: true,
    status: server.status,
    items: plugins.map(item).sort((a, b) => a.file_name.localeCompare(b.file_name)),
  });
  await page.route("**/api/v1/servers", (route) =>
    route.fulfill({ json: { items: [server], total: 1, running: 0 } }),
  );
  for (const part of ["metrics", "players", "backups", "properties"]) {
    await page.route(`**/api/v1/servers/${ID}/${part}`, (route) => route.fulfill(failure));
  }
  await page.route(`**/api/v1/servers/${ID}/files**`, (route) => route.fulfill(failure));
  await page.route(`**/api/v1/servers/${ID}/diagnostics`, (route) =>
    route.fulfill({ json: { run: null, source: "none", findings: [], crash_report: null, crash_description: null } }),
  );
  await page.route(`**/api/v1/servers/${ID}/console/commands`, (route) => route.fulfill({ json: { items: [] } }));
  await page.routeWebSocket(/\/ws\/servers\/[^/]+\/console/, (ws) => {
    ws.send(JSON.stringify({ type: "snapshot", run: 1, live: true, source: "memory", after: 0, lines: [] }));
  });
  await page.route(`**/api/v1/servers/${ID}/plugins**`, (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const method = request.method();
    const action = url.pathname.split("/plugins")[1] ?? "";
    const body = method === "GET" || method === "DELETE" ? null : (request.postDataJSON() as unknown);
    if (method !== "GET") calls.push({ method, url: `${action}?${url.searchParams.toString()}`, body });
    if (method === "GET" && action === "") return route.fulfill({ json: listing() });
    if (action === "/state") {
      const { file_name: fileName, enabled } = body as { file_name: string; enabled: boolean };
      const plugin = plugins.find((entry) => entry.file_name === fileName);
      if (plugin) {
        plugin.enabled = enabled;
        plugin.file_name = enabled ? fileName.replace(/\.disabled$/, "") : `${fileName}.disabled`;
      }
      return route.fulfill({ json: listing() });
    }
    if (method === "DELETE") {
      const index = plugins.findIndex((entry) => entry.file_name === url.searchParams.get("file"));
      plugins.splice(index, 1);
      return route.fulfill({ json: listing() });
    }
    if (action === "/updates") {
      return route.fulfill({
        json: {
          server_id: ID,
          minecraft_version: "26.3",
          items: [
            {
              file_name: "LuckPerms-5.5.0.jar",
              source: "modrinth",
              project_id: "Vebnzrzj",
              project_name: "LuckPerms",
              current_version_id: "v1",
              current_version_name: "5.5.0",
              latest: { ...VERSION("v2", "5.6.0"), dependencies: [] },
              error_code: null,
            },
          ],
        },
      });
    }
    if (action === "/update") {
      const plugin = plugins[0];
      if (plugin?.origin) {
        plugin.file_name = "LuckPerms-5.6.0.jar";
        plugin.version = "5.6.0";
        plugin.origin.version_name = "5.6.0";
      }
      return route.fulfill({ json: { ...listing(), installed: "LuckPerms-5.6.0.jar", missing_dependencies: [] } });
    }
    if (action === "/catalog") {
      const source = url.searchParams.get("source");
      const hideAndSeek = {
        source: "modrinth",
        project_id: "HideSeek1",
        name: "HideAndSeek",
        description: "A hide and seek minigame",
        author: "Someone",
        downloads: 12_345,
        icon_url: "https://cdn.modrinth.com/icon.png",
        page_url: "https://modrinth.com/plugin/hideandseek",
        updated: "2026-11-20T10:00:00Z",
        created: "2026-01-20T10:00:00Z",
        categories: ["minigames"],
      };
      const sources = [
        { source: "modrinth", total: 1, error_code: null, skipped: false },
        { source: "hangar", total: 0, error_code: "source_unreachable", skipped: false },
      ].filter((result) => source === null || result.source === source);
      const items =
        source === "hangar"
          ? []
          : [
              {
                name: "HideAndSeek",
                description: hideAndSeek.description,
                author: hideAndSeek.author,
                icon_url: hideAndSeek.icon_url,
                categories: hideAndSeek.categories,
                downloads: hideAndSeek.downloads,
                updated: hideAndSeek.updated,
                projects: [hideAndSeek],
              },
            ];
      return route.fulfill({
        json: {
          minecraft_version: "26.3",
          offset: 0,
          page_size: 20,
          category: null,
          sort: url.searchParams.get("query") ? "relevance" : "downloads",
          sources,
          items,
        },
      });
    }
    if (action.startsWith("/catalog/")) {
      return route.fulfill({
        json: {
          source: "modrinth",
          project_id: "HideSeek1",
          minecraft_version: "26.3",
          items: [VERSION("h2", "2.0.0"), VERSION("h1", "1.0.0", false)],
        },
      });
    }
    if (action === "/install") {
      if (installError) return error(route, 503, installError);
      plugins.push({
        file_name: "HideSeek-2.0.0.jar",
        enabled: true,
        name: "HideAndSeek",
        version: "2.0.0",
        origin: {
          source: "modrinth",
          project_id: "HideSeek1",
          project_name: "HideAndSeek",
          version_id: "h2",
          version_name: "2.0.0",
        },
      });
      return route.fulfill({
        json: {
          ...listing(),
          installed: "HideSeek-2.0.0.jar",
          missing_dependencies: [{ name: "ProtocolLib", project_id: null }],
        },
      });
    }
    return error(route, 404, "not_mocked");
  });
  return calls;
}

async function open(page: Page, server: Record<string, unknown> = SERVER, installError: string | null = null) {
  const calls = await mockBackend(page, server, installError);
  await page.goto(`/servers/${ID}?onglet=plugins`);
  const installed = page.getByRole("list", { name: "Plugins installés" });
  await expect(installed).toBeVisible();
  return { calls, installed };
}

test("lists the plugins, where they come from and what they lack", async ({ page }) => {
  const { installed } = await open(page);

  await expect(page.getByRole("button", { name: "Installés (2)" })).toHaveAttribute("aria-pressed", "true");
  const luckperms = installed.getByRole("listitem", { name: "LuckPerms" });
  await expect(luckperms).toContainText("Modrinth");
  const essentials = installed.getByRole("listitem", { name: "Essentials" });
  await expect(essentials).toContainText("Ajouté à la main");
  await expect(essentials).toContainText("Demande Vault, absent ou désactivé.");
});

test("disables, then deletes a plugin after confirmation", async ({ page }) => {
  const { calls, installed } = await open(page);

  await installed.getByRole("button", { name: "Désactiver Essentials.jar" }).click();
  await expect(installed.getByRole("listitem", { name: "Essentials" })).toContainText("Désactivé");
  expect(calls[0]).toEqual({ method: "PUT", url: "/state?", body: { file_name: "Essentials.jar", enabled: false } });

  await installed.getByRole("button", { name: "Supprimer Essentials.jar.disabled" }).click();
  const confirm = page.getByRole("alertdialog", { name: "Confirmer la suppression de Essentials.jar.disabled" });
  await expect(confirm).toContainText("Son dossier de réglages reste");
  await confirm.getByRole("button", { name: "Supprimer" }).click();

  await expect(installed.getByRole("listitem")).toHaveCount(1);
  expect(calls[1]?.method).toBe("DELETE");
  expect(calls[1]?.url).toContain("confirm=Essentials.jar.disabled");
});

test("checks updates on demand and applies one", async ({ page }) => {
  const { calls, installed } = await open(page);
  await expect(page.getByText("vérifiées à la demande")).toBeVisible();

  await page.getByRole("button", { name: "Vérifier les mises à jour" }).click();
  await expect(page.getByText("1 mise à jour disponible.")).toBeVisible();
  expect(calls).toHaveLength(0); // checking changes nothing

  await installed.getByRole("button", { name: "Mettre à jour LuckPerms vers 5.6.0" }).click();

  await expect(page.getByText("LuckPerms-5.6.0.jar mis à jour.")).toBeVisible();
  expect(calls[0]).toEqual({
    method: "POST",
    url: "/update?",
    body: { file_name: "LuckPerms-5.5.0.jar", version_id: "v2" },
  });
});

test("searches the catalogue and installs a verified version", async ({ page }) => {
  const { calls } = await open(page);

  await page.getByRole("button", { name: "Catalogue" }).click();
  await page.getByRole("textbox", { name: "Rechercher un plugin" }).fill("hide and seek");
  await page.getByRole("button", { name: "Rechercher", exact: true }).click();

  const results = page.getByRole("list", { name: "Résultats" });
  const project = results.getByRole("listitem", { name: "HideAndSeek" });
  await expect(project).toContainText("12,3 k téléchargements");
  await expect(page.getByText("Hangar ne répond pas pour l'instant")).toBeVisible();
  await expect(project.getByRole("link", { name: "Page de HideAndSeek" })).toHaveAttribute(
    "href",
    "https://modrinth.com/plugin/hideandseek",
  );
  await expect(page.locator('img[src^="https://"]')).toHaveCount(0); // no request to other sites

  await project.getByRole("button", { name: "Versions" }).click();
  const versions = page.getByRole("list", { name: "Versions de HideAndSeek" });
  await expect(versions.getByRole("listitem").nth(1)).toContainText("Hébergée ailleurs, non vérifiable");
  await versions.getByRole("button", { name: "Installer la version 2.0.0" }).click();

  await expect(page.getByText("HideSeek-2.0.0.jar installé.")).toBeVisible();
  await expect(page.getByText("Il demande aussi ProtocolLib")).toBeVisible();
  expect(calls[0]).toEqual({
    method: "POST",
    url: "/install?",
    body: { source: "modrinth", project_id: "HideSeek1", version_id: "h2" },
  });
  await expect(project).toContainText("Installé");
});

test("an install that fails its check says so", async ({ page }) => {
  await open(page, SERVER, "checksum_mismatch");

  await page.getByRole("button", { name: "Catalogue" }).click();
  const project = page.getByRole("list", { name: "Résultats" }).getByRole("listitem", { name: "HideAndSeek" });
  await project.getByRole("button", { name: "Versions" }).click();
  await page.getByRole("button", { name: "Installer la version 2.0.0" }).click();

  await expect(page.getByRole("alert")).toContainText("ne correspond pas à l'empreinte publiée");
});

test("a running server applies changes at its next start", async ({ page }) => {
  await open(page, { ...SERVER, running: true, status: "running" });

  await expect(page.getByText("Un plugin chargé ne peut pas être remplacé")).toBeVisible();
});

test("a Vanilla server explains that plugins need Paper", async ({ page }) => {
  const vanilla = { ...SERVER, software: "vanilla", software_build: null };
  await mockBackend(page, vanilla);
  let asked = false;
  page.on("request", (request) => {
    if (request.url().includes("/plugins")) asked = true;
  });
  await page.goto(`/servers/${ID}?onglet=plugins`);

  await expect(page.getByText("Les plugins demandent un serveur Paper.")).toBeVisible();
  expect(asked).toBe(false);
});
