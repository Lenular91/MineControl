import { expect, test, type Page } from "@playwright/test";

// The page keeps polling: a relayed answer may still be on its way when a test ends.
test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: "ignoreErrors" });
});

// Catalogue, Java and the creation itself are mocked: tests never download anything.
const source = { available: true, fetched_at: "2026-12-04T18:00:00Z", stale: false };
const GIB = 2 ** 30;
const SERVER_ID = "c".repeat(32);

function version(id: string, overrides: Record<string, unknown> = {}) {
  return {
    id,
    channel: "release",
    released_at: "2026-09-15T11:23:02Z",
    historical: false,
    log4shell: false,
    paper: true,
    fabric: true,
    neoforge: true,
    forge: true,
    ...overrides,
  };
}

const CATALOG = {
  versions: [
    version("26.4-rc-1", { channel: "snapshot", paper: false }),
    version("26.3"),
    version("1.18", { log4shell: true, paper: false, neoforge: false }),
    version("1.12.2", { paper: false, fabric: false, neoforge: false, forge: false }),
  ],
  total: 4,
  latest_release: "26.3",
  latest_snapshot: "26.4-rc-1",
  mojang: source,
  paper: source,
  fabric: source,
  neoforge: source,
  forge: source,
};

function detail(id: string, javaInstalled: boolean) {
  const entry = CATALOG.versions.find((item) => item.id === id) ?? version(id);
  const runtime = javaInstalled ? "temurin-jre-25" : null;
  return {
    version: entry,
    java_major: 25,
    vanilla: { available: true, sha1: "a".repeat(40), size: 58_000_000 },
    paper: entry.paper
      ? {
          availability: "available",
          support: "supported",
          java_minimum: 25,
          build: { number: 42, published_at: "2026-11-01T00:00:00Z", sha256: "b".repeat(64), size: 52_000_000 },
          experimental_builds: 0,
        }
      : { availability: "unavailable", support: null, java_minimum: null, build: null, experimental_builds: 0 },
    fabric: entry.fabric
      ? { availability: "available", loader_version: "0.20.1", libraries: 12 }
      : { availability: "unavailable", loader_version: null, libraries: 0 },
    neoforge: entry.neoforge
      ? { availability: "available", version: "26.3.0.118", latest_beta: null, builds: 12 }
      : { availability: "unavailable", version: null, latest_beta: null, builds: 0 },
    forge: entry.forge
      ? id === "1.18"
        ? { availability: "latest_only", version: null, latest: "38.0.17" }
        : { availability: "available", version: "66.1.9", latest: null }
      : { availability: "not_supported", version: null, latest: null },
    java: { required: 25, recommended: 25, runtime_id: runtime },
    paper_java: entry.paper ? { required: 25, recommended: 25, runtime_id: runtime } : null,
    warnings: entry.log4shell ? ["log4shell"] : [],
  };
}

