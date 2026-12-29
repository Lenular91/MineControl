import { expect, test, type Page } from "@playwright/test";

// The page keeps polling: a relayed answer may still be on its way when a test ends.
test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: "ignoreErrors" });
});

// The server's icon (ADR 0040): chosen in the wizard, shown in the list. The backend is mocked.
const PNG = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAgAAAAGCAIAAABxZ0isAAAAFElEQVR4nGM8ISfHgA0wYRWlkwQAmxQBECiKgAAAAAAASUVORK5CYII=",
  "base64",
);
const IMAGE = { name: "logo.png", mimeType: "image/png", buffer: PNG };
const source = { available: true, fetched_at: "2026-12-10T18:00:00Z", stale: false };
const GIB = 2 ** 30;
const ID = "f".repeat(32);

function version(id: string) {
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
  };
}

const CATALOG = {
  versions: [version("26.3")],
  total: 1,
  latest_release: "26.3",
  latest_snapshot: null,
  mojang: source,
  paper: source,
  fabric: source,
  neoforge: source,
  forge: source,
};

function detail(id: string) {
  const java = { required: 25, recommended: 25, runtime_id: "temurin-jre-25" };
  return {
    version: version(id),
    java_major: 25,
    vanilla: { available: true, sha1: "a".repeat(40), size: 58_000_000 },
    paper: {
      availability: "available",
      support: "supported",
      java_minimum: 25,
      build: { number: 42, published_at: "2026-11-01T00:00:00Z", sha256: "b".repeat(64), size: 52_000_000 },
      experimental_builds: 0,
    },
    fabric: { availability: "available", loader_version: "0.20.1", libraries: 12 },
    neoforge: { availability: "available", version: "26.3.0.118", latest_beta: null, builds: 12 },
    forge: { availability: "available", version: "66.1.9", latest: null },
    java,
    paper_java: java,
    warnings: [],
  };
}

function server(overrides: Record<string, unknown> = {}) {
  return {
    id: ID,
    name: "Survie",
    software: "fabric",
    minecraft_version: "26.3",
    software_build: null,
    loader_version: "0.20.1",
    java_major: 25,
    memory_min_mb: 1024,
    memory_max_mb: 2048,
    port: 25566,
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
    created_at: "2026-12-10T17:00:00Z",
    updated_at: "2026-12-10T17:00:00Z",
    reliability: { restart_on_crash: false, daily_restart_time: null, start_with_app: false },
    open_to_friends: false,
    vanilla_optimized: false,
  minigames: false,
    fallen_kingdom: null,
    crash_restart: null,
    crash_restart_abandoned: false,
    scheduled_restart_at: null,
    icon_version: null,
    ...overrides,
  };
}

function job(phase: string) {
  return {
    server_id: ID,
    phase,
    downloaded_bytes: 0,
    total_bytes: 0,
    error_code: null,
    error_message: null,
    started_at: "2026-12-10T18:00:00Z",
  };
}

interface Calls {
  order: string[];
  icons: Buffer[];
}

async function mockWizard(page: Page, iconStatus = 200): Promise<Calls> {
  const calls: Calls = { order: [], icons: [] };
  await page.route("**/api/v1/catalog/versions", (route) => route.fulfill({ json: CATALOG }));
  await page.route("**/api/v1/catalog/versions/*", (route) => {
    const id = decodeURIComponent(new URL(route.request().url()).pathname.split("/").pop() ?? "");
    return route.fulfill({ json: detail(id) });
  });
  await page.route("**/api/v1/catalog/performance?**", (route) =>
    route.fulfill({ json: { loader: "fabric", mods: [], reachable: false } }),
  );
  await page.route("**/api/v1/system", async (route) => {
    const response = await route.fetch();
    const body = (await response.json()) as { memory: Record<string, number> };
    body.memory.total_bytes = 16 * GIB;
    return route.fulfill({ response, json: body });
  });
  await page.route("**/api/v1/servers", (route) => {
    if (route.request().method() !== "POST") return route.fulfill({ json: { items: [], total: 0, running: 0 } });
    calls.order.push("create");
    const body = route.request().postDataJSON() as Record<string, unknown>;
    return route.fulfill({ status: 201, json: server({ name: body.name, install_state: "installing" }) });
  });
  await page.route(`**/api/v1/servers/${ID}/install`, (route) => route.fulfill({ json: job("done") }));
  await page.route(`**/api/v1/servers/${ID}/icon`, (route) => {
    calls.order.push(route.request().method());
    calls.icons.push(route.request().postDataBuffer() ?? Buffer.alloc(0));
    if (iconStatus !== 200) {
      return route.fulfill({
        status: iconStatus,
        json: { error: { code: "invalid_icon", message: "x", details: [] } },
      });
    }
    return route.fulfill({ json: server({ icon_version: 1 }) });
  });
  return calls;
}

