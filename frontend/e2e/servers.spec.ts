import { expect, test, type Page } from "@playwright/test";

// La base de test est vide et aucune API de création n'existe encore :
// les états « avec données » sont fournis par interception réseau.
const SERVER = {
  id: "a".repeat(32),
  name: "Survie entre amis",
  software: "paper",
  minecraft_version: "26.3",
  software_build: 42,
  loader_version: null,
  java_major: 25,
  memory_min_mb: 1024,
  memory_max_mb: 4096,
  port: 25565,
  max_players: 10,
  gamemode: "survival",
  difficulty: "hard",
  motd: "Bienvenue",
  jvm_profile: "optimized",
  install_state: "installed",
  eula_accepted_at: "2026-12-04T18:00:00Z",
  running: true,
  status: "running",
  process: {
    pid: 4242,
    started_at: "2026-12-04T18:05:00Z",
    ready_at: "2026-12-04T18:05:09Z",
    stop_requested_at: null,
    can_force_stop: false,
    graceful_stop_available: true,
  },
  created_at: "2026-12-04T17:00:00Z",
  updated_at: "2026-12-04T17:00:00Z",
  reliability: { restart_on_crash: false, daily_restart_time: null, start_with_app: false },
  crash_restart: null,
  crash_restart_abandoned: false,
  scheduled_restart_at: null,
};
const STOPPED = {
  ...SERVER,
  id: "b".repeat(32),
  name: "Créatif",
  port: 25566,
  running: false,
  status: "stopped",
  process: null,
  install_state: "pending",
};

const ERROR_BODY = JSON.stringify({
  error: {
    code: "internal_error",
    message: "An unexpected error occurred.",
    details: [],
  },
});

async function mockServers(page: Page) {
  await page.route("**/api/v1/servers", (route) =>
    route.fulfill({ json: { items: [SERVER, STOPPED], total: 2, running: 1 } }),
  );
}

test("servers page shows the empty state from the real API", async ({
  page,
  request,
}) => {
  const body = (await (await request.get("/api/v1/servers")).json()) as {
    total: number;
  };
  test.skip(body.total > 0, "la base e2e contient déjà des serveurs");

  await page.goto("/servers");

  await expect(
    page.getByRole("heading", { name: "Aucun serveur" }),
  ).toBeVisible();
});

test("servers page lists servers with their state", async ({ page }) => {
  await mockServers(page);
  await page.goto("/servers");

  const running = page.getByRole("article", {
    name: "Serveur Survie entre amis",
  });
  await expect(running).toContainText("En cours d'exécution");
  await expect(running).toContainText("Paper 26.3 (build 42)");
  await expect(running).toContainText("1,0 Go – 4,0 Go");
  await expect(running).toContainText("Survie · Difficile");
  await expect(
    page.getByRole("article", { name: "Serveur Créatif" }),
  ).toContainText("Non installé");
});

test("servers page reports errors and retries", async ({ page }) => {
  await page.route("**/api/v1/servers", (route) =>
    route.fulfill({
      status: 500,
      contentType: "application/json",
      body: ERROR_BODY,
    }),
  );
  await page.goto("/servers");

  const alert = page.getByRole("alert");
  await expect(alert).toContainText("Impossible de charger les serveurs");

  await page.unroute("**/api/v1/servers");
  await alert.getByRole("button", { name: "Réessayer" }).click();
  await expect(
    page.getByRole("heading", { name: "Serveurs", exact: true }),
  ).toBeVisible();
  await expect(page.getByRole("alert")).toHaveCount(0);
});

test("dashboard shows the server count and recent events", async ({ page }) => {
  await mockServers(page);
  await page.route("**/api/v1/events?*", (route) =>
    route.fulfill({
      json: {
        items: [
          {
            id: 2,
            created_at: "2026-12-04T18:05:00Z",
            level: "warning",
            kind: "server.deleted",
            message: "Serveur « Test » supprimé",
            server_id: null,
          },
          {
            id: 1,
            created_at: "2026-12-04T18:00:00Z",
            level: "info",
            kind: "server.created",
            message: "Serveur « Survie entre amis » créé",
            server_id: SERVER.id,
          },
        ],
      },
    }),
  );
  await page.goto("/");

  await expect(page.getByText("1 en cours d'exécution sur 2")).toBeVisible();
  const events = page.getByRole("list", { name: "Événements récents" }).getByRole("listitem");
  await expect(events).toHaveCount(2);
  await expect(events.first()).toContainText("Serveur « Test » supprimé");
  await expect(events.first().getByLabel("Avertissement")).toBeVisible();

  await page.getByRole("link", { name: "Voir les serveurs" }).click();
  await expect(page).toHaveURL(/\/servers$/);
});

test("dashboard shows empty servers and events from the real API", async ({
  page,
  request,
}) => {
  const servers = (await (await request.get("/api/v1/servers")).json()) as {
    total: number;
  };
  const events = (await (await request.get("/api/v1/events")).json()) as {
    items: unknown[];
  };
  test.skip(
    servers.total > 0 || events.items.length > 0,
    "la base e2e n'est pas vide",
  );

  await page.goto("/");

  await expect(page.getByText("Aucun serveur configuré")).toBeVisible();
  await expect(page.getByText("Aucun événement pour le moment.")).toBeVisible();
});

