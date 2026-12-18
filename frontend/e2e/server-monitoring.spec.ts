import { expect, test, type Page } from "@playwright/test";

// The backend is mocked: no Java process is started, no measure is invented
// by the interface itself.
const ID = "d".repeat(32);
const GIB = 2 ** 30;

const SERVER = {
  id: ID,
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
  eula_accepted_at: "2026-12-04T18:00:00Z",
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
  created_at: "2026-12-04T17:00:00Z",
  updated_at: "2026-12-04T17:00:00Z",
  reliability: { restart_on_crash: false, daily_restart_time: null, start_with_app: false },
  crash_restart: null,
  crash_restart_abandoned: false,
  scheduled_restart_at: null,
};

function samples(count: number) {
  const start = Date.parse("2026-12-05T10:00:00Z");
  return Array.from({ length: count }, (_, index) => ({
    at: new Date(start + index * 5000).toISOString(),
    cpu_percent: index === 0 ? null : 5 + (index % 4),
    memory_bytes: 1.2 * GIB + index * 1024 * 1024,
    players: index < 10 ? 1 : 2,
  }));
}

const RUNNING = {
  server_id: ID,
  status: "running",
  live: true,
  interval_seconds: 5,
  uptime_seconds: 3725,
  memory_max_bytes: 2 * GIB,
  max_players: 20,
  players: { source: "msmp", online: 2, names: ["Alex", "Steve"] },
  tps: null,
  samples: samples(20),
};

async function mockBackend(page: Page, metrics: unknown, server: Record<string, unknown> = SERVER) {
  await page.route("**/api/v1/servers", (route) =>
    route.fulfill({ json: { items: [server], total: 1, running: 1 } }),
  );
  await page.route(`**/api/v1/servers/${ID}/players`, (route) =>
    route.fulfill({
      json: {
        server_id: ID,
        running: false,
        online: null,
        whitelist_enabled: false,
        whitelist: [],
        operators: [],
        banned_players: [],
        banned_ips: [],
        unreadable: [],
      },
    }),
  );
  await page.route(`**/api/v1/servers/${ID}/backups`, (route) =>
    route.fulfill({ json: { items: [], total_bytes: 0, job: null, schedule: { interval_hours: null, keep: 7 } } }),
  );
  await page.route(`**/api/v1/servers/${ID}/properties`, (route) =>
    route.fulfill({ json: { server_id: ID, status: "stopped", exists: true, generated: false, items: [] } }),
  );
  await page.route(`**/api/v1/servers/${ID}/metrics`, (route) =>
    metrics === "error"
      ? route.fulfill({ status: 503, json: { error: { code: "shutting_down", message: "x", details: [] } } })
      : route.fulfill({ json: metrics }),
  );
  await page.route(`**/api/v1/servers/${ID}/files**`, (route) =>
    route.fulfill({ json: { server_id: ID, path: "", entries: [], truncated: false } }),
  );
  await page.route(`**/api/v1/servers/${ID}/diagnostics`, (route) =>
    route.fulfill({ json: { run: null, source: "none", findings: [], crash_report: null, crash_description: null } }),
  );
  await page.route(`**/api/v1/servers/${ID}/console/commands`, (route) => route.fulfill({ json: { items: [] } }));
  await page.routeWebSocket(/\/ws\/servers\/[^/]+\/console/, (ws) => {
    ws.send(JSON.stringify({ type: "snapshot", run: 1, live: true, source: "memory", after: 0, lines: [] }));
  });
}

async function mockTps(page: Page, answer: Record<string, unknown> | string): Promise<number[]> {
  const calls: number[] = [];
  await page.route(`**/api/v1/servers/${ID}/metrics/tps`, (route) => {
    calls.push(Date.now());
    if (typeof answer === "string") {
      return route.fulfill({ status: answer === "tps_unsupported" ? 422 : 503, json: { error: { code: answer, message: "x", details: [] } } });
    }
    return route.fulfill({ json: answer });
  });
  return calls;
}

