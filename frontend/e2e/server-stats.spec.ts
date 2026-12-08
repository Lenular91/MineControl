import { expect, test, type Page } from "@playwright/test";

// The backend is mocked: players' statistics (ADR 0033).
const ID = "9".repeat(32);
const ALEX = "0f4c8a2e-1b2c-4d5e-8f90-123456789abc";
const BOB = "9a8b7c6d-5e4f-4a3b-9c2d-1e0f9a8b7c6d";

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
  open_to_friends: false,
  crash_restart: null,
  crash_restart_abandoned: false,
  scheduled_restart_at: null,
};

function summary(play: number, deaths: number, mined: number) {
  return { play_ticks: play, deaths, mobs_killed: 0, blocks_mined: mined, distance_cm: 31_200, diamonds: 0 };
}

const TOTAL = {
  period: "total",
  history_since: null,
  names_ready: true,
  skipped: 0,
  reason: null,
  totals: summary(108_000, 7, 10),
  records: [
    { kind: "play_time", player_uuid: ALEX, player_name: "Alex", value: 72_000 },
    { kind: "deaths", player_uuid: BOB, player_name: "Bob", value: 5 },
  ],
  players: [
    { uuid: ALEX, name: "Alex", last_seen: "2026-12-08T10:00:00Z", summary: summary(72_000, 2, 10) },
    { uuid: BOB, name: "Bob", last_seen: "2026-12-08T09:00:00Z", summary: summary(36_000, 5, 0) },
  ],
};

const ALEX_SHEET = {
  uuid: ALEX,
  name: "Alex",
  last_seen: "2026-12-08T10:00:00Z",
  summary: summary(72_000, 2, 10),
  period: "total",
  history_since: null,
  names_ready: true,
  categories: [
    {
      category: "minecraft:mined",
      items: [
        { id: "minecraft:stone", label: "Pierre", translated: true, value: 8, unit: "count" },
        { id: "minecraft:diamond_ore", label: "Minerai de diamant", translated: true, value: 2, unit: "count" },
      ],
    },
    {
      category: "minecraft:custom",
      items: [{ id: "minecraft:walk_one_cm", label: "Distance parcourue à pied", translated: true, value: 31_200, unit: "cm" }],
    },
  ],
  daily_play: [
    { day: "2026-12-07", ticks: 36_000 },
    { day: "2026-12-08", ticks: 72_000 },
  ],
};

async function mockBackend(page: Page, answers: Record<string, unknown>) {
  const asked: string[] = [];
  const failure = { status: 503, json: { error: { code: "x", message: "x", details: [] } } };
  await page.route("**/api/v1/servers", (route) =>
    route.fulfill({ json: { items: [SERVER], total: 1, running: 0 } }),
  );
  for (const part of ["metrics", "players", "backups", "properties", "plugins", "friends"]) {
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
  await page.route(`**/api/v1/servers/${ID}/stats**`, (route) => {
    const url = new URL(route.request().url());
    const period = url.searchParams.get("period") ?? "total";
    const key = url.pathname.includes("/players/") ? `player:${period}` : period;
    asked.push(key);
    return route.fulfill({ json: answers[key] ?? answers.total });
  });
  return asked;
}

test("records, totals and the ranking sorted by column", async ({ page }) => {
  await mockBackend(page, { total: TOTAL });
  await page.goto(`/servers/${ID}?onglet=statistiques`);

  const records = page.getByRole("region", { name: "Records" });
  await expect(records.getByText("Le plus présent")).toBeVisible();
  await expect(records.getByText("1 h 00")).toBeVisible();
  await expect(records.getByText("Le plus de morts")).toBeVisible();
  await expect(page.getByText(/Totaux du serveur : 1 h 30 jouées · 7 morts/)).toBeVisible();

  const rows = page.getByRole("table", { name: "Classement des joueurs" }).getByRole("rowheader");
  await expect(rows).toHaveText(["Alex", "Bob"]);
  await page.getByRole("button", { name: "Morts" }).click();
  await expect(rows).toHaveText(["Bob", "Alex"]);
});

test("changing the period asks for it and keeps it in the address", async ({ page }) => {
  const asked = await mockBackend(page, {
    total: TOTAL,
    week: { ...TOTAL, period: "week", records: [], players: [{ ...TOTAL.players[1], summary: summary(1200, 0, 0) }] },
  });
  await page.goto(`/servers/${ID}?onglet=statistiques`);

  await page.getByRole("button", { name: "Cette semaine" }).click();

  await expect(page).toHaveURL(/periode=semaine/);
  await expect(page.getByRole("button", { name: "Cette semaine" })).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByText("Pas encore de record sur cette période.")).toBeVisible();
  expect(asked).toContain("week");
});

test("a player's sheet: figures, search and back to the ranking", async ({ page }) => {
  await mockBackend(page, { total: TOTAL, "player:total": ALEX_SHEET });
  await page.goto(`/servers/${ID}?onglet=statistiques`);

  await page.getByRole("table", { name: "Classement des joueurs" }).getByRole("button", { name: "Alex" }).click();

  await expect(page.getByRole("heading", { name: "Alex" })).toBeVisible();
  await expect(page.getByRole("img", { name: "Temps de jeu sur 2 jours" })).toBeVisible();
  await page.getByRole("searchbox", { name: "Rechercher une statistique" }).fill("diamant");
  await expect(page.getByText("Minerai de diamant")).toBeVisible();
  await expect(page.getByText("Pierre")).toHaveCount(0);
  await page.getByRole("searchbox", { name: "Rechercher une statistique" }).fill("pied");
  const all = page.getByRole("region", { name: "Toutes les statistiques" });
  await expect(all.getByText("Distance parcourue à pied")).toBeVisible();
  await expect(all.getByText("312 m", { exact: true })).toBeVisible();

  await page.getByRole("button", { name: "Classement" }).click();
  await expect(page.getByRole("table", { name: "Classement des joueurs" })).toBeVisible();
});

test("nobody played yet", async ({ page }) => {
  await mockBackend(page, { total: { ...TOTAL, reason: "no_players", players: [], records: [] } });
  await page.goto(`/servers/${ID}?onglet=statistiques`);

  await expect(page.getByRole("heading", { name: "Aucune statistique" })).toBeVisible();
});

test("a version without statistics", async ({ page }) => {
  await mockBackend(page, { total: { ...TOTAL, reason: "version_too_old", players: [], records: [] } });
  await page.goto(`/servers/${ID}?onglet=statistiques`);

  await expect(page.getByText("Cette version de Minecraft (avant 1.7.2) n'enregistre pas de statistiques.")).toBeVisible();
});

test("a short history is said", async ({ page }) => {
  await mockBackend(page, { total: TOTAL, month: { ...TOTAL, period: "month", history_since: "2026-12-08T09:00:00Z" } });
  await page.goto(`/servers/${ID}?onglet=statistiques&periode=mois`);

  await expect(page.getByText(/Historique depuis le .* : la période ne compte qu'à partir de là\./)).toBeVisible();
});