async function chooseIconAndCreate(page: Page) {
  await page.goto("/servers/new");
  await page.getByRole("button", { name: "Suivant" }).click();
  await page.getByLabel("Nom du serveur").fill("Survie");
  await page.getByLabel("Image de l'icône").setInputFiles(IMAGE);
  await expect(page.getByRole("img", { name: "Icône recadrée" })).toBeVisible();
  await page.getByRole("button", { name: "Suivant" }).click();
  await page.getByRole("button", { name: "Créer le serveur" }).click();
}

test("the icon chosen in the wizard is sent after the creation", async ({ page }) => {
  const calls = await mockWizard(page);
  await chooseIconAndCreate(page);

  await expect(page.getByText("Le serveur « Survie » est installé.")).toBeVisible();
  await expect.poll(() => calls.order).toEqual(["create", "PUT"]);
  expect(calls.icons[0]?.subarray(1, 4).toString()).toBe("PNG");
});

test("icon upload failure keeps the server", async ({ page }) => {
  const calls = await mockWizard(page, 422);
  await chooseIconAndCreate(page);

  await expect(page.getByText(/L'icône n'a pas pu être enregistrée/)).toBeVisible();
  await expect(page.getByText("Le serveur « Survie » est installé.")).toBeVisible();
  await expect(page.getByRole("link", { name: "Réglages du serveur" })).toHaveAttribute(
    "href",
    `/servers/${ID}?onglet=reglages`,
  );
  expect(calls.order).toEqual(["create", "PUT"]);
});

test("no icon chosen, nothing sent", async ({ page }) => {
  const calls = await mockWizard(page);
  await page.goto("/servers/new");
  await page.getByRole("button", { name: "Suivant" }).click();
  await page.getByLabel("Nom du serveur").fill("Survie");
  await page.getByRole("button", { name: "Suivant" }).click();
  await page.getByRole("button", { name: "Créer le serveur" }).click();

  await expect(page.getByText("Le serveur « Survie » est installé.")).toBeVisible();
  expect(calls.order).toEqual(["create"]);
});

test("the list shows the icon, or the software's logo", async ({ page }) => {
  await page.route("**/api/v1/servers", (route) =>
    route.fulfill({
      json: {
        items: [server({ icon_version: 123 }), server({ id: "a".repeat(32), name: "Autre", port: 25567 })],
        total: 2,
        running: 0,
      },
    }),
  );
  await page.route("**/api/v1/servers/*/metrics**", (route) =>
    route.fulfill({ status: 503, json: { error: { code: "x", message: "x", details: [] } } }),
  );
  await page.route(`**/api/v1/servers/${ID}/icon**`, (route) => route.fulfill({ body: PNG, contentType: "image/png" }));
  await page.goto("/servers");

  const withIcon = page.getByRole("article", { name: "Serveur Survie" });
  await expect(withIcon.locator('[data-logo="icon"] img')).toHaveAttribute("src", `/api/v1/servers/${ID}/icon?v=123`);
  await expect(page.getByRole("article", { name: "Serveur Autre" }).locator('[data-logo="fabric"]')).toBeVisible();
});
