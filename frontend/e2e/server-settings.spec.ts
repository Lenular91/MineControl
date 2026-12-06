import { expect, test, type Page } from "@playwright/test";

// The backend is mocked: the interface shows server.properties as the backend reads it.
const ID = "f".repeat(32);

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

type Item = Record<string, unknown> & { key: string; value: string | null };

function item(key: string, value: string | null, overrides: Partial<Item> = {}): Item {
  return {
    key,
    value,
    has_value: value !== "",
    kind: "text",
    category: null,
    minimum: null,
    maximum: null,
    lock: null,
    ...overrides,
  };
}

function generated(): Item[] {
  return [
    item("pvp", "true", { kind: "boolean", category: "game" }),
    item("server-port", "25565", { lock: "managed" }),
    item("view-distance", "10", { kind: "integer", category: "world", minimum: 2, maximum: 32 }),
    item("level-seed", "", { category: "world" }),
    item("online-mode", "true", { kind: "boolean", category: "players" }),
    item("rcon.password", null, { kind: "secret", category: "network", has_value: true }),
    item("management-server-secret", "abc", { lock: "managed" }),
    item("my-plugin.flag", "on"),
  ];
}

interface State {
  generated: boolean;
  items: Item[];
}

async function mockBackend(page: Page, state: State, server: Record<string, unknown> = SERVER) {
  const calls: unknown[] = [];
  const failure = { status: 503, json: { error: { code: "x", message: "x", details: [] } } };
  await page.route("**/api/v1/servers", (route) =>
    route.fulfill({ json: { items: [server], total: 1, running: server.running ? 1 : 0 } }),
  );
  await page.route(`**/api/v1/servers/${ID}/metrics`, (route) => route.fulfill(failure));
  await page.route(`**/api/v1/servers/${ID}/players`, (route) => route.fulfill(failure));
  await page.route(`**/api/v1/servers/${ID}/backups`, (route) => route.fulfill(failure));
  await page.route(`**/api/v1/servers/${ID}/files**`, (route) =>
    route.fulfill({ json: { server_id: ID, path: "", entries: [], truncated: false } }),
  );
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
  await page.route(`**/api/v1/servers/${ID}/properties`, (route) => {
    const request = route.request();
    if (request.method() === "PUT") {
      const body = request.postDataJSON() as { changes: Record<string, string>; remove: string[] };
      calls.push(body);
      state.items = state.items
        .filter((entry) => !body.remove.includes(entry.key))
        .map((entry) =>
          entry.key in body.changes && entry.kind !== "secret" ? { ...entry, value: body.changes[entry.key] ?? null } : entry,
        );
      for (const [key, value] of Object.entries(body.changes)) {
        if (!state.items.some((entry) => entry.key === key)) state.items.push(item(key, value));
      }
    }
    return route.fulfill({
      json: { server_id: ID, status: server.status, exists: true, generated: state.generated, items: state.items },
    });
  });
  return calls;
}

function section(page: Page) {
  return page.getByRole("form", { name: "Réglages du serveur" });
}

test("known keys are grouped by category, in French, with their key", async ({ page }) => {
  await mockBackend(page, { generated: true, items: generated() });
  await page.goto(`/servers/${ID}?onglet=reglages`);

  const form = section(page);
  const categories = form.getByRole("group", { name: "Catégories" });
  await expect(categories.getByRole("button")).toHaveText(["Jeu", "Monde", "Joueurs", "Réseau", "Autres", "Gérés par MineControl"]);
  await expect(form.getByLabel("Combats entre joueurs")).toBeChecked();
  await expect(form.getByText("pvp", { exact: true })).toBeVisible();

  await categories.getByRole("button", { name: "Monde" }).click();
  await expect(form.getByLabel("Distance d'affichage")).toHaveValue("10");

  await categories.getByRole("button", { name: "Gérés par MineControl" }).click();
  await expect(form).toContainText("server-port");
  await expect(form).toContainText("••••••");
  await expect(form).not.toContainText("abc");
});

test("changed values are checked, then only they are saved", async ({ page }) => {
  const state = { generated: true, items: generated() };
  const calls = await mockBackend(page, state);
  await page.goto(`/servers/${ID}?onglet=reglages`);
  const form = section(page);
  const save = form.getByRole("button", { name: "Enregistrer" });
  await expect(save).toBeDisabled();

  await form.getByLabel("Combats entre joueurs").uncheck();
  await form.getByRole("button", { name: "Monde" }).click();
  await form.getByLabel("Distance d'affichage").fill("40");
  await expect(form.getByText("Au plus 32.")).toBeVisible();
  await expect(save).toBeDisabled();
  await form.getByLabel("Distance d'affichage").fill("12");
  await expect(form.getByText("2 changements à enregistrer.")).toBeVisible();
  await save.click();

  await expect(form.getByRole("status").filter({ hasText: "Réglages enregistrés." })).toBeVisible();
  expect(calls).toEqual([{ changes: { pvp: "false", "view-distance": "12" }, remove: [] }]);
  await expect(form.getByLabel("Distance d'affichage")).toHaveValue("12");
  await expect(save).toBeDisabled();
});