const EXISTING = {
  id: "a".repeat(32),
  name: "Survie",
  software: "vanilla",
  minecraft_version: "26.3",
  software_build: null,
  loader_version: null,
  java_major: 25,
  memory_min_mb: 1024,
  memory_max_mb: 2048,
  port: 25565,
  max_players: 20,
  gamemode: "survival",
  difficulty: "normal",
  motd: "Salut",
  jvm_profile: "optimized",
  install_state: "installed",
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

function install(phase: string, overrides: Record<string, unknown> = {}) {
  return {
    server_id: SERVER_ID,
    phase,
    downloaded_bytes: 0,
    total_bytes: 0,
    error_code: null,
    error_message: null,
    started_at: "2026-12-04T18:00:00Z",
    ...overrides,
  };
}

function javaJob(phase: string) {
  return {
    id: "d".repeat(32),
    major: 25,
    phase,
    downloaded_bytes: 10_000_000,
    total_bytes: 50_000_000,
    runtime_id: null,
    error_code: null,
    error_message: null,
    created_at: "2026-12-04T18:00:00Z",
  };
}

interface Mocks {
  created: Record<string, unknown>[];
  installPhases: string[];
  javaInstalled: boolean;
}

async function mockBackend(page: Page, options: { createError?: unknown } = {}): Promise<Mocks> {
  const mocks: Mocks = { created: [], installPhases: ["downloading", "done"], javaInstalled: false };
  await page.route("**/api/v1/catalog/versions", (route) => route.fulfill({ json: CATALOG }));
  await page.route("**/api/v1/catalog/versions/*", (route) => {
    const id = decodeURIComponent(new URL(route.request().url()).pathname.split("/").pop() ?? "");
    return route.fulfill({ json: detail(id, mocks.javaInstalled) });
  });
  await page.route("**/api/v1/catalog/performance?**", (route) =>
    route.fulfill({
      json: { loader: "fabric", mods: [{ project_id: "gvQqBUqZ", name: "Lithium", available: true }], reachable: true },
    }),
  );
  await page.route("**/api/v1/system", async (route) => {
    const response = await route.fetch();
    const body = (await response.json()) as { memory: Record<string, number> };
    body.memory.total_bytes = 16 * GIB; // a predictable machine
    return route.fulfill({ response, json: body });
  });
  await page.route("**/api/v1/java", (route) =>
    route.fulfill({
      json: { runtimes: [], available: [], adoptium_available: true, detected: [], installs: [] },
    }),
  );
  await page.route("**/api/v1/servers", (route) => {
    if (route.request().method() !== "POST") {
      return route.fulfill({ json: { items: [EXISTING], total: 1, running: 0 } });
    }
    const body = route.request().postDataJSON() as Record<string, unknown>;
    mocks.created.push(body);
    if (options.createError) return route.fulfill({ status: 409, json: options.createError });
    return route.fulfill({
      status: 201,
      json: {
        ...EXISTING,
        id: SERVER_ID,
        name: body.name,
        port: body.port,
        install_state: "installing",
        eula_accepted_at: body.accept_eula ? "2026-12-04T18:00:00Z" : null,
      },
    });
  });
  await page.route(`**/api/v1/servers/${SERVER_ID}/install`, (route) => {
    if (route.request().method() === "POST") {
      mocks.installPhases = ["downloading", "done"];
      return route.fulfill({ status: 202, json: install("queued") });
    }
    const phase = mocks.installPhases.length > 1 ? mocks.installPhases.shift() : mocks.installPhases[0];
    const failed = phase === "failed";
    return route.fulfill({
      json: install(phase ?? "done", {
        downloaded_bytes: 29_000_000,
        total_bytes: 58_000_000,
        ...(failed ? { error_code: "checksum_mismatch", error_message: "bad" } : {}),
      }),
    });
  });
  return mocks;
}

function next(page: Page) {
  return page.getByRole("button", { name: "Suivant" });
}

test("creates a server through the three steps", async ({ page }) => {
  const mocks = await mockBackend(page);
  await page.goto("/servers");
  await page.getByRole("link", { name: "Nouveau serveur" }).click();

  await expect(page.getByRole("heading", { name: "Nouveau serveur" })).toBeVisible();
  await expect(page.getByLabel("Version", { exact: true })).toHaveValue("26.3");
  await expect(page.getByRole("region", { name: "Java 25" })).toContainText("pas encore installé");
  await next(page).click();

  // Settings: defaults avoid the port of the existing server; errors in French.
  await expect(page.getByLabel("Port")).toHaveValue("25566");
  await next(page).click();
  await expect(page.getByText("Donnez un nom au serveur.")).toBeVisible();
  await page.getByLabel("Nom du serveur").fill("survie");
  await expect(page.getByText("Un autre serveur porte déjà ce nom.")).toBeVisible();
  await page.getByLabel("Nom du serveur").fill("Créatif");
  await page.getByLabel("Mémoire maximale (Mo)").fill("999999");
  await next(page).click();
  await expect(page.getByText(/Entre 512 et 16384 Mo/)).toBeVisible();
  await page.getByLabel("Mémoire maximale (Mo)").fill("4096");
  await page.getByLabel("Mode de jeu").selectOption("creative");
  await next(page).click();

  // Confirmation: the EULA is never pre-checked.
  const eula = page.getByRole("checkbox", { name: /J'ai lu et j'accepte/ });
  await expect(eula).not.toBeChecked();
  await expect(page.getByRole("link", { name: /EULA/ })).toHaveAttribute("href", "https://aka.ms/MinecraftEULA");
  await expect(page.getByLabel("Récapitulatif")).toContainText("Créatif · Normale");
  await eula.check();
  await page.getByRole("button", { name: "Créer le serveur" }).click();

  await expect(page.getByText("Le serveur « Créatif » est installé.")).toBeVisible();
  expect(mocks.created).toEqual([
    {
      name: "Créatif",
      software: "vanilla",
      minecraft_version: "26.3",
      memory_min_mb: 1024,
      memory_max_mb: 4096,
      port: 25566,
      max_players: 20,
      gamemode: "creative",
      difficulty: "normal",
      motd: "Un serveur Minecraft",
      jvm_profile: "optimized",
      accept_eula: true,
      fabric_api: false, // only for Fabric
      optimized: true, // checked by default
      minigames: false,
      pregen: true, // checked by default
    },
  ]);
  await page.getByRole("link", { name: "Voir mes serveurs" }).click();
  await expect(page).toHaveURL(/\/servers$/);
});

test("without the EULA the server is created but cannot start", async ({ page }) => {
  const mocks = await mockBackend(page);
  await page.goto("/servers/new");
  await next(page).click();
  await page.getByLabel("Nom du serveur").fill("Test");
  await next(page).click();
  await expect(page.getByText(/ne pourra pas démarrer/)).toBeVisible();
  await page.getByRole("button", { name: "Créer le serveur" }).click();

  await expect(page.getByText("L'EULA de Minecraft n'est pas acceptée")).toBeVisible();
  expect(mocks.created[0]?.accept_eula).toBe(false);
});

test("Paper is offered only where it exists", async ({ page }) => {
  await mockBackend(page);
  await page.goto("/servers/new");
  const paper = page.getByRole("radio", { name: /Paper/ });
  const vanilla = page.getByRole("radio", { name: /Vanilla/ });

  await paper.check();
  await page.getByRole("button", { name: "Snapshots" }).click();
  await page.getByLabel("Version", { exact: true }).selectOption("26.4-rc-1");

  await expect(vanilla).toBeChecked(); // switched back rather than failing later
  await expect(paper).toBeDisabled();

  await page.getByRole("button", { name: "Toutes" }).click();
  await page.getByLabel("Version", { exact: true }).selectOption("1.18");
  await expect(page.getByText("Vulnérable à Log4Shell")).toBeVisible();
});

test("offers to install the missing Java", async ({ page }) => {
  const mocks = await mockBackend(page);
  let polls = 0;
  await page.route("**/api/v1/java/installs", (route) =>
    route.fulfill({ status: 202, json: javaJob("queued") }),
  );
  await page.route("**/api/v1/java/installs/*", (route) => {
    polls += 1;
    if (polls > 1) mocks.javaInstalled = true;
    return route.fulfill({ json: javaJob(polls > 1 ? "done" : "downloading") });
  });
  await page.goto("/servers/new");

  await page.getByRole("button", { name: "Installer Java 25" }).click();

  await expect(page.getByText("Java 25 est installé.")).toBeVisible();
});

test("reports a refused creation in French", async ({ page }) => {
  await mockBackend(page, {
    createError: { error: { code: "port_taken", message: "Another server already uses this port.", details: [] } },
  });
  await page.goto("/servers/new");
  await next(page).click();
  await page.getByLabel("Nom du serveur").fill("Test");
  await next(page).click();
  await page.getByRole("button", { name: "Créer le serveur" }).click();

  await expect(page.getByRole("alert").filter({ hasText: "Création impossible" })).toContainText(
    "Un autre serveur utilise déjà ce port.",
  );
  await page.getByRole("button", { name: "Retour" }).click();
  await expect(page.getByLabel("Port")).toBeVisible();
});

test("a failed installation can be retried", async ({ page }) => {
  const mocks = await mockBackend(page);
  mocks.installPhases = ["failed"];
  await page.goto("/servers/new");
  await next(page).click();
  await page.getByLabel("Nom du serveur").fill("Test");
  await next(page).click();
  await page.getByRole("button", { name: "Créer le serveur" }).click();

  await expect(page.getByRole("alert")).toContainText("ne correspond pas à l'empreinte publiée");
  await page.getByRole("button", { name: "Réessayer" }).click();
  await expect(page.getByText("Le serveur « Test » est installé.")).toBeVisible();
});

test("creates a Fabric server with Fabric API, which can be left out", async ({ page }) => {
  const mocks = await mockBackend(page);
  await page.goto("/servers/new");
  await page.getByRole("radio", { name: /Fabric/ }).check();
  const fabricApi = page.getByRole("checkbox", { name: /Installer Fabric API/ });
  await expect(fabricApi).toBeChecked(); // offered, checked

  await next(page).click();
  await page.getByLabel("Nom du serveur").fill("Modé");
  await next(page).click();
  await expect(page.getByRole("definition").filter({ hasText: "Installée avec le serveur" })).toBeVisible();
  await page.getByRole("button", { name: "Créer le serveur" }).click();
  await expect(page.getByText("Le serveur « Modé » est installé.")).toBeVisible();
  expect(mocks.created[0]).toMatchObject({ software: "fabric", fabric_api: true });

  await page.goto("/servers/new");
  await page.getByRole("radio", { name: /Fabric/ }).check();
  await fabricApi.uncheck();
  await next(page).click();
  await page.getByLabel("Nom du serveur").fill("Sans API");
  await next(page).click();
  await expect(page.getByText("Non installée")).toBeVisible();
  await page.getByRole("button", { name: "Créer le serveur" }).click();
  await expect(page.getByText("Le serveur « Sans API » est installé.")).toBeVisible();
  expect(mocks.created[1]).toMatchObject({ software: "fabric", fabric_api: false });
});

test("Fabric is offered only where it exists", async ({ page }) => {
  await mockBackend(page);
  await page.goto("/servers/new");
  const fabric = page.getByRole("radio", { name: /Fabric/ });

  await fabric.check();
  await page.getByRole("button", { name: "Toutes" }).click();
  await page.getByLabel("Version", { exact: true }).selectOption("1.12.2");

  await expect(page.getByRole("radio", { name: /Vanilla/ })).toBeChecked();
  await expect(fabric).toBeDisabled();
  await expect(page.getByRole("checkbox", { name: /Installer Fabric API/ })).toHaveCount(0);
});

test("NeoForge waits for its Java, then is created with its stable build", async ({ page }) => {
  const mocks = await mockBackend(page);
  await page.goto("/servers/new");
  await page.getByRole("radio", { name: /NeoForge/ }).check();

  await expect(page.getByText("L'installateur de NeoForge en a besoin")).toBeVisible();
  await expect(next(page)).toBeDisabled();

  mocks.javaInstalled = true;
  await page.reload();
  await page.getByRole("radio", { name: /NeoForge/ }).check();
  await expect(page.getByText("Java 25 est installé.")).toBeVisible();
  await next(page).click();
  await page.getByLabel("Nom du serveur").fill("Neo");
  await next(page).click();
  await expect(page.getByRole("definition").filter({ hasText: "26.3.0.118" })).toBeVisible();
  await page.getByRole("button", { name: "Créer le serveur" }).click();
  await expect(page.getByText("Le serveur « Neo » est installé.")).toBeVisible();
  expect(mocks.created[0]).toMatchObject({ software: "neoforge", fabric_api: false });
});

test("NeoForge is offered only where it exists", async ({ page }) => {
  await mockBackend(page);
  await page.goto("/servers/new");
  const neoforge = page.getByRole("radio", { name: /NeoForge/ });

  await neoforge.check();
  await page.getByRole("button", { name: "Toutes" }).click();
  await page.getByLabel("Version", { exact: true }).selectOption("1.18");

  await expect(page.getByRole("radio", { name: /Vanilla/ })).toBeChecked();
  await expect(neoforge).toBeDisabled();
});

test("Forge waits for its Java, then is created with its recommended build", async ({ page }) => {
  const mocks = await mockBackend(page);
  await page.goto("/servers/new");
  await page.getByRole("radio", { name: /^Forge/ }).check();

  await expect(page.getByText("L'installateur de Forge en a besoin")).toBeVisible();
  await expect(next(page)).toBeDisabled();

  mocks.javaInstalled = true;
  await page.reload();
  await page.getByRole("radio", { name: /^Forge/ }).check();
  await expect(page.getByText("Java 25 est installé.")).toBeVisible();
  await next(page).click();
  await page.getByLabel("Nom du serveur").fill("Forgé");
  await next(page).click();
  await expect(page.getByRole("term").filter({ hasText: "Version de Forge" })).toBeVisible();
  await expect(page.getByRole("definition").filter({ hasText: "66.1.9" })).toBeVisible();
  await page.getByRole("button", { name: "Créer le serveur" }).click();
  await expect(page.getByText("Le serveur « Forgé » est installé.")).toBeVisible();
  expect(mocks.created[0]).toMatchObject({ software: "forge", fabric_api: false });
});

test("Forge explains why a version is not offered", async ({ page }) => {
  await mockBackend(page);
  await page.goto("/servers/new");
  await page.getByRole("button", { name: "Toutes" }).click();
  const forge = page.getByRole("radio", { name: /^Forge/ });

  await page.getByLabel("Version", { exact: true }).selectOption("1.18");
  await forge.check();
  await expect(page.getByText("Forge n'a pas encore de version recommandée")).toBeVisible();
  await expect(next(page)).toBeDisabled();

  await page.getByLabel("Version", { exact: true }).selectOption("1.12.2");
  await expect(page.getByRole("radio", { name: /Vanilla/ })).toBeChecked();
  await expect(forge).toBeDisabled();
});
