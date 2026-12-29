import { expect, test, type Page } from "@playwright/test";

// The page keeps polling: a relayed answer may still be on its way when a test ends.
test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: "ignoreErrors" });
});

// Modrinth, the packs and the creation are mocked: tests never download anything.
const GIB = 2 ** 30;
const SERVER_ID = "c".repeat(32);
const UPLOAD_ID = "f".repeat(32);

const PROJECT = {
  project_id: "1KVo5zza",
  name: "Fabulously Optimized",
  description: "Improved performance and graphics.",
  author: "robotkoer",
  downloads: 9_200_000,
  icon_url: null,
  page_url: "https://modrinth.com/modpack/fabulously-optimized",
  updated: "2026-11-20T10:00:00Z",
  game_versions: ["1.21.4", "26.3"],
  loaders: ["fabric"],
};

const FORGE_PROJECT = {
  ...PROJECT,
  project_id: "BMCforge",
  name: "Better MC [FORGE]",
  page_url: "https://modrinth.com/modpack/better-mc-forge",
  game_versions: ["1.20.1"],
  loaders: ["neoforge", "forge"],
};

const VERSIONS = {
  project_id: PROJECT.project_id,
  items: [
    {
      project_id: PROJECT.project_id,
      version_id: "AAAAAAA1",
      name: "15.0.0",
      channel: "release",
      published: "2026-11-28T10:00:00Z",
      game_versions: ["26.3"],
      loaders: ["fabric"],
      installable: true,
      size_bytes: 412_000,
    },
    {
      project_id: PROJECT.project_id,
      version_id: "AAAAAAA3",
      name: "14.0.0",
      channel: "release",
      published: "2026-08-12T10:00:00Z",
      game_versions: ["1.21.4"],
      loaders: ["fabric"],
      installable: false,
      size_bytes: null,
    },
  ],
};

function preview(overrides: Record<string, unknown> = {}) {
  return {
    upload_id: UPLOAD_ID,
    origin: "modrinth",
    project_id: PROJECT.project_id,
    version_id: "AAAAAAA1",
    file_name: "Fabulously.Optimized-v15.0.0.mrpack",
    name: "Fabulously Optimized",
    version: "15.0.0",
    summary: "Improved performance and graphics.",
    minecraft_version: "26.3",
    loader: "fabric",
    loader_version: "0.17.3",
    files: 42,
    download_bytes: 61_400_000,
    overrides: 18,
    client_only: 21,
    protected: ["eula.txt"],
    ...overrides,
  };
}

const DETAIL = {
  version: {
    id: "26.3",
    channel: "release",
    released_at: "2026-09-15T11:23:02Z",
    historical: false,
    log4shell: false,
    paper: true,
    fabric: true,
  },
  java_major: 25,
  vanilla: { available: true, sha1: "a".repeat(40), size: 58_000_000 },
  paper: { availability: "unavailable", support: null, java_minimum: null, build: null, experimental_builds: 0 },
  fabric: { availability: "available", loader_version: "0.20.1", libraries: 12 },
  java: { required: 25, recommended: 25, runtime_id: "temurin-jre-25" },
  paper_java: null,
  warnings: [],
};

