import { expect, test, type Page } from "@playwright/test";

// The game master's tab of a Fallen Kingdom server (ADR 0042). The backend is mocked, with a small state.
const ID = "e".repeat(32);

const RULE_SPECS = [
  { name: "pvpCap", kind: "day", group: "calendrier", label: "Jour du PvP", minimum: 1, maximum: 99 },
  { name: "netherCap", kind: "day", group: "calendrier", label: "Jour d'ouverture du Nether", minimum: 1, maximum: 99 },
  { name: "tntCap", kind: "day", group: "calendrier", label: "Jour des assauts", minimum: 1, maximum: 99 },
  { name: "endCap", kind: "day", group: "calendrier", label: "Jour d'ouverture de l'End", minimum: 1, maximum: 99 },
  { name: "dayDuration", kind: "minutes", group: "calendrier", label: "Durée d'un jour (minutes)", minimum: 1, maximum: 120 },
  { name: "friendlyFire", kind: "bool", group: "combat", label: "Tir ami", minimum: null, maximum: null },
];
const DEFAULTS: [string, string][] = [
  ["Rouge", "rouge"],
  ["Bleu", "bleu"],
  ["Vert", "vert"],
  ["Jaune", "jaune"],
  ["Violet", "violet"],
];

function server(running: boolean) {
  return {
    id: ID,
    name: "FK Noël",
    software: "paper",
    minecraft_version: "26.3",
    software_build: 12,
    loader_version: null,
    java_major: 25,
    memory_min_mb: 1024,
    memory_max_mb: 4096,
    port: 25565,
    max_players: 10,
    gamemode: "survival",
    difficulty: "normal",
    motd: "Fallen Kingdom",
    jvm_profile: "optimized",
    install_state: "installed",
    eula_accepted_at: "2026-12-14T18:00:00Z",
    running,
    status: running ? "running" : "stopped",
    process: running ? { pid: 42, started_at: "2026-12-14T18:00:00Z" } : null,
    created_at: "2026-12-14T17:00:00Z",
    updated_at: "2026-12-14T17:00:00Z",
    reliability: { restart_on_crash: false, daily_restart_time: null, start_with_app: false },
    open_to_friends: false,
    vanilla_optimized: false,
  minigames: false,
    fallen_kingdom: { combat: "modern_old_combat", expected_players: 10, border_side: 1300 },
    crash_restart: null,
    crash_restart_abandoned: false,
    scheduled_restart_at: null,
  };
}

function splits(players: number) {
  const result = [];
  for (let teams = 2; teams <= Math.min(8, players); teams++) {
    const size = Math.floor(players / teams);
    const extra = players % teams;
    const sizes = [...Array<number>(extra).fill(size + 1), ...Array<number>(teams - extra).fill(size)];
    result.push({ sizes, label: sizes.join("v"), even: extra === 0 });
  }
  return result;
}

interface Team {
  name: string;
  color: string;
  players: string[];
  x: number;
  z: number;
  radius: number;
  block: string | null;
  manual: boolean;
}

interface Scored { name: string; color: string | null; captured: boolean | null; players: { name: string; kills: number; deaths: number }[] }
interface Scores { saved_at: string | null; day: number | null; standing: string | null; teams: Scored[] }
interface Report extends Omit<Scores, "saved_at"> { id: number; ended_at: string; winner: string | null }

interface State {
  world?: string;
  version?: string;
  spots?: { name: string; x: number; y: number; z: number }[];
  target?: number;
  installed?: boolean;
  automatic?: boolean;
  guarded?: boolean;
  requested?: string;
  sites?: { x: number; z: number; radius: number }[];
  visiting?: boolean;
  arena?: { capacity: number; x: number; z: number; side: number };
  running: boolean;
  expected: number;
  master: string | null;
  teams: Team[];
  rules: Record<string, number | boolean>;
  pending: boolean;
  live: { pending?: string; last_phase?: string; day_source?: string; phase: string; day: number | null; read_at: string | null; autosave?: boolean };
  backup: boolean;
  launchError: string | null;
  requests: { method: string; path: string; body: unknown }[];
  refuse: Record<string, { status: number; code: string }>;
  chests?: { key: string; x: number; y: number; z: number; day: number; seconds: number; name: string; state: string }[];
  plugin?: Record<string, unknown>;
  scans?: number;
  locating?: boolean;
  masterOffline?: boolean;
  legacy?: boolean;
  plan?: { mode: "load" | "generate" | "none"; bases: number; chunks: number; missing: number };
  preload?: { ready: number; bases: number; launch: boolean } | null;
  current: Scores | null;
  reports: Report[];
}

const ITEMS = [
  { id: "dark_oak_log", name: "Bûche de chêne noir", category: "construction", stack: 64 },
  { id: "golden_apple", name: "Pomme dorée", category: "nourriture", stack: 64 },
  { id: "diamond_sword", name: "Épée en diamant", category: "combat", stack: 1 },
];
const PIXEL = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=";

function chestContent(slots: unknown[] = []) {
  const all: unknown[] = Array<unknown>(27).fill(null);
  all[13] = { item: "dark_oak_log", amount: 32, protected: false };
  slots.forEach((slot, i) => { if (slot) all[i] = slot; });
  return { token: "b".repeat(24), slots: all };
}

function side(players: number) {
  return Math.max(500, Math.min(2000, 300 + 100 * players));
}

function view(state: State) {
  return {
    target_teams: state.target ?? null, original: null,
    arena: state.arena ?? null, capacities: {}, requested_map: state.requested ?? "",
    automatic: state.automatic ?? false,
    guarded: state.guarded ?? true,
    world: state.world ?? "world",
    tour: state.visiting ? { team: "Rouge", number: 1, total: 2, state: "visiting" } : null,
    plans: [{ world: "arena", teams: 2, players: 10 }],
    combat: "modern_old_combat",
    expected_players: state.expected,
    border_side: side(state.expected),
    game_master: state.master,
    teams: state.teams,
    rules: state.rules,
    rules_pending: state.pending,
    splits: splits(state.expected),
    live: { autosave: true, ...state.live },
    has_pregame_backup: state.backup,
    launching: Boolean(state.preload),
    preload: state.preload ?? null,
    launch_error: state.launchError,
    rule_specs: RULE_SPECS,
    plugin_rules: state.plugin ?? null,
    colors: ["rouge", "bleu", "vert", "jaune", "violet", "orange", "cyan", "rose"],
  };
}

