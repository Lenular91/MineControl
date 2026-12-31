import { expect, test, type Page } from "@playwright/test";

// The evening of a minigames server (ADR 0054). The backend is mocked, with a small state.
const ID = "a".repeat(32);

function server(running: boolean, minigames = true) {
  return {
    id: ID, name: "Hanami", software: "paper", minecraft_version: "26.1.2", software_build: 12, loader_version: null,
    java_major: 25, memory_min_mb: 1024, memory_max_mb: 4096, port: 25565, max_players: 20, gamemode: "adventure",
    difficulty: "peaceful", motd: "Hanami", jvm_profile: "optimized", install_state: "installed",
    eula_accepted_at: "2026-12-14T18:00:00Z", running, status: running ? "running" : "stopped",
    process: running ? { pid: 42, started_at: "2026-12-14T18:00:00Z" } : null,
    created_at: "2026-12-14T17:00:00Z", updated_at: "2026-12-14T17:00:00Z",
    reliability: { restart_on_crash: false, daily_restart_time: null, start_with_app: false },
    open_to_friends: false, vanilla_optimized: false, minigames, fallen_kingdom: null,
    crash_restart: null, crash_restart_abandoned: false, scheduled_restart_at: null,
  };
}

function game(id: string, name: string, change: Record<string, unknown> = {}) {
  return { id, name, category: "Élimination", min_players: 2, ready: true, phase: "waiting", players: [], watching: [], ...change };
}

const EVENING = {
  games: [game("tnt_run", "TNT Run"), game("spleef", "Spleef")],
  online: ["Ana", "Bob", "Cyd"] as string[] | null,
  standings: [] as unknown[],
  rounds: [] as unknown[],
  round_count: 0,
  all_time_standings: [] as unknown[],
  all_time_round_count: 0,
  records: [] as unknown[] | null,
  started_at: null as string | null,
  update_available: false,
  points_paused: false,
  founder: null as string | null,
  admins: [] as string[],
  titles_ready: true,
  known_players: ["Ana", "Bob", "Cyd"],
};
const SCORES = {
  standings: [
    { place: 1, name: "Ana", points: 5, wins: 1, played: 2 },
    { place: 2, name: "Bob", points: 3, wins: 1, played: 2 },
  ],
  rounds: [
    {
      id: 1, game: "spleef", ended_at: "2026-12-22T20:00:00Z",
      results: [{ name: "Ana", place: 1, points: 3 }, { name: "Bob", place: 2, points: 0 }],
    },
  ],
  round_count: 1,
  all_time_standings: [
    { place: 1, name: "Bob", points: 41, wins: 12, played: 20 },
    { place: 2, name: "Ana", points: 30, wins: 8, played: 21 },
  ],
  all_time_round_count: 24,
};

interface Mock {
  view: typeof EVENING;
  sent: string[];
  refuse?: string;
}

async function open(page: Page, change: Partial<typeof EVENING> = {}, running = true): Promise<Mock> {
  const mock: Mock = { view: { ...EVENING, ...change }, sent: [] };
  await page.route("**/api/v1/servers", (route) => route.fulfill({ json: { items: [server(running)], total: 1, running: 1 } }));
  await page.route(`**/api/v1/servers/${ID}/**`, (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname.split(`/servers/${ID}/`)[1] ?? "";
    if (path === "minigames") return route.fulfill({ json: mock.view });
    if (path === "minigames/updates") {
      return route.fulfill({ json: { installed_revision: 50, available_revision: 51, previous_revision: null, step: null, history: [] } });
    }
    if (path.startsWith("minigames/")) {
      mock.sent.push(`${path.slice(10)} ${request.postData() ?? ""}`.trim());
      if (mock.refuse) return route.fulfill({ status: 409, json: { error: { code: mock.refuse, message: "x", details: [] } } });
      if (path.endsWith("evenings")) mock.view = { ...mock.view, standings: [], rounds: [], round_count: 0, started_at: "2026-12-22T20:30:00Z" };
      if (path.endsWith("update")) mock.view = { ...mock.view, update_available: false, games: EVENING.games };
      if (path.endsWith("titles")) mock.view = { ...mock.view, ...(request.postDataJSON() as Partial<typeof EVENING>) };
      return !/send|recall|announce/.test(path)
        ? route.fulfill({ json: mock.view })
        : route.fulfill({ status: 204 });
    }
    return route.fulfill({ status: 503, json: { error: { code: "x", message: "x", details: [] } } });
  });
  await page.routeWebSocket(/\/ws\/servers\/[^/]+\/console/, (ws) => {
    ws.send(JSON.stringify({ type: "snapshot", run: 1, live: true, source: "memory", after: 0, lines: [] }));
  });
  await page.goto(`/servers/${ID}?onglet=soiree`);
  return mock;
}