test("dashboard reports an events error without hiding the rest", async ({
  page,
}) => {
  await page.route("**/api/v1/events?*", (route) =>
    route.fulfill({
      status: 500,
      contentType: "application/json",
      body: ERROR_BODY,
    }),
  );
  await page.goto("/");

  await expect(page.getByRole("alert")).toContainText(
    "Impossible de charger les événements",
  );
  await expect(page.getByText("Processeur")).toBeVisible();
});

test("dashboard keeps the totals visible when all configured servers are stopped", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 740 });
  await page.route("**/api/v1/servers", (route) =>
    route.fulfill({ json: { items: [STOPPED], total: 1, running: 0 } }),
  );
  await page.goto("/");
  const card = page.getByRole("list", { name: "État des serveurs" }).locator("..");
  await expect(card).toContainText("0 en cours d'exécution sur 1");
  await expect(card.getByRole("term")).toHaveText(["Joueurs", "Processeur", "Mémoire"]);
  await expect(card.getByRole("definition")).toHaveCount(3);
  await expect(card.getByText("—", { exact: true })).toHaveCount(3);
  const termsFit = await card.getByRole("term").evaluateAll((terms) =>
    terms.every((term) => term.scrollWidth <= term.clientWidth),
  );
  expect(termsFit).toBe(true);
  await expect(card.getByRole("link", { name: STOPPED.name })).toBeVisible();
});

test("dashboard distinguishes missing CPU readings from a measured zero", async ({ page }) => {
  const metrics = {
    sampled_at: "2026-12-05T10:00:00Z",
    cpu_percent: null, memory_bytes: 1024 ** 3, players_online: 0, players_source: "msmp",
  };
  const server = { ...SERVER, process: { ...SERVER.process, metrics } };
  await page.route("**/api/v1/servers", (route) =>
    route.fulfill({ json: { items: [server], total: 1, running: 1 } }),
  );
  await page.goto("/");
  const card = page.getByRole("list", { name: "État des serveurs" }).locator("..");
  await expect(card.getByRole("definition").first()).toHaveText("0");
  await expect(card.getByRole("definition").nth(1).getByText("—")).toBeVisible();
  await expect(card).toContainText("1,0 Go");
});

test("dashboard adds up what the running servers use", async ({ page }) => {
  const GIB = 2 ** 30;
  const metrics = (cpu: number, memory: number, players: number, source: string) => ({
    sampled_at: "2026-12-05T10:00:00Z",
    cpu_percent: cpu,
    memory_bytes: memory,
    players_online: players,
    players_source: source,
  });
  const exact = { ...SERVER, process: { ...SERVER.process, metrics: metrics(6.5, 1.5 * GIB, 3, "msmp") } };
  const estimated = {
    ...SERVER,
    id: "c".repeat(32),
    name: "Ancienne version",
    process: { ...SERVER.process, pid: 5151, metrics: metrics(2, GIB, 1, "console") },
  };
  await page.route("**/api/v1/servers", (route) =>
    route.fulfill({ json: { items: [exact, estimated, STOPPED], total: 3, running: 2 } }),
  );
  await page.goto("/");

  const figures = page.getByRole("term");
  await expect(figures.filter({ hasText: "Joueurs" })).toBeVisible();
  const card = page.getByRole("list", { name: "État des serveurs" }).locator("..");
  await expect(card).toContainText("2 en cours d'exécution sur 3");
  await expect(card).toContainText("4"); // 3 + 1 players
  await expect(card.getByText("estimé")).toBeVisible();
  await expect(card).toContainText("8,5 %");
  await expect(card).toContainText("2,5 Go");

  const rows = page.getByRole("list", { name: "État des serveurs" }).getByRole("listitem");
  await expect(rows).toHaveCount(3);
  await expect(rows.nth(0)).toContainText("6,5 % · 1,5 Go · 3 joueurs");
  await expect(rows.nth(2)).toContainText("26.3 · port 25566");
  await rows.nth(1).getByRole("link", { name: "Ancienne version" }).click();
  await expect(page).toHaveURL(new RegExp(`/servers/${"c".repeat(32)}$`));
});

test("dashboard does not guess what an unmeasured server uses", async ({ page }) => {
  await mockServers(page); // the running server has no measure yet
  await page.goto("/");

  const card = page.getByRole("list", { name: "État des serveurs" }).locator("..");
  await expect(card.locator("dl")).toMatchAriaSnapshot(`
    - term: Joueurs
    - definition: Non mesuré
    - definition: Inconnu pour 1 serveur.
    - term: Processeur
    - definition: Non mesuré
    - definition: 1 pas encore mesuré.
    - term: Mémoire
    - definition: Non mesuré
    - definition: 1 pas encore mesuré.
  `);
  await expect(card.getByText("1 pas encore mesuré").first()).toBeVisible();
  await expect(card.getByText("Inconnu pour 1 serveur.")).toBeVisible();
});
