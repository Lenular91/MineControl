import { expect, test, type Page } from "@playwright/test";

// Use local fixtures for populated libraries. No real server process is started.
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

test("the library pins favorites, remembers the view and combines filters", async ({ page }) => {
  await page.setViewportSize({ width: 1600, height: 900 });
  await mockServers(page);
  await page.goto("/servers");
  const cards = page.getByRole("article");
  const creative = page.getByRole("article", { name: "Serveur Créatif" });
  await expect(cards.first()).toContainText(SERVER.name);
  await creative.getByRole("button", { name: "Ajouter aux favoris" }).click();
  await expect(cards.first()).toContainText(STOPPED.name);
  await page.getByRole("button", { name: "Vue en liste" }).click();
  await page.reload();
  await expect(page.getByRole("button", { name: "Vue en liste" })).toHaveAttribute("aria-pressed", "true");
  await expect(cards.first()).toContainText(STOPPED.name);
  await expect(creative.getByRole("button", { name: "Retirer des favoris" })).toBeVisible();

  await page.getByRole("button", { name: "Favoris", exact: true }).click();
  await expect(cards).toHaveCount(1);
  await page.getByRole("combobox", { name: "État" }).selectOption("running");
  await expect(page.getByText("Aucun serveur ne correspond")).toBeVisible();
  await page.getByRole("button", { name: "Effacer les filtres" }).click();
  await expect(cards).toHaveCount(2);
  await creative.getByRole("button", { name: "Retirer des favoris" }).click();
  await expect(cards.first()).toContainText(SERVER.name);
  await page.getByRole("combobox", { name: "Trier les serveurs" }).selectOption("name");
  await expect(cards.first()).toContainText(STOPPED.name);
  await page.getByRole("searchbox").fill("creatif 25566 paper 26.3");
  await expect(cards).toHaveCount(1);
  await expect(creative.getByRole("button", { name: "Réinstaller" })).toBeVisible();
});

test("cover and category belong to the server id and follow the user between tabs", async ({ page, context }) => {
  await page.setViewportSize({ width: 1600, height: 900 });
  const other = await context.newPage();
  await mockServers(page);
  await mockServers(other);
  await page.goto("/servers");
  await other.goto("/servers");
  const active = page.getByRole("article", { name: "Serveur " + SERVER.name });
  const edit = active.getByRole("button", { name: "Personnaliser la fiche" });
  const dialog = page.getByRole("dialog");
  await edit.click();
  await dialog.getByRole("button", { name: "Boréal" }).click();
  await dialog.getByLabel("Catégorie").fill("  Équipe  ");
  await dialog.getByRole("button", { name: "Enregistrer" }).click();
  await expect(other.getByRole("article").first().locator('img[src="/themes/aurora.png"]')).toBeVisible();
  await expect(other.getByRole("article").last().locator('img[src="/themes/sakura.png"]')).toBeVisible();
  await page.getByRole("combobox", { name: "Catégorie" }).selectOption("Équipe");
  await expect(page.getByRole("article")).toHaveCount(1);
  await expect(active).toContainText("Équipe");
  await edit.click();
  await dialog.getByRole("button", { name: "Suivre le thème" }).click();
  await page.keyboard.press("Escape");
  await expect(active.locator('img[src="/themes/aurora.png"]')).toBeVisible();
  await expect(edit).toBeFocused();
  await other.close();
});

test("a local picture is validated, re-encoded, persisted and removable without uploading", async ({ page }) => {
  const writes: string[] = [];
  page.on("request", (request) => {
    if (request.method() !== "GET") writes.push(request.method());
  });
  await mockServers(page);
  await page.goto("/servers");
  const edit = page.getByRole("button", { name: "Personnaliser la fiche" }).first();
  const file = page.getByLabel("Fichier de couverture");
  await edit.click();
  await file.setInputFiles({ name: "test.svg", mimeType: "image/svg+xml", buffer: Buffer.from("<svg/>") });
  await expect(page.getByRole("dialog").getByRole("alert")).toContainText("PNG, JPEG ou WebP");
  await file.setInputFiles({ name: "bad.png", mimeType: "image/png", buffer: Buffer.from("abc") });
  await expect(page.getByRole("alert")).toContainText("Image illisible");
  await file.setInputFiles("public/themes/sakura.png");
  await expect(page.getByAltText("Aperçu de la couverture")).toHaveAttribute("src", /^data:image\/jpeg;base64,/);
  await page.getByRole("button", { name: "Enregistrer" }).click();
  await page.reload();
  const saved = page.getByRole("article").first().locator('img[src^="data:image/jpeg"]');
  await expect(saved).toBeVisible();
  await expect.poll(() => saved.evaluate((img: HTMLImageElement) => [img.naturalWidth, img.naturalHeight])).toEqual([1200, 400]);
  await edit.click();
  await page.getByRole("button", { name: "Suivre le thème" }).click();
  await page.getByRole("button", { name: "Enregistrer" }).click();
  await expect(saved).toHaveCount(0);
  expect(writes).toEqual([]);
});