async function mockBackend(page: Page, options: { running?: boolean } = {}): Promise<State> {
  const state: State = {
    running: options.running ?? true,
    expected: 10,
    master: null,
    teams: [],
    rules: {},
    pending: false,
    live: { phase: "unknown", day: null, read_at: null },
    backup: false,
    launchError: null,
    requests: [],
    refuse: {},
    current: null,
    reports: [],
  };
  await page.route("**/api/v1/servers", (route) =>
    route.fulfill({ json: { items: [{ ...server(state.running), minecraft_version: state.version ?? "26.3" }], total: 1, running: state.running ? 1 : 0 } }),
  );
  await page.route(`**/api/v1/servers/${ID}/**`, (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname.split(`/servers/${ID}/`)[1] ?? "";
    if (path === "backups") return route.fulfill({ json: { items: [], job: null } });
    if (path === "console/commands") return route.fulfill({ json: { items: [] } });
    if (path === "players") {
      return route.fulfill({
        json: {
          server_id: ID,
          running: state.running,
          online: null,
          whitelist_enabled: true,
          whitelist: ["Alice", "Bob", "Carol", "Maitre"].map((name) => ({ name, uuid: null })),
          operators: [],
          banned_players: [],
          banned_ips: [],
          unreadable: [],
        },
      });
    }
    if (path === "worlds") {
      return route.fulfill({ json: { current: "world", busy: false, pregen_pending: false,
        worlds: ["world","Désert","Arena"].map((name) => ({ name, nether: false, end: false, modified_at: "2026-12-19T13:00:00Z" })) } });
    }
    if (path === "fk/terrain" && state.sites) {
      state.scans = (state.scans ?? 0) + 1;
      return route.fulfill({ json: {
        token: String(state.scans % 10).repeat(32), world: "world", x: -650, z: -650, size: 1300,
        png: "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=",
        chunks: 300, skipped: 0, clipped: false, sites: state.sites,
        assigned: state.sites.length < state.teams.length ? [] : state.sites.slice(0, state.teams.length),
        proposed: { capacity: state.sites.length, x: 0, z: 0, side: 1300 },
      } });
    }
    if (path === "fk/terrain/apply" && state.sites) {
      state.requests.push({ path, method: request.method(), body: request.postDataJSON() });
      const stale = state.refuse["fk/terrain/apply"];
      if (stale) {
        delete state.refuse["fk/terrain/apply"];
        return route.fulfill({ status: stale.status, json: { error: { code: stale.code, message: "x", details: [] } } });
      }
      state.arena = { capacity: state.sites.length, x: 0, z: 0, side: 1300 };
      state.teams = state.teams.map((team,i) => ({ ...team, ...state.sites?.[i], manual: true }));
      return route.fulfill({ json: view(state) });
    }
    if (path === "fk/tour") {
      state.visiting = request.method() !== "DELETE";
      return route.fulfill(state.visiting ? { json: view(state) } : { status: 204 });
    }
    if (path === "fk/terrain") return route.fulfill({ status: 422, json: { error: { code: "fk_no_terrain", message: "x", details: [] } } });
    if (path === "fk/arena") {
      const body = request.postDataJSON() as { arena: NonNullable<State["arena"]> };
      state.arena = body.arena;
      state.requested = "";
      return route.fulfill({ json: view(state) });
    }
    if (path === "fk/guard") {
      state.guarded = (request.postDataJSON() as { enabled: boolean }).enabled;
      return route.fulfill({ json: view(state) });
    }
    if (path === "fk/automatic") state.automatic = (request.postDataJSON() as { enabled: boolean }).enabled;
    if (["fk/tools", "fk/automatic", "fk/chat"].includes(path)) {
      state.requests.push({ method: request.method(), path, body: request.postDataJSON() });
      return route.fulfill({ status: 204 });
    }
    if (path === "worlds/fk-install") {
      state.requests.push({ method: request.method(), path, body: request.postDataJSON() });
      return route.fulfill({ status: 201, json: { name: "FK_hanami_0011aabb" } });
    }
    if (!path.startsWith("fk")) {
      return route.fulfill({ status: 503, json: { error: { code: "x", message: "x", details: [] } } });
    }
    const method = request.method();
    const body: unknown = method === "GET" ? null : request.postDataJSON();
    if (method !== "GET") state.requests.push({ method, path, body });
    const refused = state.refuse[path];
    if (refused) {
      return route.fulfill({ status: refused.status, json: { error: { code: refused.code, message: "x", details: [] } } });
    }
    if (path === "fk/preload" && method === "GET") {
      return route.fulfill({ json: state.plan ?? { mode: "load", bases: 2, chunks: 882, missing: 0 } });
    }
    if (path === "fk/preload") state.preload = { ready: 0, bases: 2, launch: false };
    if (path === "fk/preload/skip") state.preload = null;
    if (path.startsWith("fk/reports")) {
      const [, , id, action] = path.split("/");
      const report = state.reports.find((one) => String(one.id) === id);
      if (action === "announce") return route.fulfill({ status: 204 });
      if (action === "winner" && report) report.winner = (body as { winner: string | null }).winner;
      if (method === "DELETE") {
        state.reports = state.reports.filter((one) => one !== report);
        return route.fulfill({ status: 204 });
      }
      if (method === "POST" && state.current?.saved_at) keepScores(state, state.current.saved_at);
      return route.fulfill({ json: { current: state.current, reports: state.reports } });
    }
    if (path === "fk/locks") return route.fulfill({status:204});
    if (path === "fk/roster") {
      state.locating = new URL(request.url()).searchParams.get("locate") === "true";
      const location = (dimension: string, x: number) => state.locating ? { dimension, x, y: 67, z: 31 } : null;
      return route.fulfill({ json: { supported: !state.legacy, players: [
        { name: "Alice", location: location("minecraft:overworld", -125) },
        { name: "Bob", location: location("minecraft:the_nether", 23) },
        ...(state.masterOffline ? [] : [{ name: "Maitre", location: location("minecraft:overworld", 176) }]),
      ] } });
    }
    if (path === "fk/join") return route.fulfill({ status: 204 });
    if (path === "fk/world/save") return route.fulfill({ status: 204 });
    if (path === "fk/spots") return route.fulfill({ json: state.spots ?? [] });
    if (path === "fk/chests") return route.fulfill({ json: state.chests ?? [] });
    if (path.endsWith("/open")) return route.fulfill({ json: chestContent() });
    if (path.endsWith("/tp")) return route.fulfill({ status: 204 });
    if (path.startsWith("fk/chests/")) return route.fulfill({ json: { ...chestContent((body as { slots: unknown[] }).slots), token: "c".repeat(24) } });
    if (path === "fk/teams/split") {
      const sizes = (body as { sizes: number[] }).sizes;
      const radius = 0.3 * side(state.expected);
      state.teams = sizes.map((_, index) => ({
        name: DEFAULTS[index]?.[0] ?? "X",
        color: DEFAULTS[index]?.[1] ?? "rouge",
        players: [],
        x: Math.round(radius * Math.cos((2 * Math.PI * index) / sizes.length) + 0),
        z: Math.round(radius * Math.sin((2 * Math.PI * index) / sizes.length) + 0),
        radius: 15,
        block: null,
        manual: false,
      }));
    } else if (path === "fk/teams") {
      const saved = body as { game_master: string | null; teams: Team[] };
      state.master = saved.game_master;
      state.teams = saved.teams;
    } else if (path === "fk/players") {
      state.target = (body as {teams:number}).teams;
      state.expected = (body as { expected_players: number }).expected_players;
    } else if (path === "fk/rules") {
      state.rules = { ...state.rules, ...(body as { rules: Record<string, number> }).rules };
      state.pending = !state.running;
    } else if (path === "fk/prepare") {
      return route.fulfill({
        json: [
          { label: "Langue du plugin en français", ok: true, detail: null },
          { label: "Combat 1.8 pour tous (OldCombatMechanics)", ok: false, detail: "Configuration introuvable." },
        ],
      });
    } else if (path.startsWith("fk/bases/")) {
      return route.fulfill({ json: { command: "/fk team setBase Rouge 15" } });
    } else if (path === "fk/game/start") {
      state.backup = true;
      state.live.phase = "started";
    } else if (path === "fk/game/pause") {
      state.live.phase = "paused";
    } else if (path === "fk/game/resume") {
      state.live.phase = "started";
    } else if (path === "fk/game/stop") {
      state.live = { phase: "waiting", day: null, read_at: null, autosave: false };
      if (state.current) keepScores(state, "2026-12-26T16:20:00Z");
      state.current = null;
    }
    return route.fulfill({ json: view(state) });
  });
  await page.route("**/api/v1/fk/items?*", (route) => route.fulfill({ json: ITEMS }));
  await page.route("**/api/v1/fk/items/*/*.png", (route) =>
    route.fulfill({ contentType: "image/png", body: Buffer.from(PIXEL, "base64") }));
  await page.routeWebSocket(/\/ws\/servers\/[^/]+\/console/, (ws) => {
    ws.send(JSON.stringify({ type: "snapshot", run: 1, live: true, source: "memory", after: 0, lines: [] }));
  });
  return state;
}

/** What the backend does with the scores of a finished game: the newest report first. */
function keepScores(state: State, ended_at: string) {
  if (!state.current) return;
  const { day, standing, teams } = state.current;
  state.reports.unshift({ id: state.reports.length + 1, ended_at, day, standing, teams, winner: null });
}

function gameScores(): Scores {
  return {
    saved_at: "2026-12-26T16:15:00Z", day: 4, standing: "Rouge",
    teams: [
      { name: "Bleu", color: "#5555ff", captured: true, players: [{ name: "Bob", kills: 3, deaths: 1 }] },
      { name: "Rouge", color: "#ff5555", captured: false, players: [{ name: "Alice", kills: 1, deaths: 2 }, { name: "Carol", kills: 0, deaths: 0 }] },
    ],
  };
}

async function open(page: Page) {
  await page.goto(`/servers/${ID}?onglet=fk`);
  await expect(page.getByRole("tab", { name: "Fallen Kingdom" })).toHaveAttribute("aria-selected", "true");
}

function last(state: State, path: string) {
  return state.requests.filter((request) => request.path === path).at(-1)?.body;
}