test("a risky value shows a warning, and a secret is never shown", async ({ page }) => {
  const calls = await mockBackend(page, { generated: true, items: generated() });
  await page.goto(`/servers/${ID}?onglet=reglages`);
  const form = section(page);

  await form.getByRole("button", { name: "Joueurs" }).click();
  await form.getByLabel("Vérifier les comptes").uncheck();
  await expect(form.getByText("n'importe qui peut se connecter sous le nom d'un autre joueur")).toBeVisible();
  await form.getByLabel("Vérifier les comptes").check();

  await form.getByRole("button", { name: "Réseau" }).click();
  const password = form.getByLabel("Mot de passe RCON");
  await expect(password).toHaveValue("");
  await expect(password).toHaveAttribute("placeholder", "Défini : laissez vide pour le garder");
  await expect(form.getByText("Aucun changement.")).toBeVisible();
  await password.fill("n0uveau");
  await form.getByRole("button", { name: "Enregistrer" }).click();

  await expect(form.getByRole("status").filter({ hasText: "Réglages enregistrés." })).toBeVisible();
  expect(calls).toEqual([{ changes: { "rcon.password": "n0uveau" }, remove: [] }]);
  await expect(password).toHaveValue("");
});

test("other keys can be changed, removed and added", async ({ page }) => {
  const calls = await mockBackend(page, { generated: true, items: generated() });
  await page.goto(`/servers/${ID}?onglet=reglages`);
  const form = section(page);
  await form.getByRole("button", { name: "Autres" }).click();

  await form.getByRole("button", { name: "Supprimer my-plugin.flag" }).click();
  await expect(form.getByRole("button", { name: "Garder my-plugin.flag" })).toBeVisible();

  const add = form.getByRole("group", { name: "Ajouter un réglage" });
  await add.getByLabel("Nouveau réglage").fill("server-port");
  await add.getByRole("button", { name: "Ajouter" }).click();
  await expect(add.getByRole("alert")).toHaveText("Ce réglage est géré par MineControl.");
  await add.getByLabel("Nouveau réglage").fill("bad key");
  await add.getByRole("button", { name: "Ajouter" }).click();
  await expect(add.getByRole("alert")).toContainText("Lettres, chiffres");
  await add.getByLabel("Nouveau réglage").fill("custom.flag");
  await add.getByLabel("Valeur").fill("yes");
  await add.getByRole("button", { name: "Ajouter" }).click();
  await expect(form.getByLabel("Valeur de custom.flag")).toHaveValue("yes");

  await form.getByRole("button", { name: "Enregistrer" }).click();
  await expect(form.getByRole("status").filter({ hasText: "Réglages enregistrés." })).toBeVisible();
  expect(calls).toEqual([{ changes: { "custom.flag": "yes" }, remove: ["my-plugin.flag"] }]);
  await expect(form.getByRole("button", { name: "Supprimer my-plugin.flag" })).toHaveCount(0);
});

test("a running server saves for its next start", async ({ page }) => {
  await mockBackend(page, { generated: true, items: generated() }, RUNNING);
  await page.goto(`/servers/${ID}?onglet=reglages`);
  const form = section(page);

  await expect(form.getByText("les changements seront pris en compte à son prochain démarrage")).toBeVisible();
  await form.getByLabel("Combats entre joueurs").uncheck();
  await form.getByRole("button", { name: "Enregistrer" }).click();
  await expect(form.getByText("redémarrez le serveur pour les appliquer")).toBeVisible();
});

test("a starting server cannot be changed", async ({ page }) => {
  await mockBackend(page, { generated: true, items: generated() }, { ...RUNNING, status: "starting" });
  await page.goto(`/servers/${ID}?onglet=reglages`);
  const form = section(page);

  await expect(form.getByText("Le serveur démarre et réécrit ses réglages")).toBeVisible();
  await form.getByLabel("Combats entre joueurs").uncheck();
  await expect(form.getByRole("button", { name: "Enregistrer" })).toBeDisabled();
});

test("before the first start, only other keys can be added", async ({ page }) => {
  await mockBackend(page, {
    generated: false,
    items: [item("server-port", "25565", { lock: "managed" }), item("motd", "Salut", { lock: "managed" })],
  });
  await page.goto(`/servers/${ID}?onglet=reglages`);
  const form = section(page);

  await expect(form.getByText("Démarrez le serveur une fois")).toBeVisible();
  await expect(form.getByRole("group", { name: "Catégories" }).getByRole("button")).toHaveText([
    "Autres",
    "Gérés par MineControl",
  ]);
  await expect(form.getByText("Aucun autre réglage dans le fichier.")).toBeVisible();
});

test("a refused save is explained in French and keeps the changes", async ({ page }) => {
  await mockBackend(page, { generated: true, items: generated() });
  await page.route(`**/api/v1/servers/${ID}/properties`, (route) =>
    route.request().method() === "PUT"
      ? route.fulfill({ status: 409, json: { error: { code: "backup_running", message: "x", details: [] } } })
      : route.fallback(),
  );
  await page.goto(`/servers/${ID}?onglet=reglages`);
  const form = section(page);

  await form.getByLabel("Combats entre joueurs").uncheck();
  await form.getByRole("button", { name: "Enregistrer" }).click();
  await expect(form.getByRole("alert")).toHaveText("Une sauvegarde ou une restauration de ce serveur est déjà en cours.");
  await expect(form.getByLabel("Combats entre joueurs")).not.toBeChecked();
});