function tiles(page: Page) {
  return page.getByRole("group", { name: "Mesures du serveur" });
}

test("shows what a running server uses, with the last hour", async ({ page }) => {
  await mockBackend(page, RUNNING);
  await page.goto(`/servers/${ID}?onglet=graphiques`);

  await expect(tiles(page)).toContainText("8 %"); // last CPU sample
  await expect(tiles(page)).toContainText("1,2 Go");
  await expect(tiles(page)).toContainText("Plafond du tas Java uniquement · 2,0 Go");
  await expect(tiles(page)).toContainText("2 / 20");
  await expect(tiles(page)).toContainText("Alex, Steve");
  await expect(tiles(page).getByText("estimé")).toHaveCount(0); // MSMP: exact
  await expect(tiles(page)).toContainText("1 h 02 min");
  await expect(tiles(page)).toContainText("Non mesuré"); // TPS: only on demand

  const history = page.getByRole("region", { name: "Historique des mesures" });
  await expect(history.getByRole("img", { name: /^Processeur sur 20 mesures/ })).toBeVisible();
  await expect(history.getByRole("img", { name: /^Mémoire sur 20 mesures/ })).toBeVisible();
  await expect(history.getByRole("img", { name: /^Joueurs sur 20 mesures, dernière valeur 2$/ })).toBeVisible();
  await expect(history).not.toContainText("Max. Java");
});

test("players counted from the console are marked as estimated", async ({ page }) => {
  await mockBackend(page, { ...RUNNING, players: { source: "console", online: 0, names: [] } });
  await page.goto(`/servers/${ID}?onglet=graphiques`);

  await expect(tiles(page)).toContainText("0 / 20");
  await expect(tiles(page).getByText("estimé", { exact: true })).toBeVisible();
  await page.setViewportSize({ width: 375, height: 812 });
  await expect(tiles(page).getByRole("button", { name: /estimé/ })).toBeVisible();
  await tiles(page).getByRole("button", { name: /estimé/ }).click();
  await expect(tiles(page)).toContainText("Personne n'est connecté.");
});

test("a stopped server shows no current figure, only its last run", async ({ page }) => {
  await mockBackend(
    page,
    { ...RUNNING, status: "stopped", live: false, uptime_seconds: null, players: null },
    { ...SERVER, status: "stopped", running: false, process: null },
  );
  await page.goto(`/servers/${ID}?onglet=graphiques`);

  await expect(tiles(page).getByText("Serveur arrêté.").first()).toBeVisible();
  await expect(tiles(page)).not.toContainText("1,2 Go");
  await expect(page.getByText("Dernière exécution du serveur")).toBeVisible();
});

test("a server never measured invites to start it", async ({ page }) => {
  await mockBackend(page, { ...RUNNING, status: "stopped", live: false, uptime_seconds: null, players: null, samples: [] });
  await page.goto(`/servers/${ID}?onglet=graphiques`);

  await expect(page.getByRole("heading", { name: "Aucune mesure" })).toBeVisible();
});

test("an error while loading the measures can be retried", async ({ page }) => {
  await mockBackend(page, "error");
  await page.goto(`/servers/${ID}?onglet=graphiques`);

  const alert = page.getByRole("alert").filter({ hasText: "Impossible de charger les mesures" });
  await expect(alert).toBeVisible();
  await expect(alert.getByRole("button", { name: "Réessayer" })).toBeVisible();
});

const VANILLA_TPS = {
  tps: 16,
  target: 20,
  mspt: 62.5,
  state: "lagging",
  command: "tick query",
  measured_at: "2026-12-05T11:00:00Z",
};

