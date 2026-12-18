import { expect, test, type Page } from "@playwright/test";

// The backend is mocked: no Java process is started, no measure is invented
// by the interface itself.
const ID = "d".repeat(32);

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


const METRICS = {
  server_id: ID,
  status: "running",
  live: true,
  interval_seconds: 5,
  uptime_seconds: 60,
  memory_max_bytes: 2 ** 31,
  max_players: 20,
  players: { source: "msmp", online: 1, names: ["Alex"] },
  tps: null,
  samples: [],
};

type Lists = Record<string, unknown>;

const PLAYERS: Lists = {
  server_id: ID,
  running: true,
  online: { source: "msmp", online: 1, names: ["Alex"] },
  whitelist_enabled: true,
  whitelist: [{ name: "Alex", uuid: null }],
  operators: [{ name: "Steve", uuid: null, level: 4 }],
  banned_players: [
    {
      target: "Griefer",
      uuid: null,
      reason: "Grief du spawn",
      source: "Server",
      created: "2026-12-05T10:00:00+01:00",
      expires: null,
    },
  ],
  banned_ips: [],
  unreadable: [],
};

interface Sent {
  action: string;
  target?: string | null;
  reason?: string | null;
}

async function mockBackend(
  page: Page,
  players: Lists,
  answer: (sent: Sent) => { applied: boolean; players: Lists } | { status: number; code: string },
  server: Record<string, unknown> = SERVER,
) {
  const sent: Sent[] = [];
  await page.route("**/api/v1/servers", (route) =>
    route.fulfill({ json: { items: [server], total: 1, running: 1 } }),
  );
  await page.route(`**/api/v1/servers/${ID}/backups`, (route) =>
    route.fulfill({ json: { items: [], total_bytes: 0, job: null, schedule: { interval_hours: null, keep: 7 } } }),
  );
  await page.route(`**/api/v1/servers/${ID}/properties`, (route) =>
    route.fulfill({ json: { server_id: ID, status: "stopped", exists: true, generated: false, items: [] } }),
  );
  await page.route(`**/api/v1/servers/${ID}/metrics`, (route) => route.fulfill({ json: METRICS }));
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
  await page.route(`**/api/v1/servers/${ID}/players`, (route) => route.fulfill({ json: players }));
  await page.route(`**/api/v1/servers/${ID}/players/actions`, (route) => {
    const body = route.request().postDataJSON() as Sent;
    sent.push(body);
    const result = answer(body);
    if ("code" in result) {
      return route.fulfill({
        status: result.status,
        json: { error: { code: result.code, message: "x", details: [] } },
      });
    }
    return route.fulfill({ json: { command: body.action, ...result } });
  });
  return sent;
}

function section(page: Page, name: string) {
  return page.getByRole("region", { name });
}

test("shows the players, the whitelist, the operators and the bans", async ({ page }) => {
  await mockBackend(page, PLAYERS, () => ({ applied: true, players: PLAYERS }));
  await page.goto(`/servers/${ID}?onglet=joueurs`);

  await expect(section(page, "Connectés")).toContainText("Alex");
  await expect(section(page, "Liste blanche")).toContainText("Activée");
  await expect(section(page, "Opérateurs")).toContainText("Niveau 4");
  await expect(section(page, "Joueurs bannis")).toContainText("Grief du spawn · le 05/12/2026 · définitif");
  await expect(section(page, "Adresses IP bannies")).toContainText("Aucune adresse.");
});

test("adds a player to the whitelist, with what the server saved", async ({ page }) => {
  const after = { ...PLAYERS, whitelist: [...(PLAYERS.whitelist as unknown[]), { name: "Bob_2", uuid: null }] };
  const sent = await mockBackend(page, PLAYERS, () => ({ applied: true, players: after }));
  await page.goto(`/servers/${ID}?onglet=joueurs`);

  const whitelist = section(page, "Liste blanche");
  await whitelist.getByPlaceholder("Nom du joueur").fill("Bob_2");
  await whitelist.getByRole("button", { name: "Ajouter" }).click();

  await expect(whitelist).toContainText("Bob_2");
  await expect(page.getByRole("status").filter({ hasText: "Modification enregistrée" })).toBeVisible();
  expect(sent).toEqual([{ action: "whitelist_add", target: "Bob_2" }]);
});