test("splits the players into teams, with a game master aside", async ({ page }) => {
  const state = await mockBackend(page);
  await open(page);

  await page.getByRole("button", {name:"Équipes", exact:true}).click();
  const proposals = page.getByRole("group", { name: "Répartitions proposées" });
  await expect(proposals.getByRole("button", { name: /^5v5/ })).toBeVisible();
  await expect(proposals.getByRole("button", { name: /^2v2v2v2v2/ })).toBeVisible();
  await expect(page.getByText("Aucune équipe. Ajoutez un nom et une couleur dans Équipes.")).toBeVisible();

  await proposals.getByRole("button", { name: /^5v5/ }).click();
  await expect(page.getByRole("region", { name: "Équipe Rouge" })).toBeVisible();
  await expect(page.getByRole("region", { name: "Équipe Bleu" })).toBeVisible();
  expect(last(state, "fk/teams/split")).toEqual({ sizes: [5, 5] });

  await page.getByRole("button", {name:"Joueurs",exact:true}).click();
  // Players added to Rouge, one moved to Bleu.
  for (const name of ["Alice", "Bob", "Maitre"]) {
    await page.getByLabel("Ajouter un joueur à Rouge").fill(name);
    await page.getByLabel("Ajouter un joueur à Rouge").press("Enter");
  }
  await page.getByLabel("Déplacer Bob").selectOption("Bleu");
  await expect(page.getByRole("region", { name: "Équipe Bleu" })).toContainText("Bob");
  await page.getByRole("button", {name:"Équipes",exact:true}).click();
  // The game master may also play in a team.
  await page.getByLabel("Maître du jeu").fill("Maitre");
  await expect(page.getByRole("region", { name: "Équipe Rouge" })).toContainText("2 joueurs");
  await expect(page.getByText("Modifications non enregistrées.")).toBeVisible();

  await page.getByRole("button", { name: "Enregistrer les équipes" }).click();

  await expect(page.getByText("Modifications non enregistrées.")).toHaveCount(0);
  const saved = last(state, "fk/teams") as { game_master: string; teams: Team[] };
  expect(saved.game_master).toBe("Maitre");
  expect(saved.teams.map((team) => [team.name, team.players])).toEqual([
    ["Rouge", ["Alice", "Maitre"]],
    ["Bleu", ["Bob"]],
  ]);

  // A new split replaces placed players: confirmed first.
  await proposals.getByRole("button", { name: /^2v2v2v2v2/ }).click();
  await expect(page.getByRole("alertdialog", { name: "Remplacer les équipes ?" })).toBeVisible();
  await page.getByRole("button", { name: "Annuler" }).click();
  expect(state.requests.filter((request) => request.path === "fk/teams/split")).toHaveLength(1);
});

test("the expected players can change at any time", async ({ page }) => {
  const state = await mockBackend(page);
  await open(page);
  await expect(page.getByText(/généré de 1300/)).toBeVisible();
  await page.getByLabel("Joueurs prévus").fill("41");
  await expect(page.getByRole("alert").filter({hasText:"2 à 40"})).toBeVisible();
  const confirm = page.getByRole("button",{name:"Valider le format"});
  await expect(confirm).toBeDisabled();
  await page.getByLabel("Joueurs prévus").fill("12");
  await page.getByLabel("Nombre d’équipes").fill("3");
  await expect(page.getByText("Flying Island")).toHaveCount(0);
  await expect(page.getByText("Fallen Kingdoms VIII")).toBeVisible();
  await confirm.click();
  await expect.poll(() => state.expected).toBe(12);
  await expect(page.getByText(/généré de 1500/)).toBeVisible();
  expect(last(state, "fk/players")).toEqual({ expected_players: 12, teams:3 });
});

test("goes to a base: link in the chat, command to copy", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  const state = await mockBackend(page);
  state.master = "Maitre";
  state.teams = [
    { name: "Rouge", color: "rouge", players: ["Alice"], x: 390, z: 0, radius: 15, block: null, manual: false },
    { name: "Bleu", color: "bleu", players: ["Bob"], x: -100, z: 50, radius: 15, block: null, manual: true },
  ];
  await open(page);
  await page.getByRole("button", { name: "Bases", exact: true }).click();

  const red = page.getByRole("listitem", { name: "Base de Rouge" });
  await expect(red.getByLabel("X de la base Rouge")).toHaveValue("390");
  await expect(page.getByRole("listitem", { name: "Base de Bleu" })).toContainText("Déplacée à la main");
  await red.getByRole("button", { name: "Aller à la base" }).click();

  await expect(page.getByText("Cliquez le lien dans votre chat pour poser la base de l'équipe Rouge.")).toBeVisible();
  await expect(page.getByText("/fk team setBase Rouge 15")).toBeVisible();
  await page.getByRole("button", { name: "Copier" }).click();
  await expect(page.getByRole("button", { name: "Copiée" })).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe("/fk team setBase Rouge 15");

  // A moved base must be saved before going there.
  await red.getByLabel("Z de la base Rouge").fill("20");
  await expect(red.getByRole("button", { name: "Aller à la base" })).toBeDisabled();
  await expect(page.getByText("Enregistrez d'abord les changements.")).toBeVisible();
});

test("an offline game master is told in French", async ({ page }) => {
  const state = await mockBackend(page);
  state.master = "Maitre";
  state.teams = [{ name: "Rouge", color: "rouge", players: [], x: 390, z: 0, radius: 15, block: null, manual: false }];
  state.refuse["fk/bases/Rouge/go"] = { status: 409, code: "game_master_offline" };
  await open(page);
  await page.getByRole("button", { name: "Bases", exact: true }).click();

  await page.getByRole("button", { name: "Aller à la base" }).click();

  await expect(page.getByText("Le maître du jeu doit être connecté au serveur.")).toBeVisible();
});

test("rules: a preset fills the fields, applied at once while running", async ({ page }) => {
  const state = await mockBackend(page);
  await open(page);
  await page.getByRole("button", { name: "Règles", exact: true }).click();

  await page.getByRole("button", { name: "Classique" }).click();
  await expect(page.getByLabel("Jour du PvP")).toHaveValue("2");
  await expect(page.getByLabel("Durée d'un jour (minutes)")).toHaveValue("20");
  await page.getByLabel("Tir ami").selectOption("true");
  await page.getByRole("button", { name: "Appliquer" }).click();

  await expect.poll(() => last(state, "fk/rules")).toEqual({
    rules: { pvpCap: 2, netherCap: 3, tntCap: 4, endCap: 5, dayDuration: 20, friendlyFire: true },
  });
  await expect(page.getByRole("list", { name: "Calendrier de la partie" })).toContainText("Jour 2 : PvP");
  await expect(page.getByText("À appliquer au démarrage")).toHaveCount(0);
});

