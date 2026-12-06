import { expect, test, type Page } from "@playwright/test";

// The backend is mocked: each test sets the states the server list goes through.
const ID = "9".repeat(32);

const STOPPED = {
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
  reliability: { restart_on_crash: false, daily_restart_time: null, start_with_app: false },
  crash_restart: null,
  crash_restart_abandoned: false,
  scheduled_restart_at: null,
};

function withProcess(status: string) {
  return {
    ...STOPPED,
    running: true,
    status,
    process: {
      pid: 4242,
      started_at: "2026-12-05T10:00:00Z",
      ready_at: status === "running" ? "2026-12-05T10:00:09Z" : null,
      stop_requested_at: status === "stopping" ? "2026-12-05T11:00:00Z" : null,
      can_force_stop: false,
      graceful_stop_available: true,
      metrics: null,
    },
  };
}

/** The list answers `states` in turn, then keeps the last one. */
async function mockList(page: Page, states: Record<string, unknown>[][]) {
  const queue = [...states];
  await page.route("**/api/v1/servers", (route) => {
    const items = queue.length > 1 ? queue.shift() : queue[0];
    return route.fulfill({ json: { items, total: items?.length ?? 0, running: 0 } });
  });
}

function notifications(page: Page) {
  return page.getByRole("region", { name: /Notifications/ });
}

test("a start that ends in the background is told once ready", async ({ page }) => {
  await mockList(page, [[STOPPED], [withProcess("starting")], [withProcess("running")]]);
  await page.route(`**/api/v1/servers/${ID}/start`, (route) => route.fulfill({ json: withProcess("starting") }));
  await page.goto("/servers");

  await page.getByRole("button", { name: "Démarrer" }).click();
  const ready = notifications(page).getByRole("listitem").filter({ hasText: "« Survie » est prêt" });
  await expect(ready).toBeVisible();
  await expect(ready).toContainText("Les joueurs peuvent se connecter.");
  await expect(notifications(page).getByRole("listitem")).toHaveCount(1); // said once

  await ready.getByRole("button", { name: "Fermer" }).click();
  await expect(ready).toHaveCount(0);
});

test("a stop asked for, and a stop nobody asked for", async ({ page }) => {
  await mockList(page, [[withProcess("stopping")], [STOPPED]]);
  await page.goto("/servers");
  await expect(notifications(page)).toContainText("« Survie » est arrêté");

  await page.unrouteAll();
  await mockList(page, [[withProcess("running")], [STOPPED]]);
  await page.reload();
  // A running server is read again every 5 s.
  await expect(notifications(page)).toContainText("« Survie » s'est arrêté", { timeout: 10_000 });
  await expect(notifications(page)).toContainText("Arrêt non demandé");
});

test("nothing is told on the first reading, nor for an unchanged list", async ({ page }) => {
  await mockList(page, [[withProcess("running")]]);
  await page.goto("/servers");
  await expect(page.getByRole("article", { name: "Serveur Survie" })).toBeVisible();
  await page.waitForTimeout(1_500);
  await expect(notifications(page).getByRole("listitem")).toHaveCount(0);
});

test("a deleted server is told after its page closes", async ({ page }) => {
  await mockList(page, [[STOPPED]]);
  await page.route(`**/api/v1/servers/${ID}**`, (route) => {
    const url = new URL(route.request().url());
    if (route.request().method() === "DELETE") {
      void page.unroute("**/api/v1/servers");
      void page.route("**/api/v1/servers", (list) => list.fulfill({ json: { items: [], total: 0, running: 0 } }));
      return route.fulfill({ status: 204 });
    }
    if (url.pathname.endsWith("/diagnostics")) {
      return route.fulfill({ json: { run: null, source: "none", findings: [], crash_report: null, crash_description: null } });
    }
    if (url.pathname.endsWith("/console/commands")) return route.fulfill({ json: { items: [] } });
    return route.fulfill({ status: 503, json: { error: { code: "x", message: "x", details: [] } } });
  });
  await page.routeWebSocket(/\/ws\/servers\/[^/]+\/console/, (ws) => {
    ws.send(JSON.stringify({ type: "snapshot", run: 1, live: false, source: "memory", after: 0, lines: [] }));
  });
  await page.goto(`/servers/${ID}`);

  await page.getByRole("button", { name: "Supprimer" }).click();
  await page.getByRole("textbox").last().fill("Survie");
  await page.getByRole("button", { name: "Supprimer définitivement" }).click();

  await expect(page).toHaveURL(/\/servers$/);
  await expect(notifications(page)).toContainText("« Survie » supprimé");
});

test("a crash MineControl answers, then one it gives up on", async ({ page }) => {
  const restart = { at: new Date(Date.now() + 10_000).toISOString(), attempt: 1, max_attempts: 3 };
  const watched = { ...STOPPED, reliability: { ...STOPPED.reliability, restart_on_crash: true } };
  await mockList(page, [
    [{ ...withProcess("running"), reliability: watched.reliability }],
    [{ ...watched, crash_restart: restart }],
  ]);
  await page.goto("/servers");
  const crashed = notifications(page).getByRole("listitem").filter({ hasText: "« Survie » a planté" });
  await expect(crashed).toBeVisible({ timeout: 10_000 });
  await expect(crashed).toContainText(/Relance automatique dans \d+ s \(1\/3\)\./);
  await expect(notifications(page)).not.toContainText("s'est arrêté"); // told once, as a crash

  await page.unrouteAll();
  await mockList(page, [[{ ...withProcess("running"), reliability: watched.reliability }], [{ ...watched, crash_restart_abandoned: true }]]);
  await page.reload();
  await expect(notifications(page)).toContainText("« Survie » ne sera plus relancé", { timeout: 10_000 });
  await expect(notifications(page)).toContainText("Il a planté 4 fois en 10 min");
});
