import { expect, test, type Page } from "@playwright/test";

// The backend is mocked: it recommends, the interface applies only on click.
const ID = "7".repeat(32);

const SERVER: Record<string, unknown> = {
  id: ID,
  name: "Survie",
  software: "vanilla",
  minecraft_version: "26.3",
  software_build: null,
  loader_version: null,
  java_major: 25,
  memory_min_mb: 1024,
  memory_max_mb: 1024,
  port: 25565,
  max_players: 20,
  gamemode: "survival",
  difficulty: "normal",
  motd: "Salut",
  jvm_profile: "standard",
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

const MEMORY = {
  code: "memory_more",
  reason: "out_of_memory",
  target: "server",
  changes: { memory_max_mb: 2048 },
  current: { memory_min_mb: 1024, memory_max_mb: 1024 },
};
const JVM = {
  code: "jvm_optimized",
  reason: "standard_options",
  target: "server",
  changes: { jvm_profile: "optimized" },
  current: { jvm_profile: "standard" },
};
const VIEW = {
  code: "view_distance",
  reason: "lagging",
  target: "properties",
  changes: { "view-distance": "8" },
  current: { "view-distance": "12" },
};

interface Mocks {
  items: Record<string, unknown>[];
  patches: unknown[];
  puts: unknown[];
}

async function open(page: Page, server: Record<string, unknown> = SERVER, items = [MEMORY, JVM, VIEW]): Promise<Mocks> {
  const mocks: Mocks = { items: [...items], patches: [], puts: [] };
  const failure = { status: 503, json: { error: { code: "x", message: "x", details: [] } } };
  await page.route("**/api/v1/servers", (route) => route.fulfill({ json: { items: [server], total: 1, running: 0 } }));
  await page.route(`**/api/v1/servers/${ID}`, (route) => {
    if (route.request().method() !== "PATCH") return route.fallback();
    const body = route.request().postDataJSON() as Record<string, unknown>;
    mocks.patches.push(body);
    mocks.items = mocks.items.filter((item) => JSON.stringify(item.changes) !== JSON.stringify(body));
    return route.fulfill({ json: { ...server, ...body } });
  });
  await page.route(`**/api/v1/servers/${ID}/**`, (route) => {
    const part = new URL(route.request().url()).pathname.split(`/servers/${ID}/`)[1] ?? "";
    if (part === "recommendations") {
      return route.fulfill({ json: { server_id: ID, lagging: true, items: mocks.items } });
    }
    if (part === "properties") {
      if (route.request().method() === "PUT") {
        mocks.puts.push(route.request().postDataJSON());
        mocks.items = mocks.items.filter((item) => item.code !== "view_distance");
      }
      return route.fulfill({ json: { server_id: ID, status: "stopped", exists: true, generated: true, items: [] } });
    }
    if (part === "diagnostics") {
      return route.fulfill({ json: { run: null, source: "none", findings: [], crash_report: null, crash_description: null } });
    }
    if (part === "console/commands") return route.fulfill({ json: { items: [] } });
    return route.fulfill(failure);
  });
  await page.routeWebSocket(/\/ws\/servers\/[^/]+\/console/, (ws) => {
    ws.send(JSON.stringify({ type: "snapshot", run: 1, live: false, source: "memory", after: 0, lines: [] }));
  });
  await page.goto(`/servers/${ID}?onglet=reglages`);
  return mocks;
}

function list(page: Page) {
  return page.getByRole("list", { name: "Recommandations" });
}

test("each recommendation says why and what, and applies on click only", async ({ page }) => {
  const mocks = await open(page);

  const memory = list(page).getByRole("listitem", { name: "Plus de mémoire" });
  await expect(memory).toContainText("Java a manqué de mémoire lors de la dernière exécution.");
  await expect(memory).toContainText("Mémoire maximale : 1,0 Go → 2,0 Go");
  await expect(list(page).getByRole("listitem", { name: "Options Java optimisées" })).toContainText(
    "Options Java : Standard → Optimisées",
  );
  await expect(list(page).getByRole("listitem", { name: "Distance d'affichage plus courte" })).toContainText(
    "view-distance : 12 chunks → 8 chunks",
  );
  expect(mocks.patches).toEqual([]);
  expect(mocks.puts).toEqual([]);

  await memory.getByRole("button", { name: "Appliquer" }).click();
  await expect(memory).toHaveCount(0);
  expect(mocks.patches).toEqual([{ memory_max_mb: 2048 }]);

  const view = list(page).getByRole("listitem", { name: "Distance d'affichage plus courte" });
  await view.getByRole("button", { name: "Appliquer" }).click();
  await expect(view).toHaveCount(0);
  await expect(list(page).getByRole("listitem", { name: "Options Java optimisées" })).toBeVisible();
  expect(mocks.puts).toEqual([{ changes: { "view-distance": "8" }, remove: [] }]);
});

test("a running server only takes what applies at its next start", async ({ page }) => {
  await open(page, RUNNING);

  const memory = list(page).getByRole("listitem", { name: "Plus de mémoire" });
  await expect(memory.getByRole("button", { name: "Appliquer" })).toBeDisabled();
  await expect(memory).toContainText("Arrêtez le serveur pour l'appliquer.");
  const view = list(page).getByRole("listitem", { name: "Distance d'affichage plus courte" });
  await expect(view.getByRole("button", { name: "Appliquer" })).toBeEnabled();
  await expect(view).toContainText("Pris en compte au prochain démarrage.");
});

test("nothing to change is said plainly", async ({ page }) => {
  await open(page, SERVER, []);

  await expect(page.getByText("Rien à changer d'après ce que MineControl sait de ce serveur.")).toBeVisible();
});