test("an invalid name is refused before anything is sent", async ({ page }) => {
  const sent = await mockBackend(page, PLAYERS, () => ({ applied: true, players: PLAYERS }));
  await page.goto(`/servers/${ID}?onglet=joueurs`);

  const operators = section(page, "Opérateurs");
  await operators.getByPlaceholder("Nom du joueur").fill("op Bob");
  await operators.getByRole("button", { name: "Nommer" }).click();

  await expect(operators).toContainText("1 à 16 lettres, chiffres ou tirets bas (_).");
  expect(sent).toEqual([]);
});

test("a ban is confirmed first, with an optional reason", async ({ page }) => {
  const sent = await mockBackend(page, PLAYERS, () => ({ applied: true, players: PLAYERS }));
  await page.goto(`/servers/${ID}?onglet=joueurs`);

  const bans = section(page, "Joueurs bannis");
  await bans.getByPlaceholder("Nom du joueur").fill("Troll");
  await bans.getByRole("button", { name: "Bannir…" }).click();
  expect(sent).toEqual([]);

  const confirm = page.getByRole("alertdialog", { name: /^Bannir « Troll »/ });
  await confirm.getByLabel("Raison (facultative)").fill("Insultes");
  await confirm.getByRole("button", { name: "Bannir" }).click();

  await expect(confirm).toBeHidden();
  expect(sent).toEqual([{ action: "ban", target: "Troll", reason: "Insultes" }]);
});

test("a kick can be cancelled, and is only reported as sent", async ({ page }) => {
  const sent = await mockBackend(page, PLAYERS, () => ({ applied: false, players: PLAYERS }));
  await page.goto(`/servers/${ID}?onglet=joueurs`);

  const online = section(page, "Connectés");
  await online.getByRole("button", { name: "Expulser Alex" }).click();
  await page.getByRole("alertdialog", { name: "Expulser « Alex » ?" }).getByRole("button", { name: "Annuler" }).click();
  expect(sent).toEqual([]);

  await online.getByRole("button", { name: "Expulser Alex" }).click();
  await page.getByRole("alertdialog", { name: "Expulser « Alex » ?" }).getByRole("button", { name: "Expulser" }).click();

  await expect(page.getByRole("status").filter({ hasText: "Expulsion envoyée au serveur." })).toBeVisible();
  expect(sent).toEqual([{ action: "kick", target: "Alex", reason: null }]);
});

test("a change the server did not save is reported as only sent", async ({ page }) => {
  await mockBackend(page, PLAYERS, () => ({ applied: false, players: PLAYERS }));
  await page.goto(`/servers/${ID}?onglet=joueurs`);

  await section(page, "Liste blanche").getByRole("button", { name: "Retirer Alex" }).click();

  await expect(page.getByRole("status").filter({ hasText: "consultez la console" })).toBeVisible();
});

test("an error from the backend is shown", async ({ page }) => {
  await mockBackend(page, PLAYERS, () => ({ status: 409, code: "server_stopping" }));
  await page.goto(`/servers/${ID}?onglet=joueurs`);

  await section(page, "Opérateurs").getByRole("button", { name: "Retirer Steve" }).click();

  await expect(page.getByRole("alert").filter({ hasText: "Le serveur est en train de s'arrêter." })).toBeVisible();
});

test("a stopped server shows its lists, but they cannot be changed", async ({ page }) => {
  await mockBackend(
    page,
    { ...PLAYERS, running: false, online: null, unreadable: ["ops.json"] },
    () => ({ applied: true, players: PLAYERS }),
    { ...SERVER, status: "stopped", running: false, process: null },
  );
  await page.goto(`/servers/${ID}?onglet=joueurs`);

  await expect(page.getByText("Démarrez le serveur pour modifier ces listes")).toBeVisible();
  await expect(page.getByRole("alert").filter({ hasText: "Fichiers illisibles : ops.json." })).toBeVisible();
  await expect(section(page, "Connectés")).toContainText("Serveur arrêté.");
  await expect(section(page, "Liste blanche").getByRole("button", { name: "Retirer Alex" })).toBeDisabled();
  await expect(section(page, "Liste blanche").getByRole("button", { name: "Désactiver" })).toBeDisabled();
});