const SERVER = {
  id: SERVER_ID,
  name: "Optimisé",
  software: "fabric",
  minecraft_version: "26.3",
  software_build: null,
  loader_version: null,
  java_major: 25,
  memory_min_mb: 2048,
  memory_max_mb: 4096,
  port: 25565,
  max_players: 20,
  gamemode: "survival",
  difficulty: "normal",
  motd: "Un serveur Minecraft",
  jvm_profile: "optimized",
  install_state: "installing",
  eula_accepted_at: null,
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

interface Mocks {
  created: Record<string, unknown>[];
  discarded: string[];
  uploadNames: string[];
  searchedLoaders: (string | null)[];
}

async function mockBackend(page: Page, options: { uploadError?: unknown } = {}): Promise<Mocks> {
  const mocks: Mocks = { created: [], discarded: [], uploadNames: [], searchedLoaders: [] };
  await page.route("**/api/v1/catalog/versions/*", (route) => route.fulfill({ json: DETAIL }));
  await page.route("**/api/v1/system", async (route) => {
    const response = await route.fetch();
    const body = (await response.json()) as { memory: Record<string, number> };
    body.memory.total_bytes = 16 * GIB; // a predictable machine
    return route.fulfill({ response, json: body });
  });
  await page.route("**/api/v1/java", (route) =>
    route.fulfill({ json: { runtimes: [], available: [], adoptium_available: true, detected: [], installs: [] } }),
  );
  await page.route("**/api/v1/servers", (route) => route.fulfill({ json: { items: [], total: 0, running: 0 } }));
  await page.route("**/api/v1/modpacks/catalog?*", (route) => {
    const loader = new URL(route.request().url()).searchParams.get("loader");
    mocks.searchedLoaders.push(loader);
    const items = loader === "forge" ? [FORGE_PROJECT] : [PROJECT, FORGE_PROJECT];
    return route.fulfill({ json: { items, total: items.length, offset: 0 } });
  });
  await page.route("**/api/v1/modpacks/catalog/*/versions", (route) => route.fulfill({ json: VERSIONS }));
  await page.route("**/api/v1/modpacks/catalog/*/versions/*/download", (route) =>
    route.fulfill({ status: 201, json: preview() }),
  );
  await page.route("**/api/v1/modpacks/uploads?*", (route) => {
    mocks.uploadNames.push(new URL(route.request().url()).searchParams.get("name") ?? "");
    if (options.uploadError) return route.fulfill({ status: 422, json: options.uploadError });
    return route.fulfill({
      status: 201,
      json: preview({ origin: "file", project_id: null, version_id: null, file_name: "Mon pack.mrpack" }),
    });
  });
  await page.route("**/api/v1/modpacks/uploads/*", (route) => {
    mocks.discarded.push(new URL(route.request().url()).pathname.split("/").pop() ?? "");
    return route.fulfill({ status: 204 });
  });
  await page.route("**/api/v1/servers/modpack", (route) => {
    mocks.created.push(route.request().postDataJSON() as Record<string, unknown>);
    return route.fulfill({ status: 201, json: SERVER });
  });
  await page.route(`**/api/v1/servers/${SERVER_ID}/install`, (route) =>
    route.fulfill({
      json: {
        server_id: SERVER_ID,
        phase: "done",
        downloaded_bytes: 0,
        total_bytes: 0,
        error_code: null,
        error_message: null,
        started_at: "2026-12-04T18:00:00Z",
      },
    }),
  );
  return mocks;
}

function next(page: Page) {
  return page.getByRole("button", { name: "Suivant" });
}

test("creates a server from a Modrinth modpack", async ({ page }) => {
  const mocks = await mockBackend(page);
  await page.goto("/servers/new");
  await page.getByRole("link", { name: /Depuis un modpack/ }).click();

  await expect(page).toHaveURL(/\/servers\/new\/modpack$/);
  await expect(next(page)).toBeDisabled();
  const card = page.getByRole("listitem", { name: "Fabulously Optimized" });
  await expect(card).toContainText("Minecraft 1.21.4, 26.3");
  await card.getByRole("button", { name: "Versions" }).click();

  const dialog = page.getByRole("dialog", { name: "Versions de Fabulously Optimized" });
  await expect(dialog.getByText("Pas de fichier vérifiable")).toBeVisible();
  await dialog.getByRole("button", { name: "Choisir la version 15.0.0" }).click();
  await expect(dialog).toBeHidden();

  // The summary, before anything is created.
  const contents = page.getByRole("definition");
  await expect(page.getByLabel("Contenu du modpack")).toContainText("Fabric 0.17.3");
  await expect(contents.filter({ hasText: "42" })).toHaveText("42 (58,6 Mo)");
  await expect(page.getByText("21 mods du pack ne servent qu'au jeu des joueurs")).toBeVisible();
  await expect(page.getByText(/ils seront ignorés : eula\.txt/)).toBeVisible();
  await next(page).click();

  // More memory than a plain server by default.
  await expect(page.getByLabel("Mémoire maximale (Mo)")).toHaveValue("4096");
  await page.getByLabel("Nom du serveur").fill("Optimisé");
  await next(page).click();

  const summary = page.getByLabel("Récapitulatif");
  await expect(summary).toContainText("Fabulously Optimized 15.0.0");
  await expect(summary).toContainText("Fabric 26.3 · loader 0.17.3");
  await expect(summary).not.toContainText("Fabric API");
  await page.getByRole("button", { name: "Créer le serveur" }).click();

  await expect(page.getByText("Le serveur « Optimisé » est installé.")).toBeVisible();
  expect(mocks.created).toEqual([
    {
      upload_id: UPLOAD_ID,
      name: "Optimisé",
      memory_min_mb: 2048,
      memory_max_mb: 4096,
      port: 25565,
      max_players: 20,
      gamemode: "survival",
      difficulty: "normal",
      motd: "Un serveur Minecraft",
      jvm_profile: "optimized",
      accept_eula: false,
    },
  ]);
  expect(mocks.discarded).toEqual([]); // used, not forgotten
});

test("imports a .mrpack file, and forgets it when another is chosen", async ({ page }) => {
  const mocks = await mockBackend(page);
  await page.goto("/servers/new/modpack");
  await page.getByRole("tab", { name: "Importer un fichier" }).click();

  await page.locator('input[accept=".mrpack"]').setInputFiles({
    name: "Mon pack.mrpack",
    mimeType: "application/octet-stream",
    buffer: Buffer.from("PK fake pack"),
  });

  await expect(page.getByText("Mon pack.mrpack")).toBeVisible();
  expect(mocks.uploadNames).toEqual(["Mon pack.mrpack"]);
  await page.getByRole("button", { name: "Changer" }).click();
  await expect(page.getByRole("tab", { name: "Rechercher sur Modrinth" })).toBeVisible();
  await expect.poll(() => mocks.discarded).toEqual([UPLOAD_ID]);
});

test("explains why a modpack is refused", async ({ page }) => {
  await mockBackend(page, {
    uploadError: { error: { code: "modpack_loader_unsupported", message: "This modpack runs on Quilt." } },
  });
  await page.goto("/servers/new/modpack");
  await page.getByRole("tab", { name: "Importer un fichier" }).click();

  await page.locator('input[accept=".mrpack"]').setInputFiles({
    name: "quilt.mrpack",
    mimeType: "application/octet-stream",
    buffer: Buffer.from("PK"),
  });

  await expect(page.getByText(/MineControl n'installe pas le loader de ce modpack/)).toBeVisible();
  await expect(next(page)).toBeDisabled();
});

test("filters the catalogue by loader and shows each pack's loaders", async ({ page }) => {
  const mocks = await mockBackend(page);
  await page.goto("/servers/new/modpack");

  await expect(page.getByRole("listitem", { name: "Fabulously Optimized" })).toContainText("Fabric");
  const forge = page.getByRole("listitem", { name: "Better MC [FORGE]" });
  await expect(forge).toContainText("NeoForge");
  await expect(forge).toContainText("Forge");
  await expect.poll(() => mocks.searchedLoaders.at(-1)).toBeNull();

  await page.getByLabel("Loader").selectOption("forge");

  await expect(page.getByRole("listitem", { name: "Fabulously Optimized" })).toBeHidden();
  await expect(forge).toBeVisible();
  await expect.poll(() => mocks.searchedLoaders.at(-1)).toBe("forge");
});

test("a Forge modpack waits for its Java, which Forge's installer runs on", async ({ page }) => {
  await mockBackend(page);
  await page.route("**/api/v1/catalog/versions/*", (route) =>
    route.fulfill({ json: { ...DETAIL, java: { required: 25, recommended: 25, runtime_id: null } } }),
  );
  await page.route("**/api/v1/modpacks/catalog/*/versions/*/download", (route) =>
    route.fulfill({ status: 201, json: preview({ loader: "forge", loader_version: "66.1.10" }) }),
  );
  await page.goto("/servers/new/modpack");
  await page.getByRole("listitem", { name: "Fabulously Optimized" }).getByRole("button", { name: "Versions" }).click();
  await page.getByRole("button", { name: "Choisir la version 15.0.0" }).click();

  await expect(page.getByLabel("Contenu du modpack")).toContainText("Forge 66.1.10");
  await expect(page.getByText(/installateur de Forge/)).toBeVisible();
  await expect(next(page)).toBeDisabled();
});