test("everyone is sent to a game", async ({ page }) => {
  const mock = await open(page);
  await expect(page.getByText("3 en ligne · au hub : Ana, Bob, Cyd")).toBeVisible();
  await expect(page.getByText("Le classement apparaît après la première manche.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Rappeler tout le monde au hub" })).toBeDisabled();
  await page.getByRole("button", { name: "Envoyer tout le monde à Spleef" }).click();
  await expect.poll(() => mock.sent).toEqual(['send {"game":"spleef"}']);
});

test("the games are shown by category", async ({ page }) => {
  const duel = game("bedwars", "BedWars", { category: "PvP" });
  await open(page, { games: [duel, game("tnt_run", "TNT Run"), game("spleef", "Spleef")] });
  await expect(page.getByRole("region", { name: "PvP" }).getByRole("listitem")).toHaveCount(1);
  await expect(page.getByRole("region", { name: "Élimination" }).getByRole("listitem")).toHaveCount(2);
});

test("a round in progress is shown and only stopped after a confirmation", async ({ page }) => {
  const playing = game("spleef", "Spleef", { phase: "playing", players: ["Ana", "Bob"], watching: ["Cyd"] });
  const mock = await open(page, { games: [game("tnt_run", "TNT Run"), playing] });
  const tile = page.getByRole("listitem", { name: "Spleef" });
  await expect(tile).toContainText("En cours");
  await expect(tile).toContainText("Ana, Bob");
  await expect(tile).toContainText("Regardent : Cyd");
  await expect(page.getByRole("button", { name: "Envoyer tout le monde à TNT Run" })).toBeDisabled();

  await page.getByRole("button", { name: "Rappeler tout le monde au hub" }).click();
  const dialog = page.getByRole("alertdialog", { name: "Arrêter la manche en cours ?" });
  await dialog.getByRole("button", { name: "Annuler" }).click();
  expect(mock.sent).toEqual([]);
  await page.getByRole("button", { name: "Rappeler tout le monde au hub" }).click();
  await dialog.getByRole("button", { name: "Rappeler au hub" }).click();
  await expect(dialog).toBeHidden();
  expect(mock.sent).toEqual(["recall"]);
});

test("the ranking is announced, then starts again from zero", async ({ page }) => {
  const mock = await open(page, SCORES);
  await expect(page.getByRole("row", { name: "1 Ana 1 / 2 5" })).toBeVisible();
  await expect(page.getByRole("list", { name: "Manches jouées" })).toContainText("1. Ana (3 points) · 2. Bob (0 point)");
  await page.getByRole("button", { name: "Afficher dans le chat" }).click();
  await expect.poll(() => mock.sent).toEqual(["announce"]);

  await page.getByRole("button", { name: "Nouvelle soirée" }).click();
  await expect(page.getByRole("alertdialog")).toContainText("Le classement général garde tous les points.");
  await page.getByRole("alertdialog").getByRole("button", { name: "Remettre à zéro" }).click();
  await expect(page.getByText("Aucune manche terminée pour l’instant.")).toBeVisible();
  expect(mock.sent).toEqual(["announce", "evenings"]);

  await page.getByRole("tab", { name: "Général" }).click();
  await expect(page.getByRole("row", { name: "1 Bob 12 / 20 41" })).toBeVisible();
  await expect(page.getByText("Toutes les manches depuis la première (24).")).toBeVisible();
  await expect(page.getByRole("button", { name: "Nouvelle soirée" })).toBeHidden();
});