test("the tick rate is measured on demand, then shown", async ({ page }) => {
  let measured = false;
  await mockBackend(page, RUNNING);
  await page.route(`**/api/v1/servers/${ID}/metrics`, (route) =>
    route.fulfill({ json: { ...RUNNING, tps: measured ? VANILLA_TPS : null } }),
  );
  const calls = await mockTps(page, VANILLA_TPS);
  await page.goto(`/servers/${ID}?onglet=graphiques`);

  const tile = tiles(page).getByText("TPS", { exact: true }).locator("xpath=ancestor::*[@data-slot='card'][1]");
  await expect(tile).toContainText("Non mesuré");
  expect(calls).toHaveLength(0); // never on its own
  measured = true;
  await tile.getByRole("button", { name: "Mesurer" }).click();

  await expect(tile).toContainText("16 / 20");
  await expect(tile).toContainText("avec « tick query » · 62,5 ms par tick.");
  await expect(tile).toContainText("Le serveur ne suit pas le rythme.");
  await expect(tile.getByRole("progressbar", { name: "TPS" })).toBeVisible();
  expect(calls).toHaveLength(1);
});

test("a version without the command is explained", async ({ page }) => {
  await mockBackend(page, RUNNING);
  await mockTps(page, "tps_unsupported");
  await page.goto(`/servers/${ID}?onglet=graphiques`);

  await tiles(page).getByRole("button", { name: "Mesurer" }).click();

  await expect(tiles(page).getByRole("alert")).toContainText("la commande /tick est arrivée avec la 1.20.3");
});

test("a stopped server cannot be measured", async ({ page }) => {
  await mockBackend(
    page,
    { ...RUNNING, status: "stopped", live: false, uptime_seconds: null, players: null },
    { ...SERVER, status: "stopped", running: false, process: null },
  );
  await page.goto(`/servers/${ID}?onglet=graphiques`);

  await expect(tiles(page).getByText("Non mesuré")).toBeVisible();
  await expect(tiles(page).getByRole("button", { name: "Mesurer" })).toHaveCount(0);
});

test("the stopped console keeps the controls and configuration without empty live tiles", async ({ page }) => {
  await mockBackend(
    page,
    { ...RUNNING, status: "stopped", live: false, uptime_seconds: null, players: null },
    { ...SERVER, status: "stopped", running: false, process: null },
  );
  await page.goto(`/servers/${ID}?onglet=graphiques`);
  await expect(page.getByText("Dernière exécution du serveur")).toBeVisible();
  await page.getByRole("tab", { name: "Console" }).click();
  const header = page.getByRole("article", { name: "Serveur Survie" });
  await expect(header.getByRole("button", { name: "Démarrer" })).toBeVisible();
  await expect(header.getByRole("button", { name: "Exporter" })).toBeVisible();
  await expect(header.getByText("Joueurs max")).toBeVisible();
  await expect(page.locator("main [data-logo]")).toHaveCount(1);
  await expect(tiles(page)).toHaveCount(0);
  await expect(page.getByRole("log")).toBeVisible();
});

test("mobile folds technical details but leaves the main readings and actions visible", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await mockBackend(page, RUNNING);
  await page.goto(`/servers/${ID}`);
  await expect(page.getByRole("button", { name: "Arrêter", exact: true })).toBeInViewport();
  const config = page.getByRole("button", { name: "Configuration du serveur" });
  await expect(config).toHaveAttribute("aria-expanded", "false");
  await expect(page.getByText("Joueurs max")).toBeHidden();
  const summary = tiles(page).getByRole("button", { name: /Processeur/ });
  await expect(summary).toContainText("8 %");
  await expect(summary).toContainText("1,2 Go");
  await expect(summary).toContainText("2 / 20");
  await expect(page.getByRole("log")).toBeInViewport();
  await config.click();
  await expect(page.getByText("Joueurs max")).toBeVisible();
  await summary.click();
  await expect(tiles(page).getByRole("button", { name: "Mesurer" })).toBeVisible();
  await summary.click();
  await expect(tiles(page).getByRole("button", { name: "Mesurer" })).toBeHidden();
  await page.setViewportSize({ width: 1440, height: 900 });
  await expect(tiles(page).getByRole("button", { name: "Mesurer" })).toBeVisible();
  await expect(config).toBeHidden();
});
