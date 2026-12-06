import { expect, test, type Page } from "@playwright/test";

// The backend is mocked: reliability settings, and what MineControl is about to do by itself.
const ID = "7".repeat(32);

const OFF = { restart_on_crash: false, daily_restart_time: null, start_with_app: false };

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
  running: false,
  status: "stopped",
  process: null,
  created_at: "2026-12-04T17:00:00Z",
  updated_at: "2026-12-04T17:00:00Z",
  reliability: OFF,
  crash_restart: null,
  crash_restart_abandoned: false,
  scheduled_restart_at: null,
};

type Server = typeof SERVER & Record<string, unknown>;

const RUNNING = {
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

/** The list answers `states` in turn, then keeps the last one; PUTs are recorded. */
async function mockBackend(page: Page, states: Record<string, unknown>[]) {
  const queue = [...states];
  const puts: unknown[] = [];
  const failure = { status: 503, json: { error: { code: "x", message: "x", details: [] } } };
  await page.route("**/api/v1/servers", (route) => {
    const current = queue.length > 1 ? queue.shift() : queue[0];
    return route.fulfill({ json: { items: [current], total: 1, running: 0 } });
  });
  for (const part of ["metrics", "players", "backups", "properties", "plugins"]) {
    await page.route(`**/api/v1/servers/${ID}/${part}`, (route) => route.fulfill(failure));
  }
  await page.route(`**/api/v1/servers/${ID}/recommendations`, (route) =>
    route.fulfill({ json: { server_id: ID, lagging: false, items: [] } }),
  );
  await page.route(`**/api/v1/servers/${ID}/diagnostics`, (route) =>
    route.fulfill({ json: { run: null, source: "none", findings: [], crash_report: null, crash_description: null } }),
  );
  await page.route(`**/api/v1/servers/${ID}/console/commands`, (route) => route.fulfill({ json: { items: [] } }));
  await page.routeWebSocket(/\/ws\/servers\/[^/]+\/console/, (ws) => {
    ws.send(JSON.stringify({ type: "snapshot", run: 1, live: true, source: "memory", after: 0, lines: [] }));
  });
  await page.route(`**/api/v1/servers/${ID}/reliability`, (route) => {
    const body = route.request().postDataJSON() as typeof OFF;
    puts.push(body);
    const updated = { ...(queue[0] as Server), reliability: body };
    queue.splice(0, queue.length, updated);
    return route.fulfill({ json: updated });
  });
  return puts;
}

function card(page: Page) {
  return page.getByRole("form", { name: "Fiabilité du serveur" });
}

function details(page: Page) {
  return page.getByRole("article", { name: "Serveur Survie" });
}

test("everything is off until chosen, then saved at once", async ({ page }) => {
  const puts = await mockBackend(page, [SERVER]);
  await page.goto(`/servers/${ID}?onglet=reglages`);

  const form = card(page);
  const crash = form.getByRole("checkbox", { name: "Relancer après un plantage" });
  const daily = form.getByRole("checkbox", { name: "Redémarrer chaque jour" });
  const start = form.getByRole("checkbox", { name: "Démarrer avec MineControl" });
  const time = form.getByLabel("Heure");
  await expect(crash).not.toBeChecked();
  await expect(daily).not.toBeChecked();
  await expect(start).not.toBeChecked();
  await expect(time).toBeDisabled();
  await expect(form.getByRole("button", { name: "Enregistrer" })).toBeDisabled();
  await expect(form).toContainText("Gestionnaire des tâches compte comme un plantage");

  await crash.check();
  await daily.check();
  await expect(time).toBeEnabled();
  await time.fill("05:30");
  await start.check();
  await form.getByRole("button", { name: "Enregistrer" }).click();

  await expect(form.getByRole("status")).toContainText("Fiabilité enregistrée.");
  expect(puts).toEqual([{ restart_on_crash: true, daily_restart_time: "05:30", start_with_app: true }]);
  await expect(details(page)).toContainText("Chaque jour à 05:30");
  await expect(details(page)).toContainText("Avec MineControl");
  await expect(form.getByRole("button", { name: "Enregistrer" })).toBeDisabled();
});

test("turning the daily restart off sends no time, and changes can be undone", async ({ page }) => {
  const puts = await mockBackend(page, [
    { ...SERVER, reliability: { ...OFF, daily_restart_time: "04:00" } },
  ]);
  await page.goto(`/servers/${ID}?onglet=reglages`);
  const form = card(page);
  const daily = form.getByRole("checkbox", { name: "Redémarrer chaque jour" });
  await expect(daily).toBeChecked();
  await expect(form.getByLabel("Heure")).toHaveValue("04:00");

  await daily.uncheck();
  await form.getByRole("button", { name: "Annuler les changements" }).click();
  await expect(daily).toBeChecked();

  await daily.uncheck();
  await form.getByRole("button", { name: "Enregistrer" }).click();
  await expect(form.getByRole("status")).toContainText("Fiabilité enregistrée.");
  expect(puts).toEqual([OFF]);
});

test("a server without an accepted EULA is said not to start by itself", async ({ page }) => {
  await mockBackend(page, [{ ...SERVER, eula_accepted_at: null }]);
  await page.goto(`/servers/${ID}?onglet=reglages`);
  const form = card(page);
  await expect(form).not.toContainText("EULA");

  await form.getByRole("checkbox", { name: "Démarrer avec MineControl" }).check();
  await expect(form).toContainText("il ne démarrera pas tout seul");
});

test("a crashed server shows when it will be started again", async ({ page }) => {
  const at = new Date(Date.now() + 25_000).toISOString();
  await mockBackend(page, [
    { ...SERVER, reliability: { ...OFF, restart_on_crash: true }, crash_restart: { at, attempt: 2, max_attempts: 3 } },
  ]);
  await page.goto(`/servers/${ID}`);

  await expect(details(page)).toContainText(/A planté : relance dans 2\d s \(2\/3\)\./);
  await expect(details(page)).toContainText("Si plantage");
});

test("a server given up on says so", async ({ page }) => {
  await mockBackend(page, [{ ...SERVER, reliability: { ...OFF, restart_on_crash: true }, crash_restart_abandoned: true }]);
  await page.goto(`/servers/${ID}`);

  await expect(details(page)).toContainText("Plus de relance automatique");
});

test("a daily restart's countdown is shown while players are warned", async ({ page }) => {
  const at = new Date(Date.now() + 245_000);
  await mockBackend(page, [
    { ...SERVER, ...RUNNING, reliability: { ...OFF, daily_restart_time: "04:00" }, scheduled_restart_at: at.toISOString() },
  ]);
  await page.goto(`/servers/${ID}`);

  const hour = at.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
  await expect(details(page)).toContainText(`Redémarrage programmé à ${hour}, dans 4 min 0`);
  await expect(details(page)).toContainText("Les joueurs sont prévenus dans le chat.");
});