test("each race shows who holds its record", async ({ page }) => {
  await open(page, {
    games: [game("spleef", "Spleef"), game("jump", "Jump")],
    records: [
      { game: "jump", map: "Ascension", name: "Ana", seconds: 63.25 },
      { game: "jump", map: "Falaise", name: null, seconds: null },
    ],
  });
  const jump = page.getByRole("region", { name: "Records de Jump" });
  await expect(jump.getByRole("listitem")).toHaveText(["AscensionAna1:03.25", "FalaiseÀ prendre"]);
  await expect(page.getByRole("region", { name: "Records de Spleef" })).toHaveCount(0);
});

test("older files have no records to show", async ({ page }) => {
  await open(page, { records: null });
  await expect(page.getByText("Prochain jeu")).toBeVisible();
  await expect(page.getByText("Records des parcours")).toHaveCount(0);
});

test("the founder and the admins get their titles", async ({ page }) => {
  const mock = await open(page, { admins: ["Cyd"] });
  const save = page.getByRole("button", { name: "Enregistrer" });
  await expect(save).toBeDisabled();
  await page.getByLabel("Fondateur").fill("Ana");
  await page.getByLabel("✿ Admins").fill("Bob");
  await page.getByLabel("✿ Admins").press("Enter");
  await page.getByRole("button", { name: "Retirer Cyd des admins" }).click();
  await expect(page.getByRole("list", { name: "Admins" })).toHaveText("Bob");
  await save.click();
  await expect(page.getByText("Titres enregistrés.")).toBeVisible();
  expect(mock.sent).toEqual(['titles {"founder":"Ana","admins":["Bob"]}']);

  await page.getByLabel("Fondateur").fill("bob");
  await expect(page.getByText("Un joueur porte un seul titre")).toBeVisible();
  await expect(save).toBeDisabled();
  await page.getByLabel("Fondateur").fill("");
  await save.click();
  await expect.poll(() => mock.sent.at(-1)).toBe('titles {"founder":null,"admins":["Bob"]}');
});

test("an older server is updated once stopped", async ({ page }) => {
  const older = { update_available: true, titles_ready: false, online: [], games: EVENING.games.map((item) => ({ ...item, ready: false })) };
  const mock = await open(page, older, false);
  await expect(page.getByText("Serveur éteint")).toBeVisible();
  await expect(page.getByText("Mettez les mini-jeux à jour pour voir les titres en jeu.")).toBeVisible();
  const card = page.getByRole("region", { name: "Mise à jour des mini-jeux" });
  await card.getByRole("button", { name: "Mettre à jour" }).click();
  const dialog = page.getByRole("alertdialog");
  await expect(dialog.getByRole("button", { name: "Annuler" })).toBeFocused(); // never the box to tick
  await dialog.getByLabel("Faire une sauvegarde du serveur avant").click();
  await dialog.getByRole("button", { name: "Mettre à jour" }).click();
  await expect(card).toBeHidden();
  expect(mock.sent).toEqual(['update {"backup":true}']);
});

test("the evening tells when the rounds give no points", async ({ page }) => {
  await open(page, { points_paused: true });
  await expect(page.getByRole("status", { name: "Points suspendus" })).toContainText("ne donnent pas de points");
});

test("a running older server must be stopped first", async ({ page }) => {
  await open(page, { update_available: true, games: EVENING.games.map((item) => ({ ...item, ready: false })) });
  await expect(page.getByText("Arrêtez d’abord le serveur pour l’installer.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Mettre à jour" })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Envoyer tout le monde à Spleef" })).toBeDisabled();
});

test("a refusal is explained", async ({ page }) => {
  const mock = await open(page);
  mock.refuse = "nobody_online";
  await page.getByRole("button", { name: "Envoyer tout le monde à Spleef" }).click();
  await expect(page.getByText("Personne n'est connecté au serveur.")).toBeVisible();
});

test("other servers have no evening", async ({ page }) => {
  await open(page);
  await page.route("**/api/v1/servers", (route) => route.fulfill({ json: { items: [server(true, false)], total: 1, running: 1 } }));
  await page.reload();
  await expect(page.getByRole("tab", { name: "Console" })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("tab", { name: "Soirée" })).toHaveCount(0);
});