test("the library rejects external artwork and preserves the draft when storage is full", async ({ page }) => {
  await page.addInitScript((id) => {
    localStorage.setItem("minecontrol.library.v1." + id, JSON.stringify({
      category: 8, cover: "https://invalid.example/file", visited: 1e30, favorite: "true",
    }));
    Storage.prototype.setItem = () => { throw new DOMException("Full", "QuotaExceededError"); };
  }, SERVER.id);
  await mockServers(page);
  await page.goto("/servers");
  const active = page.getByRole("article").first();
  await expect(active.locator('img[src="/themes/sakura.png"]')).toBeVisible();
  await expect(active.getByRole("button", { name: "Ajouter aux favoris" })).toBeVisible();
  await active.getByRole("button", { name: "Personnaliser la fiche" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Catégorie").fill("Mes amis");
  await dialog.getByRole("button", { name: "Enregistrer" }).click();
  await expect(dialog.getByRole("alert")).toContainText("Enregistrement impossible");
  await expect(dialog.getByLabel("Catégorie")).toHaveValue("Mes amis");
  await dialog.getByRole("button", { name: "Annuler" }).click();
  await expect(active).not.toContainText("Mes amis");
});

test("the last valid visit and its artwork reach the dashboard, starting only on explicit request", async ({ page }) => {
  const target = { ...STOPPED, install_state: "installed", open_to_friends: false };
  let starts = 0;
  await page.route("**/api/v1/servers", (route) =>
    route.fulfill({ json: { items: [SERVER, target], total: 2, running: 1 } }));
  await page.route("**/api/v1/servers/*/start", (route) => {
    expect(route.request().method()).toBe("POST");
    expect(route.request().url()).toContain(target.id);
    starts++;
    return route.fulfill({ status: 500, contentType: "application/json", body: ERROR_BODY });
  });
  await page.routeWebSocket(/\/ws\/servers\/[^/]+\/console/, (ws) => {
    ws.send(JSON.stringify({ type: "snapshot", run: 1, live: false, source: "memory", after: 0, lines: [] }));
  });
  await page.goto("/servers");
  const card = page.getByRole("article", { name: "Serveur Créatif" });
  await card.getByRole("button", { name: "Personnaliser la fiche" }).click();
  await page.getByRole("button", { name: "Boréal" }).click();
  await page.getByRole("button", { name: "Enregistrer" }).click();
  await card.getByRole("link", { name: "Créatif" }).click();
  // The list card has the same heading: wait for the server page itself and its recorded visit.
  await expect(page).toHaveURL(new RegExp(`/servers/${target.id}$`));
  await expect(page.getByRole("tablist", { name: "Sections du serveur" })).toBeVisible();
  await expect(card.locator('img[src="/themes/aurora.png"]')).toBeVisible();
  await expect.poll(() => page.evaluate((id) => {
    const raw = localStorage.getItem("minecontrol.library.v1." + id);
    return raw ? (JSON.parse(raw) as { visited: number }).visited : 0;
  }, target.id)).toBeGreaterThan(0);
  await page.goto("/");
  const recent = page.getByRole("list", { name: "État des serveurs" }).getByRole("listitem").first();
  await expect(recent).toContainText("Dernier serveur consulté");
  await expect(recent.getByRole("link", { name: "Ouvrir" })).toHaveAttribute("href", "/servers/" + target.id);
  await expect(recent.locator('img[src="/themes/aurora.png"]')).toBeVisible();
  expect(starts).toBe(0);
  await recent.getByRole("button", { name: "Démarrer" }).click();
  await expect(recent.getByRole("alert")).toContainText("Démarrage impossible");
  expect(starts).toBe(1);
});

test("the dashboard leaves Internet access, license and installation decisions on the server page", async ({ page }) => {
  for (const overrides of [
    {}, // no reliable indication of Internet access
    { open_to_friends: true },
    { open_to_friends: false, eula_accepted_at: null },
    { open_to_friends: false, install_state: "failed" },
    { open_to_friends: false, crash_restart_abandoned: true },
  ]) {
    const server = { ...STOPPED, install_state: "installed", ...overrides };
    await page.route("**/api/v1/servers", (route) => route.fulfill({ json: { items: [server], total: 1, running: 0 } }));
    await page.goto("/");
    await expect(page.getByRole("link", { name: "Ouvrir", exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: "Démarrer" })).toHaveCount(0);
    if (overrides.open_to_friends) await expect(page.getByText("Accès Internet demandé")).toBeVisible();
  }
});

test("small screens keep all actions, filters and artwork controls within reach at 120%", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 740 });
  await page.addInitScript(() => { localStorage.setItem("minecontrol.appearance.v2", JSON.stringify({ scale: 120 })); });
  await mockServers(page);
  await page.goto("/servers");
  const overflow = () => page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  await page.getByRole("button", { name: "Filtres et tri" }).click();
  await page.getByRole("combobox", { name: "État" }).selectOption("running");
  await expect(page.getByRole("article")).toHaveCount(1);
  const separated = () => page.getByRole("article").evaluate((article) => {
    const status = article.querySelector("[data-slot=badge]")?.getBoundingClientRect();
    const star = article.querySelector("button[aria-pressed]")?.getBoundingClientRect();
    return status && star && status.right <= star.left;
  });
  expect(await separated()).toBe(true);
  await page.getByRole("button", { name: "Personnaliser la fiche" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Catégorie").fill("a".repeat(32));
  expect(await dialog.evaluate((el) => el.scrollWidth - el.clientWidth)).toBe(0);
  await dialog.getByRole("button", { name: "Enregistrer" }).click();
  await expect(dialog).toHaveCount(0);
  expect(await overflow()).toBe(0);
  await page.getByRole("button", { name: "Vue en liste" }).click();
  await expect(page.getByRole("link", { name: "Console" })).toBeVisible();
  expect(await separated()).toBe(true);
  expect(await overflow()).toBe(0);
  await page.getByRole("button", { name: "Autres actions" }).click();
  await expect(page.getByRole("menuitem", { name: "Exporter" })).toBeVisible();
  await expect(page.getByRole("menuitem", { name: "Supprimer" })).toHaveCount(0);
});

test("visit history is optional and clearing local choices requires confirmation", async ({ page }) => {
  await page.setViewportSize({ width: 1600, height: 900 });
  await mockServers(page);
  await page.goto("/servers");
  const key = "minecontrol.library.v1." + STOPPED.id;
  await page.evaluate((key) => {
    localStorage.setItem("other", "kept");
    localStorage.setItem(key, JSON.stringify({ visited: 1700000000000, category: "Sandbox" }));
  }, key);
  await page.reload();
  await page.getByRole("combobox", { name: "Trier les serveurs" }).selectOption("recent");
  await expect(page.getByRole("article").first()).toContainText(STOPPED.name);
  await page.goto("/settings?section=privacy");
  await page.getByRole("switch", { name: "Mémoriser les serveurs consultés" }).click();
  await page.goto("/servers");
  await expect(page.getByRole("article").first()).toContainText(SERVER.name);
  await expect(page.getByRole("article").last().getByText("Sandbox")).toBeVisible();
  await expect(page.getByText(/Consulté le/)).toHaveCount(0);
  await page.goto("/");
  await expect(page.getByRole("list", { name: "État des serveurs" })).toBeVisible();
  await expect(page.getByText("Dernier serveur consulté")).toHaveCount(0);
  await page.goto("/settings?section=privacy");
  const clear = page.getByRole("button", { name: "Effacer mes choix" });
  await clear.click();
  await page.keyboard.press("Escape");
  await expect(clear).toBeEnabled();
  expect(await page.evaluate((key) => localStorage.getItem(key), key)).toContain("Sandbox");
  await clear.click();
  await page.getByRole("alertdialog").getByRole("button", { name: "Effacer" }).click();
  await expect(clear).toBeDisabled();
  expect(await page.evaluate((key) => [localStorage.getItem(key), localStorage.getItem("other")], key)).toEqual([null, "kept"]);
  await page.goto("/servers");
  await expect(page.getByRole("article")).toHaveCount(2);
});

test("the dashboard starts the only eligible server and reflects its new state", async ({ page }) => {
  let starts = 0;
  const server = { ...STOPPED, install_state: "installed", open_to_friends: false };
  const ready = { ...server, status: "running", running: true, process: SERVER.process };
  await page.route("**/api/v1/servers", (route) =>
    route.fulfill({ json: { items: [starts ? ready : server], total: 1, running: starts } }));
  await page.route("**/api/v1/servers/*/start", (route) => {
    starts++;
    return route.fulfill({ json: ready });
  });
  await page.goto("/");
  await expect(page.getByText("Accès rapide")).toBeVisible();
  const start = page.getByRole("button", { name: "Démarrer" });
  await start.click();
  await expect(page.getByText("1 en cours d'exécution sur 1")).toBeVisible();
  await expect(start).toHaveCount(0);
  expect(starts).toBe(1);
});

test("the library opens the export panel and respects the banner preference", async ({ page }) => {
  await page.addInitScript(() => { localStorage.setItem("minecontrol.appearance.v2", JSON.stringify({ banner: false })); });
  await page.setViewportSize({ width: 320, height: 760 });
  await mockServers(page);
  await page.route("**/api/v1/servers/*/export", (route) => route.fulfill({ json: null }));
  await page.goto("/servers");
  await page.getByRole("article").first().getByRole("button", { name: "Autres actions" }).click();
  await page.getByRole("menuitem", { name: "Exporter" }).click();
  const panel = page.getByRole("group", { name: "Exporter ce serveur" });
  await expect(panel.getByRole("button", { name: "Exporter le serveur" })).toBeEnabled();
  await expect(panel.getByRole("button", { name: "Exporter la carte seule" })).toBeEnabled();
  await expect(page.locator('article img[src^="/themes/"]')).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBe(0);
});