test("rules saved while stopped wait for the start", async ({ page }) => {
  await mockBackend(page, { running: false });
  await open(page);
  await page.getByRole("button", { name: "Règles", exact: true }).click();

  await page.getByLabel("Jour du PvP").fill("3");
  await page.getByRole("button", { name: "Enregistrer", exact: true }).click();

  await expect(page.getByText("À appliquer au démarrage")).toBeVisible();
  await expect(page.getByRole("button", { name: "Préparer" })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Lancer" })).toBeDisabled();
});

test("the bases are loaded before the launch, with progress and a way not to wait", async ({ page }) => {
  const state = await mockBackend(page);
  state.master = "Maitre";
  state.teams = fullTeams();
  state.plan = { mode: "load", bases: 2, chunks: 1764, missing: 120 };
  await open(page);
  await expect(page.getByText(/1.764 chunks sont chargés autour des 2 bases/)).toBeVisible();
  await expect(page.getByText(/120 chunks autour des bases ne sont pas encore générés/)).toBeVisible();

  await page.getByRole("button", { name: "Générer maintenant" }).click();
  await expect(page.getByText("Bases générées : 0/2")).toBeVisible();
  await expect(page.getByRole("button", { name: "Lancer", exact: true })).toBeDisabled();
  state.plan.missing = 0;
  await page.getByRole("button", { name: "Arrêter la génération" }).click();
  await expect(page.getByText("Bases générées : 0/2")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Générer maintenant" })).toHaveCount(0);

  state.preload = { ready: 1, bases: 2, launch: true };
  await expect(page.getByText("Bases prêtes : 1/2")).toBeVisible({ timeout: 8000 });
  await page.getByRole("button", { name: "Lancer sans attendre" }).click();
  await expect(page.getByText("Bases prêtes : 1/2")).toHaveCount(0);
  expect(state.requests.map((request) => request.path)).toEqual(["fk/preload", "fk/preload/skip", "fk/preload/skip"]);
});

test("Minecraft 1.11 to 1.13 says that the bases cannot be loaded ahead", async ({ page }) => {
  const state = await mockBackend(page);
  state.master = "Maitre";
  state.teams = fullTeams();
  state.plan = { mode: "none", bases: 2, chunks: 0, missing: 0 };
  await open(page);
  await expect(page.getByText(/ne peuvent pas être préparées à l’avance/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Générer maintenant" })).toHaveCount(0);
});

test("stopping the game opens its report: the winner, the chat, then its deletion", async ({ page }) => {
  const state = await mockBackend(page);
  state.master = "Maitre";
  state.teams = fullTeams();
  state.live = { phase: "started", day: 4, read_at: "2026-12-26T16:15:00Z" };
  state.current = gameScores();
  await open(page);
  await page.getByRole("button", { name: "Bilan", exact: true }).click();
  const running = page.getByRole("region", { name: "Partie en cours" });
  await expect(running.getByRole("table", { name: "Bleu" })).toContainText("Bob");
  await expect(running.getByText("Salle capturée")).toHaveCount(1);
  await expect(running).toContainText(/sauvegarde du plugin de \d\d:\d\d/);

  await page.getByRole("button", { name: "En jeu", exact: true }).click();
  await page.getByRole("button", { name: "Arrêter la partie" }).click();
  const stop = page.getByRole("alertdialog", { name: "Arrêter la partie ?" });
  await expect(stop).toContainText("Ses scores seront gardés dans Bilan.");
  await stop.getByRole("button", { name: "Arrêter la partie" }).click();

  await expect(page.getByRole("button", { name: "Bilan", exact: true })).toHaveAttribute("aria-pressed", "true");
  const report = page.getByRole("region", { name: "Dernière partie" });
  await expect(running).toHaveCount(0);
  await expect(report).toContainText("Meilleur tueur : Bob (3 kills)");
  await expect(report).toContainText("Rouge est la seule équipe dont la salle n’a pas été capturée.");
  const winner = report.getByRole("group", { name: "Qui a gagné ?" });
  await winner.getByRole("button", { name: "Rouge" }).click();
  await expect(report).toContainText("Victoire de l’équipe Rouge");
  await expect(winner.getByRole("button", { name: "Rouge" })).toHaveAttribute("aria-pressed", "true");
  const border = (name: string) => winner.getByRole("button", { name }).evaluate((button) => getComputedStyle(button).borderTopColor);
  await expect.poll(async () => await border("Rouge") === await border("Bleu")).toBe(false);
  expect(last(state, "fk/reports/1/winner")).toEqual({ winner: "Rouge" });
  // A second click takes it back.
  await winner.getByRole("button", { name: "Rouge" }).click();
  await expect(report.getByText("Victoire de l’équipe Rouge")).toHaveCount(0);
  expect(last(state, "fk/reports/1/winner")).toEqual({ winner: null });

  await report.getByRole("button", { name: "Annoncer dans le chat" }).click();
  await expect(report.getByText("Résultat envoyé dans le chat.")).toBeVisible();
  await report.getByRole("button", { name: "Supprimer" }).click();
  const remove = page.getByRole("alertdialog", { name: "Supprimer ce bilan ?" });
  expect(state.requests.filter(({ method }) => method === "DELETE")).toHaveLength(0);
  await remove.getByRole("button", { name: "Supprimer" }).click();
  await expect(page.getByText("Aucun bilan pour l’instant")).toBeVisible();
  expect(state.requests.at(-1)).toMatchObject({ method: "DELETE", path: "fk/reports/1" });
});

test("a game without a death nor a save has no scores, and the stop says so", async ({ page }) => {
  const state = await mockBackend(page);
  state.master = "Maitre";
  state.teams = fullTeams();
  state.live = { phase: "started", day: null, read_at: null };
  await open(page);
  await expect(page.getByRole("status", { name: "État de la partie" })).toContainText("Le jour s’affichera à la première sauvegarde du plugin");
  await page.getByRole("button", { name: "Bilan", exact: true }).click();
  await expect(page.getByRole("region", { name: "Partie en cours" })).toContainText("Ils arrivent à la première mort d’un joueur");
  await page.getByRole("button", { name: "En jeu", exact: true }).click();
  await page.getByRole("button", { name: "Arrêter la partie" }).click();
  const stop = page.getByRole("alertdialog", { name: "Arrêter la partie ?" });
  await expect(stop).toContainText("elle n’aura pas de bilan");
  await stop.getByRole("button", { name: "Arrêter la partie" }).click();
  await expect(stop).toHaveCount(0);
  await expect(page.getByRole("button", { name: "En jeu", exact: true })).toHaveAttribute("aria-pressed", "true");
});

test("a game launched after a stopped one: a restart is advised, and what the plugin does not save stays unknown", async ({ page }) => {
  const state = await mockBackend(page);
  state.master = "Maitre";
  state.teams = fullTeams();
  await open(page);
  const advice = page.getByText("Redémarrez le serveur avant la prochaine partie");
  await expect(page.getByRole("button", { name: "Lancer", exact: true })).toBeEnabled();
  await expect(advice).toHaveCount(0);
  state.live = { phase: "waiting", day: null, read_at: null, autosave: false };
  await page.reload();
  await expect(advice).toBeVisible();
  await page.getByRole("button", { name: "Lancer", exact: true }).click();
  const launch = page.getByRole("alertdialog", { name: "Lancer la partie ?" });
  await expect(launch).toContainText("redémarrez d’abord le serveur");
  const { teams } = gameScores();
  state.current = { saved_at: null, day: null, standing: null, teams: teams.map((team) => ({ ...team, captured: null })) };
  await launch.getByRole("button", { name: "Lancer" }).click();
  await expect(launch).toHaveCount(0);
  await expect(advice).toHaveCount(0);
  await expect(page.getByRole("status", { name: "État de la partie" })).toContainText("Jour inconnu");

  await page.getByRole("button", { name: "Bilan", exact: true }).click();
  const running = page.getByRole("region", { name: "Partie en cours" });
  await expect(running.getByRole("table", { name: "Bleu" })).toContainText("Bob");
  await expect(running).toContainText("comptés depuis le lancement");
  await expect(running.getByText("Partie en cours")).toHaveCount(1); // no label that repeats the title
  await expect(running.getByText("Salle capturée")).toHaveCount(0);
  await page.getByRole("button", { name: "Arrêter la partie" }).click();
  await page.getByRole("alertdialog").getByRole("button", { name: "Arrêter la partie" }).click();
  const report = page.getByRole("region", { name: "Dernière partie" });
  await expect(report).toContainText("Le plugin ne désigne pas de gagnant : choisissez l’équipe.");
  await expect(report).toContainText("Salles des coffres capturées inconnues");
  await expect(advice).toBeVisible();
});

test("a server stopped during its game can keep the scores, once", async ({ page }) => {
  const state = await mockBackend(page, { running: false });
  state.teams = fullTeams();
  state.live = { phase: "unknown", last_phase: "started", day: 4, read_at: "2026-12-26T16:15:00Z" };
  state.current = gameScores();
  await open(page);
  await page.getByRole("button", { name: "Bilan", exact: true }).click();
  const stopped = page.getByRole("region", { name: "Partie interrompue" });
  await stopped.getByRole("button", { name: "Garder ce bilan" }).click();
  await expect(stopped).toContainText("Ce bilan est gardé.");
  await expect(stopped.getByRole("button", { name: "Garder ce bilan" })).toHaveCount(0);
  const report = page.getByRole("region", { name: "Dernière partie" });
  await expect(report.getByRole("button", { name: "Annoncer dans le chat" })).toBeDisabled();
  await expect(report).toContainText("Démarrez le serveur pour l’annoncer.");
});

test("earlier games are folded, and a failed reading can be tried again", async ({ page }) => {
  const state = await mockBackend(page, { running: false });
  state.teams = fullTeams();
  state.current = gameScores();
  keepScores(state, "2026-12-20T20:00:00Z");
  keepScores(state, "2026-12-26T16:20:00Z");
  state.current = null;
  state.reports.forEach((report) => { report.winner = report.id === 1 ? "Bleu" : null; });
  state.refuse["fk/reports"] = { status: 409, code: "fk_phase" };
  await open(page);
  await page.getByRole("button", { name: "Bilan", exact: true }).click();
  const failure = page.getByRole("alert").filter({ hasText: "Impossible de charger les bilans" });
  await expect(failure).toBeVisible();
  delete state.refuse["fk/reports"];
  await failure.getByRole("button", { name: "Réessayer" }).click();

  const earlier = page.getByRole("region", { name: "Parties précédentes" });
  await expect(earlier.getByRole("table")).toHaveCount(0);
  await earlier.getByText("Victoire de l’équipe Bleu").first().click();
  await expect(earlier.getByRole("table", { name: "Rouge" })).toContainText("Alice");
});

test("Minecraft 1.8.8 generates only the missing terrain before the launch", async ({ page }) => {
  const state = await mockBackend(page);
  state.master = "Maitre";
  state.teams = fullTeams();
  state.plan = { mode: "generate", bases: 2, chunks: 882, missing: 714 };
  await open(page);
  await expect(page.getByText(/terrain manquant autour des bases est généré avant/)).toBeVisible();
  await expect(page.getByText(/chunks sont chargés/)).toHaveCount(0);
  state.plan.missing = 0;
  await page.getByRole("button", { name: "Générer maintenant" }).click();
  await expect(page.getByText("Bases générées : 0/2")).toBeVisible();
  await page.getByRole("button", { name: "Arrêter la génération" }).click();
  await expect(page.getByText(/est déjà généré/)).toBeVisible();
});

test("the game: prepare, launch, pause, resume, stop, and its live state", async ({ page }) => {
  const state = await mockBackend(page);
  state.master = "Maitre";
  state.teams = fullTeams();
  await open(page);
  await expect(page.getByRole("status", { name: "État de la partie" })).toContainText("État inconnu");
  await expect(page.getByRole("button", {name: "Pause"})).toBeDisabled();
  await expect(page.getByRole("button", {name: "Reprendre"})).toBeDisabled();

  await page.getByRole("button", { name: "Préparer" }).click();
  const steps = page.getByRole("list", { name: "Préparation" });
  await expect(steps).toContainText("Langue du plugin en français");
  await expect(steps).toContainText("Configuration introuvable.");

  await page.getByRole("button", { name: "Lancer" }).click();
  const launch = page.getByRole("alertdialog", { name: "Lancer la partie ?" });
  await expect(launch).toContainText("sauvegarde « Avant la partie »");
  await launch.getByRole("button", { name: "Lancer" }).click();
  await expect(launch).toHaveCount(0);

  await page.getByRole("button", { name: "Pause" }).click();
  await page.getByRole("button", { name: "Reprendre" }).click();
  await page.getByRole("button", { name: "Arrêter la partie" }).click();
  await page.getByRole("alertdialog").getByRole("button", { name: "Arrêter la partie" }).click();
  await expect(page.getByRole("alertdialog")).toHaveCount(0);
  expect(state.requests.map((request) => request.path).filter((path) => path.startsWith("fk/game"))).toEqual([
    "fk/game/start",
    "fk/game/pause",
    "fk/game/resume",
    "fk/game/stop",
  ]);

  state.live = { phase: "paused", day: 2, read_at: "2026-12-14T20:55:00Z" };
  await page.reload();
  const status = page.getByRole("status", { name: "État de la partie" });
  await expect(status).toContainText("En pause · jour 2");
  await expect(status).toContainText(/Jour enregistré par le plugin le .+cinq minutes/);
  await expect(page.getByRole("button", { name: "Préparer" })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Lancer" })).toBeDisabled();

  state.live = { phase: "waiting", day: null, read_at: null };
  await page.reload();
  await expect(status).toContainText("Partie pas encore lancée");
  await expect(page.getByRole("button", { name: "Préparer" })).toBeEnabled();
});

test("replay on the same map: server stopped, name typed", async ({ page }) => {
  const state = await mockBackend(page, { running: false });
  state.backup = true;
  let phase = "restoring";
  await page.route(`**/api/v1/servers/${ID}/backups`, (route) => {
    const job = last(state, "fk/replay")
      ? { phase, operation: "restore", done_bytes: 0, total_bytes: 10, started_at: "2026-12-20T14:00:00Z" }
      : null;
    return route.fulfill({ json: { items: [], job } });
  });
  await open(page);

  await page.getByRole("button", { name: "Rejouer sur la même carte" }).click();
  const dialog = page.getByRole("alertdialog", { name: "Rejouer sur la même carte ?" });
  await expect(dialog.getByRole("button", { name: "Rejouer" })).toBeDisabled();
  await dialog.getByLabel("Tapez « FK Noël » pour confirmer").fill("fk noël");
  await dialog.getByRole("button", { name: "Rejouer" }).click();

  await expect(dialog).toHaveCount(0);
  expect(last(state, "fk/replay")).toEqual({ confirm: "fk noël" });
  await expect(page.getByRole("status", { name: "Opération en cours" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Rejouer sur la même carte" })).toBeDisabled();
  phase = "done";
  await expect(page.getByText(/Restauration terminée/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Rejouer sur la même carte" })).toBeEnabled();
});

test("no pre-game backup: nothing to replay; a refused prepare shows in French", async ({ page }) => {
  const state = await mockBackend(page);
  state.refuse["fk/prepare"] = { status: 409, code: "game_started" };
  await open(page);

  await expect(page.getByRole("button", { name: "Rejouer sur la même carte" })).toBeDisabled();
  await page.getByRole("button", { name: "Préparer" }).click();

  await expect(page.getByText("La partie a déjà commencé : « Préparer » n'est plus possible.")).toBeVisible();
});

test("a failed launch is explained in French", async ({ page }) => {
  const state = await mockBackend(page);
  state.launchError = "save_not_confirmed";
  await open(page);

  await expect(page.getByRole("alert").filter({ hasText: "Partie non lancée" })).toContainText(
    "Le serveur n'a pas confirmé l'enregistrement de ses mondes",
  );
});

test("loading failure offers a retry", async ({ page }) => {
  await mockBackend(page);
  await page.route(`**/api/v1/servers/${ID}/fk`, (route) =>
    route.fulfill({ status: 503, json: { error: { code: "x", message: "x", details: [] } } }),
  );
  await open(page);

  const panel = page.getByRole("tabpanel", { name: "Fallen Kingdom" });
  await expect(panel.getByText("Impossible de charger le Fallen Kingdom")).toBeVisible();
  await expect(panel.getByRole("button", { name: "Réessayer" })).toBeVisible();
});

function fullTeams(): Team[] {
  return [
    { name:"Rouge", color:"rouge", players:["Alice"], x:390, z:0, radius:15, block:null, manual:false },
    { name:"Bleu", color:"bleu", players:["Bob"], x:-390, z:0, radius:15, block:null, manual:false },
  ];
}

test("only confirmed game phases allow pause and resume, including after a crash", async ({ page }) => {
  const state = await mockBackend(page);
  state.teams = fullTeams();
  state.live = { phase: "waiting", pending: "start", day: null, read_at: null };
  await open(page);
  const pause = page.getByRole("button", { name:"Pause", exact:true });
  const resume = page.getByRole("button", { name:"Reprendre" });
  await expect(page.getByText("Lancement envoyé")).toBeVisible();
  // The plugin is silent on start and saves every 5 minutes: its answer to a pause decides.
  await expect(pause).toBeEnabled();
  await expect(resume).toBeDisabled();
  await expect(page.getByRole("button", { name:"Lancer" })).toBeDisabled();
  state.live = { phase:"started",day:4,day_source:"console",read_at:"2026-12-14T20:55:00Z" };
  await page.getByRole("button", { name:"Actualiser la partie" }).click();
  await expect(page.getByText(/Jour annoncé dans la console/)).toBeVisible();
  await expect(resume).toBeDisabled();
  await pause.click();
  await expect(pause).toBeDisabled();
  await expect(resume).toBeEnabled();
  state.running=false;
  state.live={ phase:"unknown",last_phase:"started",day:4,read_at:"2026-12-14T20:55:00Z" };
  await page.reload();
  await expect(page.getByText("Partie hors ligne")).toBeVisible();
  await expect(page.getByText(/Dernière sauvegarde du plugin/)).toBeVisible();
  await expect(resume).toBeDisabled();
  await expect(pause).toBeDisabled();
});

test("a draft survives changing sections, and bulk teams exclude the host", async ({ page }) => {
  const state=await mockBackend(page);
  state.master="Maitre";
  state.teams=fullTeams();
  await open(page);
  await page.getByRole("button", {name:"Joueurs",exact:true}).click();
  await page.getByRole("button", { name:"Liste blanche", exact:true }).click();
  await expect(page.getByLabel("Répartition rapide")).toHaveValue("Alice, Bob, Carol");
  await page.getByRole("button", { name:"Répartir la liste (3)" }).click();
  await expect(page.getByRole("button", { name:"Préparer" })).toBeDisabled();
  await page.getByRole("button", { name:"Bases",exact:true }).click();
  const map=page.getByRole("button", { name:/Plan des bases/ });
  await map.press("ArrowRight");
  await expect(page.getByLabel("X de la base Rouge")).toHaveValue("391");
  await page.getByLabel("X de la base Rouge").fill("-390");
  await expect(page.getByText(/se chevauchent/)).toBeVisible();
  await expect(page.getByRole("button",{ name:"Enregistrer les bases" })).toBeDisabled();
  await page.getByText("Rapprocher les bases du groupe").click();
  await page.getByLabel("X du groupe").fill("640");
  await expect(page.getByRole("button", { name: "Placer autour du groupe" })).toBeDisabled();
  await page.getByLabel("X du groupe").fill("-50");
  await page.getByLabel("Z du groupe").fill("12");
  await page.getByRole("button", { name: "Placer autour du groupe" }).click();
  await expect(page.getByLabel("X de la base Rouge")).toHaveValue("145");
  await expect(page.getByLabel("X de la base Bleu")).toHaveValue("-245");
  await expect(page.getByLabel("Z de la base Bleu")).toHaveValue("12");
  await page.getByRole("button",{ name:"Répartir en cercle" }).click();
  await page.getByRole("button",{ name:"Enregistrer les bases" }).click();
  await expect.poll(() => state.teams[0]?.players).toEqual(["Alice","Carol"]);
  expect(last(state,"fk/teams")).toMatchObject({expected_world:"world"});
});

test("FK offers the matching map, then asks before switching", async ({ page }) => {
  const state=await mockBackend(page,{running:false});
  state.teams=fullTeams();
  await open(page);
  await page.getByRole("button",{ name:"Carte",exact:true }).click();
  await expect(page.getByText(/Même format/)).toBeVisible();
  await page.getByRole("button",{name:"Choisir",exact:true}).first().click();
  await expect(page.getByRole("dialog")).toContainText("Arena");
  await page.getByRole("button",{name:"Annuler"}).click();
  await page.getByRole("button",{name:"Importer une carte"}).click();
  await expect(page.getByLabel("Carte au format ZIP")).toBeAttached();
});

test("the map of MineControl comes first and waits for a click", async ({ page }) => {
  const state=await mockBackend(page,{running:false});
  state.target=5; state.teams=[];
  await open(page);
  await page.getByRole("button",{ name:"Carte",exact:true }).click();
  const card=page.getByRole("article",{name:"Hanami, les cinq jardins"});
  await expect(card).toContainText("5 bases");
  await expect(card.getByRole("img")).toHaveJSProperty("naturalWidth",760);
  await expect(page.getByRole("article").filter({hasText:"bases"}).first()).toHaveAccessibleName("Hanami, les cinq jardins");
  // the maps of the other authors stay on offer
  await expect(page.getByRole("button",{name:"Installer GFight Invitational"})).toBeEnabled();
  expect(state.requests.some(r => r.path==="worlds/fk-install")).toBe(false);
  await card.getByRole("button",{name:"Installer Hanami, les cinq jardins"}).click();
  await expect.poll(() => last(state,"worlds/fk-install")).toEqual({source:"hanami",expected:"world",confirm:null});
});

test("the map of MineControl says which versions it is made for", async ({ page }) => {
  const state=await mockBackend(page,{running:false});
  state.target=5; state.version="1.16.5";
  await open(page);
  await page.getByRole("button",{ name:"Carte",exact:true }).click();
  const card=page.getByRole("article",{name:"Hanami, les cinq jardins"});
  await expect(card).toContainText("Ce serveur est en 1.16.5");
  await expect(card.getByRole("button")).toHaveCount(0);
});

test("game master links and the eight sections fit on a narrow phone", async ({ page }) => {
  await page.setViewportSize({width:320,height:740});
  await page.addInitScript(() => { localStorage.setItem("minecontrol.appearance.v2", JSON.stringify({ scale: 120 })); });
  const state=await mockBackend(page);
  state.master="Maitre";
  state.teams=fullTeams();
  state.current=gameScores();
  state.current.teams=Array.from({length:8},(_,i) => ({ name:`EquipeTresLongu${String(i)}`,color:null,captured:i>0,
    players:[{name:`Joueur_Tres_Long${String(i)}`.slice(-16),kills:120,deaths:340}] }));
  keepScores(state,"2026-12-26T16:20:00Z");
  await open(page);
  for (const name of ["Carte","Équipes","Bases","Joueurs","Règles","Bilan","Événements","En jeu"]) {
    await page.getByRole("button",{name,exact:true}).click();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),name).toBe(true);
  }
  await page.getByLabel("Texte du titre ou de la ligne").fill("Notre FK");
  await page.getByRole("button",{name:"Changer le titre"}).click();
  await expect(page.getByText("Tableau des scores envoyé au plugin.")).toBeVisible();
  expect(last(state,"fk/tools")).toEqual({tool:"title",value:"Notre FK",line:0,color:"f"});
});

test("the scoreboard model is applied in one click and lines keep the plugin numbers", async ({ page }) => {
  const state = await mockBackend(page);
  state.master = "Maitre";
  state.teams = fullTeams();
  await open(page);
  await page.getByRole("button", { name: "En jeu", exact: true }).click();
  await page.getByRole("button", { name: "Appliquer le modèle" }).click();
  await expect(page.getByText("Tableau des scores envoyé au plugin.")).toBeVisible();
  expect(last(state, "fk/tools")).toMatchObject({ tool: "hud" });
  await page.getByLabel("Texte du titre ou de la ligne").fill("Bonne chance");
  await page.getByLabel("Numéro de ligne").selectOption("12");
  await page.getByRole("button", { name: "Changer la ligne 12" }).click();
  await expect.poll(() => last(state, "fk/tools")).toEqual({ tool: "line", value: "Bonne chance", line: 12, color: "f" });
  await page.getByLabel("Texte du titre ou de la ligne").fill("a".repeat(30));
  await expect(page.getByRole("button", { name: "Changer le titre" })).toBeDisabled();
  await page.getByRole("button", { name: "Remettre le tableau du plugin" }).click();
  await expect.poll(() => last(state, "fk/tools")).toMatchObject({ tool: "reset" });
  await page.getByRole("button", { name: "Ouvrir l’éditeur" }).click();
  await expect(page.getByText(/Lien envoyé au maître/)).toBeVisible();
});

test("the local FK announcement only includes the saved schedule and teams", async ({ page }) => {
  const state = await mockBackend(page, { running: false });
  state.teams = fullTeams();
  state.rules = { netherCap: 1, pvpCap: 3, dayDuration: 10 };
  await open(page);
  await page.getByRole("button", { name: "En jeu" }).click();
  await page.getByText("Annonce pour les joueurs").click();
  const message = await page.getByLabel("Annonce de la partie").inputValue();
  expect(message).toContain("Jour 1 · Nether\nJour 3 · PvP");
  expect(message).toContain("Rouge · Alice");
  expect(message).not.toContain("390");
  expect(message).not.toContain("25565");
  expect(message).not.toContain("End");
});

test("chat and calendar announcements", async ({ page }) => {
  const state = await mockBackend(page);
  state.teams = fullTeams();
  state.live = { phase: "started", day: 1, read_at: null };
  state.rules = { pvpCap: 2 };
  await open(page);
  await page.getByRole("button", { name: "Événements" }).click();
  await page.getByLabel("Annonce à tous").fill("/op Eve");
  const send = page.getByRole("button", { name: "Envoyer l’annonce" });
  await expect(send).toBeDisabled();
  await page.getByLabel("Annonce à tous").fill("Attention !");
  await send.click();
  await expect.poll(() => last(state,"fk/chat")).toEqual({ text: "Attention !", tone: "gold" });
  await page.getByLabel("Annoncer les étapes").click();
  await expect(page.getByLabel("Annoncer les étapes")).toBeChecked();
  await expect.poll(() => state.automatic).toBe(true);
});

test("the map is protected before the game, unless the user says otherwise", async ({ page }) => {
  const state = await mockBackend(page, { running: false });
  state.teams = fullTeams();
  state.master = "Maitre";
  await open(page);
  await page.getByRole("button", { name: "Carte", exact: true }).click();
  const guard = page.getByLabel("Protéger la carte avant la partie");
  await expect(guard).toBeChecked();
  await expect(page.getByText(/Seul le maître du jeu, Maitre, garde son mode/)).toBeVisible();
  await guard.click();
  await expect(guard).not.toBeChecked();
  expect(state.guarded).toBe(false);
});

test("a suggested map requires a deliberate terrain confirmation", async ({ page }) => {
  const state = await mockBackend(page, { running: false });
  state.teams = fullTeams();
  state.requested = "fk8";
  await open(page);
  await expect(page.getByText(/Finaliser · Fallen Kingdoms VIII/)).toBeVisible();
  const confirm = page.getByRole("button", { name: "Confirmer ce terrain" });
  await expect(confirm).toBeDisabled();
  await page.getByLabel("Centre X").fill("200");
  await page.getByLabel(/J’ai vérifié le monde/).check();
  await confirm.click();
  await expect(page.getByText(/Terrain aménagé · 3 bases/)).toBeVisible();
  expect(state.arena).toMatchObject({ capacity:3, x:200 });
  await expect(page.getByText("Répartir en cercle")).toHaveCount(0);
  await expect(page.getByLabel("Bloc du mur de Rouge")).toHaveCount(0);
});


const platforms = [{ x: 214, z: 50, radius: 12 }, { x: -214, z: -50, radius: 12 }];

test("terrain preview, zoom, exact positions and guided placement", async ({ page }) => {
  const state = await mockBackend(page);
  state.teams = fullTeams();
  state.master = "Maitre";
  state.sites = platforms;
  await open(page);
  await page.getByRole("button", { name: "Voir les bases" }).click();
  const map = page.getByRole("button", { name: "Plan des bases" });
  await expect(map.locator("image")).toHaveAttribute("href", /^data:image\/png/);
  const apply = page.getByRole("button", { name: "Utiliser les 2 bases" });
  await expect(apply).toBeVisible();
  await expect(page.getByRole("button", { name: "Parcourir les bases" })).toBeDisabled();
  await page.getByRole("button", { name: "Zoom avant" }).click();
  await expect(map).toContainText("2×");
  await map.hover();
  await page.mouse.wheel(0,-100);
  await expect(map).toContainText("2.7×");
  await page.getByRole("button", { name: "Vue d’ensemble" }).click();
  await expect(map).toContainText("1×");
  await page.getByRole("button", { name: /Bleu.*Rayon 12/ }).click();
  await expect(map).toContainText("27.1×");
  expect(state.teams[0]?.x).toBe(390);
  await apply.click();
  await expect(page.getByText("Centres enregistrés")).toBeVisible();
  expect(last(state,"fk/terrain/apply")).toEqual({ token: "1".repeat(32) });
  expect(state.teams[0]).toMatchObject({ ...platforms[0], manual: true });
  await page.getByRole("button", { name: "Parcourir les bases" }).click();
  await expect(page.getByText(/Pose en jeu · 1\/2/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Lancer", exact: true })).toBeDisabled();
  await page.getByRole("button", { name: "Arrêter le parcours" }).click();
  await expect(page.getByRole("button", { name: "Parcourir les bases" })).toBeEnabled();
});

test("dragging explores the map without changing a centre, click edits a draft", async ({ page }) => {
  const state = await mockBackend(page);
  state.teams = fullTeams();
  state.sites = [];
  await open(page);
  await page.getByRole("button",{name:"Bases",exact:true}).click();
  await expect(page.getByText("Aucune base reconnue")).toBeVisible();
  const map = page.getByRole("button", { name: /Plan des bases/ });
  await map.hover();
  await page.mouse.down();
  const box = await map.boundingBox();
  if (!box) throw new Error("Missing terrain");
  await page.mouse.move(box.x+box.width/2+40, box.y+box.height/2, {steps: 5});
  await page.mouse.up();
  await expect(page.getByRole("button", { name: "Enregistrer les bases" })).toHaveCount(0);
  await map.click();
  await expect(page.getByRole("button",{name:"Enregistrer les bases"})).toBeEnabled();
  expect(last(state,"fk/teams")).toBeUndefined();
  await page.setViewportSize({width:320,height:740});
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
});

test("a two-base detection cannot populate three teams", async ({ page }) => {
  const state = await mockBackend(page);
  state.teams = [...fullTeams(), { name:"Vert", color:"vert", x:0, z:210, players:["Zoe"], radius:15, block:null, manual:false }];
  state.sites = platforms;
  await open(page);
  await page.getByRole("button",{name:"Bases",exact:true}).click();
  await expect(page.getByText(/Il manque des bases/)).toBeVisible();
  await expect(page.getByRole("button", { name: /Utiliser les .* bases/ })).toHaveCount(0);
});

test("custom teams start empty, keep their colours and can be assigned from the whitelist", async ({page}) => {
  const state = await mockBackend(page);
  await open(page);
  await page.getByLabel("Joueurs prévus").fill("6");
  await page.getByRole("button",{name:"Valider le format"}).click();
  await expect.poll(() => state.target).toBe(2);
  await page.getByRole("button",{name:"Équipes",exact:true}).click();
  const add=page.getByRole("button",{name:"Ajouter une équipe"});
  const name=page.getByLabel("Nom de la nouvelle équipe");
  await name.fill("Atlas");
  await page.getByLabel("Couleur",{exact:true}).selectOption("vert");
  await add.click();
  await name.fill("atlas");
  await expect(add).toBeDisabled();
  await name.fill("Soleil");
  await page.getByLabel("Couleur",{exact:true}).selectOption("jaune");
  await add.click();
  await page.getByLabel("Maître du jeu").fill("Maitre");
  await page.getByRole("button",{name:"Joueurs",exact:true}).click();
  await page.getByLabel("Équipe de Alice").selectOption("0");
  await page.getByLabel("Équipe de Bob").selectOption("1");
  await page.getByRole("button",{name:"Enregistrer les équipes"}).click();
  await expect.poll(() => state.teams).toMatchObject([
    {name:"Atlas", color:"vert", x:270,z:0,radius:15, players:["Alice"]},
    {name:"Soleil",color:"jaune",x:-270,z:0,radius:15,players:["Bob"]},
  ]);
});

test("the lock chest link checks its name before sending", async ({page}) => {
  const state=await mockBackend(page);
  state.teams=fullTeams(); state.master="Maitre";
  await open(page);
  await page.getByRole("button",{name:"Événements",exact:true}).click();
  await expect(page.getByText("Coffre de ravitaillement")).toHaveCount(0);
  await page.getByLabel("Nom du coffre").fill("bad name");
  await expect(page.getByRole("button",{name:"Envoyer le lien",exact:true})).toBeDisabled();
  await page.getByLabel("Nom du coffre").fill("CoffreJour2");
  await page.getByRole("button",{name:"Envoyer le lien",exact:true}).click();
  await expect.poll(() => last(state,"fk/locks")).toEqual({day:2,seconds:30,name:"CoffreJour2"});
});

test("detected sites can be exchanged and a custom radius stays visible", async ({page}) => {
  const state=await mockBackend(page,{running:false});
  state.teams=fullTeams(); state.sites=platforms;
  await open(page);
  await page.getByRole("button",{name:"Bases",exact:true}).click();
  await page.getByRole("button",{name:"Utiliser les 2 bases"}).click();
  const site=page.getByRole("combobox",{name:"Base de Rouge",exact:true});
  await site.selectOption("1");
  const radius=page.getByRole("spinbutton",{name:"Rayon de Rouge",exact:true});
  await radius.fill("15");
  await page.getByRole("button",{name:"Enregistrer les bases"}).click();
  await expect.poll(() => state.teams[0]).toMatchObject({...platforms[1],radius:15});
  expect(state.teams[1]).toMatchObject({...platforms[0]});
  await page.reload();
  await page.getByRole("button",{name:"Bases",exact:true}).click();
  await expect(site).toHaveValue("1");
  await expect(radius).toHaveValue("15");
});

const CHEST = { key: "0-134-45", x: 0, y: 134, z: 45, day: 2, seconds: 30, name: "CoffreJour2", state: "LOCKED" };

test("the director can locate a team, join a player and stop collecting positions", async ({ page }) => {
  const state = await mockBackend(page);
  state.teams = fullTeams();
  state.master = "Maitre";
  state.chests = [CHEST];
  state.sites = platforms;
  state.live = { phase: "started", day: 2, read_at: null };
  await open(page);
  const panel = page.getByRole("region", {name: "Poste du maître du jeu"});
  const map = panel.getByRole("button", {name: "Carte des joueurs et des coffres"});
  await expect(panel.getByRole("button", {name: "Rejoindre Alice"})).toBeEnabled();
  expect(state.locating).toBe(false);
  await expect(map.locator("[data-fk-player]")).toHaveCount(0);
  await panel.getByRole("button", {name: "Suivre en direct"}).click();
  await expect(map.locator("[data-fk-player]")).toHaveCount(2);
  await expect(map.locator('[data-fk-player="Alice"] circle').last()).toHaveAttribute("fill", "#e5484d");
  await expect(map.locator('[data-fk-player="Bob"]')).toHaveCount(0);
  await expect(panel).toContainText("Nether · X 23");
  await panel.getByLabel("Filtrer les joueurs par équipe").selectOption("Rouge");
  await expect(map.locator("[data-fk-player]")).toHaveCount(1);
  await panel.getByRole("button", {name: "Centrer sur Alice"}).click();
  const pin = map.locator('[data-fk-player="Alice"]');
  await expect.poll(() => pin.evaluate(node => {
    const matrix = (node as SVGGElement).transform.baseVal.getItem(0).matrix;
    return Math.hypot(matrix.e - 256, matrix.f - 256);
  })).toBeLessThan(0.01);
  await panel.getByRole("button", {name: "Rejoindre Alice"}).click();
  await expect.poll(() => last(state, "fk/join")).toEqual({target: "Alice"});
  await expect(panel).toContainText("Téléportation vers Alice demandée");
  await panel.getByRole("button", {name: "Arrêter le suivi"}).click();
  await expect(map.locator("[data-fk-player]")).toHaveCount(0);
  await expect.poll(() => state.locating).toBe(false);
  await page.getByLabel("Annonce à tous").fill("Le prochain coffre arrive !");
  await panel.getByRole("button", {name: "Coffres (1)"}).click();
  await expect(page.getByRole("button", {name: "Ouvrir CoffreJour2"})).toBeVisible();
  await expect(page.getByLabel("Annonce à tous")).toHaveValue("Le prochain coffre arrive !");
  await expect(panel).toHaveCount(0);
});

test("the director discards stale positions after a failed poll and on leaving the panel", async ({ page }) => {
  const state = await mockBackend(page);
  state.teams = fullTeams();
  state.master = "Maitre";
  await open(page);
  const game = page.getByRole("button", {name: "En jeu", exact: true});
  await game.click();
  const panel = page.getByRole("region", {name: "Poste du maître du jeu"});
  await panel.getByRole("button", {name: "Suivre en direct"}).click();
  await expect(panel.locator("[data-fk-player]")).toHaveCount(2);
  state.refuse["fk/roster"] = {status: 409, code: "server_not_running"};
  await expect(panel.getByText("Joueurs indisponibles")).toBeVisible({timeout: 9000});
  await expect(panel.locator("[data-fk-player]")).toHaveCount(0);
  await page.getByRole("button", {name: "Événements", exact: true}).click();
  delete state.refuse["fk/roster"];
  await game.click();
  await expect(panel.getByRole("button", {name: "Suivre en direct"})).toBeEnabled();
  expect(state.locating).toBe(false);
  await expect(panel.locator("[data-fk-player]")).toHaveCount(0);
});

test("watching is optional and an offline game master cannot teleport", async ({ page }) => {
  const state = await mockBackend(page);
  state.teams = fullTeams();
  state.master = "Maitre";
  state.masterOffline = true;
  state.legacy = true;
  await open(page);
  await page.getByRole("button", {name: "En jeu", exact: true}).click();
  await expect(page.getByText(/Positions à partir de Java/)).toBeVisible();
  await expect(page.getByRole("button", {name: "Rejoindre Bob"})).toBeDisabled();
  await expect(page.getByRole("button", {name: "Suivre en direct"})).toBeDisabled();
  expect(state.locating).toBe(false);
});

test("lock chests: listed, opened like in game, filled from the picker and visited", async ({page}) => {
  const state=await mockBackend(page);
  state.teams=fullTeams(); state.master="Maitre"; state.chests=[CHEST];
  await open(page);
  await page.getByRole("button",{name:"Événements",exact:true}).click();
  await expect(page.getByText("CoffreJour2 · jour 2 · 30 s · 0 134 45")).toBeVisible();
  await page.getByRole("button",{name:"Ouvrir CoffreJour2"}).click();
  const dialog=page.getByRole("dialog",{name:"CoffreJour2"});
  await expect(dialog.locator("[data-chest-slot]")).toHaveCount(27);
  await expect(dialog.getByRole("button",{name:"Case 14 : Bûche de chêne noir ×32"}).locator("img"))
    .toHaveAttribute("src","/api/v1/fk/items/26.3/dark_oak_log.png");
  await dialog.getByRole("button",{name:"Case 2 : vide"}).click();
  await dialog.getByLabel("Quantité").fill("3");
  await dialog.getByRole("button",{name:"Pomme dorée"}).click();
  await expect(dialog.getByRole("button",{name:"Case 2 : Pomme dorée ×3"})).toBeVisible();
  await dialog.getByRole("button",{name:"Enregistrer",exact:true}).click();
  await expect.poll(() => (last(state,"fk/chests/0-134-45") as {slots:unknown[]} | undefined)?.slots[1])
    .toEqual({item:"golden_apple",amount:3,protected:false});
  await dialog.getByRole("button",{name:"Se téléporter"}).click();
  await expect.poll(() => state.requests.some(r => r.path==="fk/chests/0-134-45/tp")).toBe(true);
});

test("the places prepared for lock chests: go there, then name the chest", async ({page}) => {
  const state=await mockBackend(page);
  state.teams=fullTeams(); state.master="Maitre"; state.world="FK_hanami_0011aabb";
  state.chests=[CHEST];
  state.spots=[{name:"Crypte des racines",x:5,y:18,z:9},{name:"Île de lave (Momiji)",x:CHEST.x,y:CHEST.y,z:CHEST.z}];
  await open(page);
  await page.getByRole("button",{name:"Événements",exact:true}).click();
  await page.getByText("2 emplacements prévus sur cette carte").click();
  const places=page.getByRole("list",{name:"Emplacements prévus"}).getByRole("listitem");
  await expect(places.first()).not.toContainText("Déclaré");
  await expect(places.last()).toContainText("Déclaré");
  await page.getByRole("button",{name:"Se téléporter : Crypte des racines"}).click();
  await expect.poll(() => state.requests.some(r => r.path==="fk/spots/0/tp")).toBe(true);
  await page.getByRole("button",{name:"Utiliser le nom : Crypte des racines"}).click();
  await expect(page.getByLabel("Nom du coffre")).toHaveValue("CrypteDesRacines");
});

test("a partial write keeps the draft visible and asks for a real reread", async ({page}) => {
  const state = await mockBackend(page);
  state.teams = fullTeams();
  state.master = "Maitre";
  state.chests = [{ ...CHEST, state: "UNKNOWN" }];
  state.refuse["fk/chests/0-134-45"] = {status: 409, code: "fk_chest_unconfirmed"};
  await open(page);
  await page.getByRole("button", {name: "Événements", exact: true}).click();
  await expect(page.getByRole("listitem").filter({hasText: "CoffreJour2"})).toContainText("État inconnu");
  await page.getByRole("button", {name: "Ouvrir CoffreJour2"}).click();
  const dialog = page.getByRole("dialog", {name: "CoffreJour2"});
  await dialog.getByRole("button", {name: "Case 2 : vide"}).click();
  await dialog.getByRole("button", {name: "Pomme dorée"}).click();
  await dialog.getByRole("button", {name: "Enregistrer", exact: true}).click();
  await expect(dialog).toContainText("Cliquez sur Relire");
  await expect(dialog).not.toContainText("Coffre enregistré en jeu");
  await expect(dialog.getByRole("button", {name: "Case 2 : Pomme dorée ×1"})).toBeVisible();
  await dialog.getByRole("button", {name: "Relire"}).click();
  await expect(dialog.getByRole("button", {name: "Case 2 : vide"})).toBeVisible();
});

test("a chest far from every player suggests the teleport", async ({page}) => {
  const state=await mockBackend(page);
  state.teams=fullTeams(); state.master="Maitre"; state.chests=[CHEST];
  state.refuse["fk/chests/0-134-45/open"]={status:409,code:"fk_chest_unloaded"};
  await open(page);
  await page.getByRole("button",{name:"Événements",exact:true}).click();
  await page.getByRole("button",{name:"Ouvrir CoffreJour2"}).click();
  await expect(page.getByRole("dialog",{name:"CoffreJour2"})).toContainText("Se téléporter");
  await expect(page.getByRole("dialog",{name:"CoffreJour2"})).toContainText("zone est déchargée");
});

test("rules show the plugin's own values and its other settings", async ({page}) => {
  const state=await mockBackend(page);
  state.plugin={endCap:1,friendlyFire:true,globalChatPrefix:"!",allowedBlocks:["TORCH"],disabledPotions:["STRONG_POISON"],
    chestsRoom:{captureTime:60,coreHealth:500,regeneration:20,regenerationPerAlly:10,offset:2,enabled:true}};
  await open(page);
  await page.getByRole("button",{name:"Règles",exact:true}).click();
  await expect(page.getByLabel("Jour d'ouverture de l'End")).toHaveAttribute("placeholder","1");
  await expect(page.getByText("Plugin",{exact:true})).toHaveCount(0);
  await expect(page.getByLabel("Tir ami").locator("option").first()).toHaveText("Oui (valeur du plugin)");
  await expect(page.getByText("valeur du plugin").first()).toBeVisible();
  await expect(page.getByLabel("Jour du PvP")).toHaveAttribute("placeholder","?");
  await expect(page.getByRole("term").filter({hasText:"Préfixe du chat global"})).toBeVisible();
  await expect(page.getByText("Temps de capture")).toBeVisible();
});

test("a stale analysis is run again by itself before using the bases", async ({page}) => {
  const state=await mockBackend(page,{running:false});
  state.teams=fullTeams(); state.sites=platforms;
  state.refuse["fk/terrain/apply"]={status:409,code:"fk_scan_changed"};
  await open(page);
  await page.getByRole("button",{name:"Bases",exact:true}).click();
  await page.getByRole("button",{name:"Utiliser les 2 bases"}).click();
  await expect.poll(() => state.scans).toBe(2);
  await expect(page.getByRole("status").filter({hasText:"analyse a été relancée"})).toBeVisible();
  await expect(page.getByText("Plan non enregistré")).toHaveCount(0);
  await page.getByRole("button",{name:"Utiliser les 2 bases"}).click();
  await expect.poll(() => last(state,"fk/terrain/apply")).toEqual({token:"2".repeat(32)});
});


test("the world is saved only when the game master asks", async ({page}) => {
  const state=await mockBackend(page);
  state.teams=fullTeams(); state.sites=platforms;
  await open(page);
  await page.getByRole("button",{name:"Bases",exact:true}).click();
  await expect.poll(() => state.scans).toBe(1);
  expect(state.requests.filter((request) => request.path === "fk/world/save")).toHaveLength(0);
  await page.getByRole("button",{name:"Enregistrer le monde"}).click();
  await expect(page.getByText("Monde enregistré : relisez la carte.")).toBeVisible();
  expect(state.requests.filter((request) => request.path === "fk/world/save")).toHaveLength(1);
  expect(state.scans).toBe(1);
});
