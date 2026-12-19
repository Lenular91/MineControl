import { expect, test, type Page } from "@playwright/test";

// The backend is mocked: the diagnosis is whatever each test gives.
const ID = "e".repeat(32);

const SERVER = {
  id: ID,
  name: "Diagnostic",
  software: "paper",
  minecraft_version: "26.3",
  software_build: 12,
  loader_version: null,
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
  reliability: { restart_on_crash: false, daily_restart_time: null, start_with_app: false },
  crash_restart: null,
  crash_restart_abandoned: false,
  scheduled_restart_at: null,
};

const RUNNING = {
  ...SERVER,
  running: true,
  status: "running",
  process: {
    pid: 4242,
    started_at: "2026-12-05T10:00:00Z",
    ready_at: "2026-12-05T10:00:09Z",
    stop_requested_at: null,
    can_force_stop: false,
    graceful_stop_available: true,
    metrics: null,
  },
};

const CRASHED_RUN = {
  started_at: "2026-12-05T10:00:00Z",
  stopped_at: "2026-12-05T10:05:00Z",
  exit_code: 1,
  stop_reason: "crashed",
};

const OOM = "java.lang.OutOfMemoryError: Java heap space";

function finding(code: string, evidence: string, overrides: Record<string, unknown> = {}) {
  return { code, severity: "critical", count: 1, evidence, subjects: [], ...overrides };
}

function diagnosis(overrides: Record<string, unknown> = {}) {
  return {
    run: CRASHED_RUN,
    source: "memory",
    findings: [],
    crash_report: null,
    crash_description: null,
    ...overrides,
  };
}

async function open(page: Page, body: unknown, server: Record<string, unknown> = SERVER, path = "") {
  const failure = { status: 503, json: { error: { code: "x", message: "x", details: [] } } };
  await page.route("**/api/v1/servers", (route) => route.fulfill({ json: { items: [server], total: 1, running: 0 } }));
  await page.route(`**/api/v1/servers/${ID}/**`, (route) => {
    const part = new URL(route.request().url()).pathname.split(`/servers/${ID}/`)[1] ?? "";
    if (part === "diagnostics") return route.fulfill(body === null ? failure : { json: body });
    if (part === "console/commands") return route.fulfill({ json: { items: [] } });
    return route.fulfill(failure);
  });
  await page.routeWebSocket(/\/ws\/servers\/[^/]+\/console/, (ws) => {
    ws.send(JSON.stringify({ type: "snapshot", run: 1, live: false, source: "memory", after: 0, lines: [] }));
  });
  await page.goto(`/servers/${ID}${path}`);
}

function panel(page: Page) {
  return page.getByRole("region", { name: "Diagnostic" });
}

test("a crash shows its probable causes and where to act", async ({ page }) => {
  await open(
    page,
    diagnosis({
      findings: [
        finding("out_of_memory", OOM, { subjects: ["Java heap space"] }),
        finding("plugin_failed", "Could not load 'plugins/Foo.jar'", { count: 3, subjects: ["Foo.jar"] }),
      ],
    }),
  );

  const section = panel(page);
  await expect(section.getByRole("heading", { name: "Le serveur s'est arrêté de façon inattendue" })).toBeVisible();
  await expect(section.getByText("code de sortie 1")).toBeVisible();
  const causes = section.getByRole("list", { name: "Causes probables" });
  const memory = causes.getByRole("listitem", { name: "Mémoire insuffisante" });
  await expect(memory).toContainText("(Java heap space)");
  await expect(causes.getByRole("listitem", { name: "Plugin en échec" })).toContainText("Foo.jar n'a pas pu");

  await memory.getByText("Ligne trouvée").click();
  await expect(memory.getByText(OOM)).toBeVisible();
  await expect(causes.getByText("Ligne trouvée (3 fois)")).toBeVisible();

  await memory.getByRole("link", { name: "Ouvrir les réglages" }).click();
  await expect(page).toHaveURL(`/servers/${ID}?onglet=reglages`);
  await expect(page.getByRole("tab", { name: "Réglages" })).toHaveAttribute("aria-selected", "true");
});

test("the crash report of the run is named", async ({ page }) => {
  await open(
    page,
    diagnosis({
      source: "log_file",
      findings: [finding("server_crashed", "Exception in server tick loop")],
      crash_report: "crash-reports/crash-2026-12-05_10.05.00-server.txt",
      crash_description: "Exception in server tick loop",
    }),
  );

  const section = panel(page);
  await expect(section.getByText("lu dans logs/latest.log")).toBeVisible();
  await expect(section.getByText("crash-reports/crash-2026-12-05_10.05.00-server.txt")).toBeVisible();
  await expect(section).toContainText("« Exception in server tick loop »");
  await section.getByRole("link", { name: "Ouvrir les fichiers" }).click();
  await expect(page).toHaveURL(`/servers/${ID}?onglet=fichiers`);
});

