import { expect, test, type Page } from "@playwright/test";

// The page keeps polling: a relayed answer may still be on its way when a test ends.
test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: "ignoreErrors" });
});

// The MOTD editor in the wizard (ADR 0040). The backend is mocked.
const source = { available: true, fetched_at: "2026-12-10T18:00:00Z", stale: false };
const GIB = 2 ** 30;
const ID = "e".repeat(32);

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

async function mockWizard(page: Page) {
  const created: Record<string, unknown>[] = [];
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
    const body = route.request().postDataJSON() as Record<string, unknown>;
    created.push(body);
    return route.fulfill({ status: 201, json: server({ name: body.name, install_state: "installing" }) });
  });
  await page.route(`**/api/v1/servers/${ID}/install`, (route) => route.fulfill({ json: job("done") }));
  return created;
}

async function toSettings(page: Page) {
  await page.goto("/servers/new");
  await page.getByRole("button", { name: "Suivant" }).click();
  await page.getByLabel("Nom du serveur").fill("Survie");
}

function preview(page: Page) {
  return page.getByRole("region", { name: "Aperçu dans la liste Multijoueur" });
}

test("two coloured lines are sent with Minecraft's codes", async ({ page }) => {
  const created = await mockWizard(page);
  await toSettings(page);

  const first = page.getByLabel("Ligne 1 du message");
  await first.fill("");
  await page.getByRole("button", { name: "Rouge", exact: true }).click();
  await page.getByRole("button", { name: "Gras" }).click();
  await first.pressSequentially("Salut");
  await expect(first).toHaveValue("&c&lSalut");
  await page.getByLabel("Ligne 2 du message").fill("&aSurvie");

  const salut = preview(page).getByText("Salut", { exact: true });
  await expect(salut).toHaveCSS("color", "rgb(255, 85, 85)");
  await expect(salut).toHaveCSS("font-weight", "700");
  await expect(preview(page).getByText("Survie", { exact: true }).last()).toHaveCSS("color", "rgb(85, 255, 85)");
  await expect(preview(page)).toContainText("0/20");

  await page.getByRole("button", { name: "Suivant" }).click();
  await page.getByRole("button", { name: "Créer le serveur" }).click();
  await expect(page.getByText("Le serveur « Survie » est installé.")).toBeVisible();
  expect(created[0]).toMatchObject({ motd: "§c§lSalut\n§aSurvie" });
});

test("a colour chosen with text selected applies to that text", async ({ page }) => {
  await mockWizard(page);
  await toSettings(page);

  const first = page.getByLabel("Ligne 1 du message");
  await first.fill("Salut les amis");
  await first.evaluate((input: HTMLInputElement) => {
    input.setSelectionRange(0, 5);
  });
  await page.getByRole("button", { name: "Or", exact: true }).click();

  await expect(first).toHaveValue("&6Salut&r les amis");
  await expect(preview(page).getByText("Salut", { exact: true })).toHaveCSS("color", "rgb(255, 170, 0)");
});

test("the summary shows the message in colour, inside the card", async ({ page }) => {
  await mockWizard(page);
  await toSettings(page);

  await page.getByLabel("Ligne 1 du message").fill(`&cSalut ${"azeaze".repeat(30)}`);
  await page.getByLabel("Ligne 2 du message").fill("&aSurvie");
  await page.getByRole("button", { name: "Suivant" }).click();

  const summary = page.getByLabel("Récapitulatif");
  await expect(summary).not.toContainText("&c");
  await expect(summary.getByText(/^Salut/)).toHaveCSS("color", "rgb(255, 85, 85)");
  const card = await summary.boundingBox();
  const message = await summary.locator("dd").filter({ hasText: /^Salut/ }).boundingBox();
  expect(card && message && message.x + message.width <= card.x + card.width + 1).toBe(true);
  expect(card && message && message.x >= card.x).toBe(true);
});

test("centring adds spaces in front of each line", async ({ page }) => {
  await mockWizard(page);
  await toSettings(page);

  await page.getByLabel("Ligne 1 du message").fill("Salut");
  await page.getByRole("button", { name: "Centrer" }).click();

  await expect(page.getByLabel("Ligne 1 du message")).toHaveValue(/^ {10,}Salut$/);
});

test("two coloured lines share the same middle once centred", async ({ page }) => {
  await mockWizard(page);
  await toSettings(page);

  await page.getByLabel("Ligne 1 du message").fill("&d✿ &f&lHANAMI &d花見 ✿");
  await page.getByLabel("Ligne 2 du message").fill("&7TNT Run &8| &7Spleef &8| &dEntre amis");
  await page.getByRole("button", { name: "Centrer" }).click();

  const edges = async (first: string, last: string) => {
    const left = await preview(page).getByText(first, { exact: true }).first().boundingBox();
    const right = await preview(page).getByText(last, { exact: true }).last().boundingBox();
    return ((left?.x ?? 0) + (right?.x ?? 0) + (right?.width ?? 0)) / 2;
  };
  expect(Math.abs((await edges("✿", "✿")) - (await edges("T", "s")))).toBeLessThanOrEqual(8);
});

test("a line too wide is flagged", async ({ page }) => {
  await mockWizard(page);
  await toSettings(page);

  await page.getByLabel("Ligne 1 du message").fill("W".repeat(60));

  await expect(page.getByText(/sera coupée dans Minecraft/)).toBeVisible();
});