test("a closed diagnosis stays closed after a reload", async ({ page }) => {
  await open(page, diagnosis({ findings: [finding("port_in_use", "**** FAILED TO BIND TO PORT!")] }));

  await expect(panel(page)).toBeVisible();
  await page.getByRole("button", { name: "Masquer le diagnostic" }).click();
  await expect(panel(page)).toHaveCount(0);

  await page.reload();
  await expect(page.getByRole("tab", { name: "Console" })).toBeVisible();
  await expect(panel(page)).toHaveCount(0);
});

test("nothing is shown when the last run went well, or there was none", async ({ page }) => {
  await open(page, diagnosis({ run: { ...CRASHED_RUN, exit_code: 0, stop_reason: "requested" } }));
  await expect(page.getByRole("tab", { name: "Console" })).toBeVisible();
  await expect(panel(page)).toHaveCount(0);

  await page.unrouteAll();
  await open(page, diagnosis({ run: null, source: "none" }));
  await expect(page.getByRole("tab", { name: "Console" })).toBeVisible();
  await expect(panel(page)).toHaveCount(0);
});

test("a running server that falls behind is a warning", async ({ page }) => {
  await open(
    page,
    diagnosis({
      run: { started_at: "2026-12-05T10:00:00Z", stopped_at: null, exit_code: null, stop_reason: null },
      findings: [
        finding("overloaded", "Can't keep up! Is the server overloaded? Running 5012ms or 100 ticks behind", {
          severity: "warning",
          count: 2,
          subjects: ["5012"],
        }),
      ],
    }),
    RUNNING,
  );

  const section = panel(page);
  await expect(section.getByRole("heading", { name: "Le serveur ralentit" })).toBeVisible();
  await expect(section.getByRole("listitem", { name: "Serveur surchargé" })).toBeVisible();
  await expect(section.getByText("code de sortie")).toHaveCount(0);
});

test("a crash without a known cause points to the console", async ({ page }) => {
  await open(page, diagnosis());

  await expect(panel(page)).toContainText("Aucune cause connue");
});

test("a failed diagnosis can be asked again", async ({ page }) => {
  await open(page, null);

  const unavailable = page.getByRole("status").filter({ hasText: "Diagnostic indisponible" });
  await expect(unavailable).toBeVisible();
  await page.route(`**/api/v1/servers/${ID}/diagnostics`, (route) =>
    route.fulfill({ json: diagnosis({ findings: [finding("port_in_use", "FAILED TO BIND TO PORT")] }) }),
  );
  await unavailable.getByRole("button", { name: "Réessayer" }).click();
  await expect(panel(page).getByRole("listitem", { name: "Port déjà utilisé" })).toBeVisible();
});

test("on a phone, the server page fits: state first, every tab in sight", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await open(page, diagnosis({ run: null, source: "none", findings: [] }), RUNNING);
  await page.route(`**/api/v1/servers/${ID}/metrics`, (route) =>
    route.fulfill({
      json: {
        server_id: ID,
        status: "running",
        live: true,
        interval_seconds: 5,
        uptime_seconds: 3725,
        memory_max_bytes: 2 * 1024 ** 3,
        max_players: 10,
        players: { source: "msmp", online: 1, names: ["Alex"] },
        tps: null,
        samples: [{ at: "2026-12-05T10:01:00Z", cpu_percent: 12.5, memory_bytes: 1024 ** 3, players: 1 }],
      },
    }),
  );
  await page.reload();

  const card = page.getByRole("article", { name: `Serveur ${SERVER.name}` });
  const tiles = page.getByRole("group", { name: "Mesures du serveur" });
  await expect(card).toBeVisible();
  const cardBox = await card.boundingBox();
  const tilesBox = await tiles.boundingBox();
  expect(cardBox && tilesBox && cardBox.y < tilesBox.y).toBe(true);

  const tabs = page.getByRole("tablist", { name: "Sections du serveur" }).getByRole("tab");
  await expect(tabs).toHaveCount(10);
  for (const tab of await tabs.all()) {
    const box = await tab.boundingBox();
    expect(box && box.x >= 0 && box.x + box.width <= 375).toBe(true);
  }
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(0);
});

test("the sections are reached with the keyboard: Tab to the tabs, arrows between them", async ({ page }) => {
  await open(page, diagnosis({ run: null, source: "none", findings: [] }), RUNNING);
  const first = page.getByRole("tab", { name: "Console" });
  await first.focus();
  await page.keyboard.press("ArrowRight");
  await expect(page.getByRole("tab", { name: "Joueurs" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/onglet=joueurs/);
  await page.keyboard.press("End");
  await expect(page.getByRole("tab", { name: "Graphiques" })).toBeFocused();
});
