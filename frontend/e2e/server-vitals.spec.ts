import { expect, test, type Page } from "@playwright/test";

// The backend is mocked: what the page shows is only what it was given.
const ID = "d".repeat(32);
const GIB = 2 ** 30;
const START = Date.parse("2026-12-31T20:00:00Z");

const SERVER = {
  id: ID, name: "Hanami", software: "paper", minecraft_version: "26.1.2", software_build: 74, loader_version: null,
  java_major: 25, memory_min_mb: 1024, memory_max_mb: 2048, port: 25565, max_players: 20, gamemode: "adventure",
  difficulty: "peaceful", motd: "Salut", jvm_profile: "optimized", install_state: "installed",
  eula_accepted_at: "2026-12-04T18:00:00Z", running: true, status: "running", minigames: true, vanilla_optimized: false,
  process: {
    pid: 4242, started_at: "2026-12-31T19:00:00Z", ready_at: "2026-12-31T19:00:09Z", stop_requested_at: null,
    can_force_stop: false, graceful_stop_available: true, metrics: null,
  },
  created_at: "2026-12-04T17:00:00Z", updated_at: "2026-12-04T17:00:00Z",
  reliability: { restart_on_crash: false, daily_restart_time: null, start_with_app: false },
  crash_restart: null, crash_restart_abandoned: false, scheduled_restart_at: null,
};
const STOPPED = { ...SERVER, status: "stopped", running: false, process: null };

const SETTINGS = { level: "essential", interval_seconds: 10, slow_tps: 18, slow_tick_ms: 500 };

const VITALS = {
  server_id: ID,
  status: "running",
  settings: SETTINGS,
  ticks_missing: null as string | null,
  tick_state: "running" as string | null,
  target_tps: 20 as number | null,
  samples: [0, 1, 2].map((index) => ({
    at: new Date(START + index * 10_000).toISOString(),
    tps: index === 0 ? null : 19.9, average_ms: 6.7, p95_ms: 12.3, p99_ms: 41, longest_ms: 63, heap_used_bytes: 0.6 * GIB,
  })),
  heap: {
    used_bytes: 0.6 * GIB, committed_bytes: GIB, maximum_bytes: 2 * GIB,
    measured_at: new Date(START).toISOString(), after_cleaning: false,
  } as unknown,
  heap_missing: null as string | null,
  gc: {
    pauses: 1200, total_ms: 6400, longest_ms: 41, full: 0, share_percent: 0.72, minutes: 10, recent_pauses: 39,
    recent_average_ms: 5.4, recent_longest_ms: 19.4, last_at: new Date(START).toISOString(),
  } as unknown,
  gc_missing: null as string | null,
  slowdowns: [
    {
      id: 7, started_at: "2026-12-31T19:40:00Z", ended_at: "2026-12-31T19:40:20Z", lowest_tps: 12.3, longest_tick_ms: 1240,
      gc_ms: 12, players: 3, games: ["Spleef"], backup: true, pregeneration: false,
    },
  ] as unknown[],
};

const NOTHING = {
  ...VITALS, ticks_missing: "stopped", tick_state: null, target_tps: null, samples: [], heap: null, heap_missing: "stopped",
  gc: null, gc_missing: "stopped", slowdowns: [], status: "stopped",
};

const DETAILS = {
  worlds: [
    { world: "minecraft:overworld", loaded_chunks: 306, ticking_chunks: 182, entities: 106 },
    { world: "minijeux:arenes", loaded_chunks: 625, ticking_chunks: null, entities: null },
  ],
  worlds_missing: null as string | null,
  arenas: { total: 59, asleep: 57, awake: ["Jump"], waking: ["Rush · salle 2"] } as unknown,
  arenas_missing: null as string | null,
  wakes: [{ arena: "Rush · salle 2", ms: 95 }, { arena: "Jump", ms: 699 }],
};

const CHECKS = {
  anomalies: [] as unknown[],
  minecontrol_version: "1.1.0", minecraft_version: "26.1.2", software: "paper", software_build: 74, loader_version: null,
  java_major: 25, java_version: "25.0.5.1+2-LTS", minigames_revision: 51, minigames_available: 51,
  plugins: [
    { file_name: "TAB v6.3.0.jar", name: "TAB", version: "6.3.0", enabled: true },
    { file_name: "autre.jar", name: null, version: null, enabled: false },
  ],
};

const UPDATES = {
  installed_revision: 51, available_revision: 51, previous_revision: 50 as number | null, step: null,
  history: [
    {
      id: "b", started_at: "2026-12-31T18:00:00Z", ended_at: "2026-12-31T18:00:21Z", from_revision: 50, to_revision: 51,
      outcome: "done", files: 10592, error_code: null,
    },
    {
      id: "a", started_at: "2026-12-30T18:00:00Z", ended_at: "2026-12-30T18:00:21Z", from_revision: 50, to_revision: 51,
      outcome: "recovered_undone", files: 0, error_code: null,
    },
  ],
};

interface Mock {
  vitals: typeof VITALS;
  details: typeof DETAILS;
  checks: typeof CHECKS;
  updates: typeof UPDATES;
  server: unknown;
  sent: string[];
  asked: string[];
}

async function open(page: Page, change: Partial<Mock> = {}, tab = "diagnostic"): Promise<Mock> {
  const mock: Mock = { vitals: VITALS, details: DETAILS, checks: CHECKS, updates: UPDATES, server: SERVER, sent: [], asked: [], ...change };
  await page.route("**/api/v1/servers", (route) => route.fulfill({ json: { items: [mock.server], total: 1, running: 1 } }));
  await page.route(`**/api/v1/servers/${ID}/**`, (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname.split(`/servers/${ID}/`)[1] ?? "";
    mock.asked.push(path);
    if (request.method() !== "GET") mock.sent.push(`${path} ${request.postData() ?? ""}`.trim());
    if (path === "vitals") return route.fulfill({ json: mock.vitals });
    if (path === "vitals/settings") {
      const settings = request.postDataJSON() as typeof SETTINGS;
      mock.vitals = { ...mock.vitals, settings };
      return route.fulfill({ json: settings });
    }
    if (path === "vitals/details") return route.fulfill({ json: mock.details });
    if (path === "vitals/checks") return route.fulfill({ json: mock.checks });
    if (path === "minigames/updates") return route.fulfill({ json: mock.updates });
    if (path === "minigames/check") {
      return route.fulfill({ json: { checked: 10197, damaged: [], missing: ["plugins/zMenu/config.yml"], added: [] } });
    }
    if (path === "minigames/go-back") {
      mock.updates = { ...mock.updates, installed_revision: 50, previous_revision: null };
      return route.fulfill({ json: {} });
    }
    if (path === "metrics") {
      return route.fulfill({
        json: {
          server_id: ID, status: mock.vitals.status, live: mock.vitals.status === "running", interval_seconds: 5, uptime_seconds: 3725,
          memory_max_bytes: 2 * GIB, max_players: 20, players: null, tps: null,
          samples: [0, 1, 2].map((index) => ({ at: new Date(START + index * 5000).toISOString(), cpu_percent: 5, memory_bytes: GIB, players: 1 })),
        },
      });
    }
    return route.fulfill({ status: 404, json: { error: { code: "x", message: "x", details: [] } } });
  });
  await page.routeWebSocket(/\/ws\/servers\/[^/]+\/console/, (ws) => {
    ws.send(JSON.stringify({ type: "snapshot", run: 1, live: true, source: "memory", after: 0, lines: [] }));
  });
  await page.goto(`/servers/${ID}?onglet=${tab}`);
  return mock;
}

test("the diagnosis says first whether the game keeps its pace", async ({ page }) => {
  await open(page);
  await expect(page.getByRole("heading", { name: "Le serveur suit le rythme" })).toBeVisible();
  await expect(page.getByRole("img", { name: /En moyenne 6,7 ms, 95 pas sur 100 \(P95\) 12,3 ms, 99 pas sur 100 \(P99\) 41 ms\. Durée prévue : 50 ms/ })).toBeVisible();
  await expect(page.getByText("Aucune anomalie détectée.")).toBeVisible();
  // live at the top of the page too, with no button to ask for it
  const tiles = page.getByRole("group", { name: "Mesures du serveur" });
  await expect(tiles).toContainText("19,9 / 20");
  await expect(tiles.getByRole("button", { name: "Mesurer" })).toHaveCount(0);

  const slow = page.getByRole("list", { name: "Ralentissements" });
  await expect(slow).toContainText("12,3 TPS au plus bas, un pas de 1,2 s");
  await expect(slow).toContainText("3 joueurs en ligne · pendant : Spleef, une sauvegarde");
  await expect(slow).not.toContainText("nettoyage"); // 12 ms did not make it
  await expect(page.getByRole("img", { name: /^TPS sur 3 mesures, dernière valeur 19,9$/ })).toBeVisible();
  await expect(page.getByText("25.0.5.1+2-LTS")).toBeVisible();
  await expect(page.getByText("version inconnue")).toBeVisible();
});

test("the old address of the charts still opens the section", async ({ page }) => {
  await open(page, {}, "graphiques");
  await expect(page.getByRole("tab", { name: "Diagnostic" })).toHaveAttribute("aria-selected", "true");
});

test("a stopped server shows no figure, and no zero", async ({ page }) => {
  await open(page, { vitals: NOTHING, server: STOPPED });
  await expect(page.getByRole("heading", { name: "Rythme inconnu pour l’instant" })).toBeVisible();
  await expect(page.getByText("Non disponible. Le serveur est arrêté.")).toBeVisible();
  await expect(page.getByRole("img", { name: /Durée d’un pas/ })).toHaveCount(0);
  await expect(page.getByRole("tabpanel", { name: "Diagnostic" })).not.toContainText(/(^|\s)0 (TPS|ms|o)\b/);
});

test("each missing measure tells why", async ({ page }) => {
  await open(page, { vitals: { ...VITALS, ticks_missing: "software", samples: [], heap: null, heap_missing: "software", gc: null, gc_missing: "next_start" } });
  await expect(page.getByText("Seuls les serveurs Paper donnent cette mesure sans s’ouvrir au réseau.").first()).toBeVisible();
  await expect(page.getByRole("group", { name: "Mesures du serveur" }).getByRole("button", { name: "Mesurer" })).toBeVisible(); // still on demand
});

test("the advanced part is only asked for when it is shown", async ({ page }) => {
  const mock = await open(page);
  const part = page.getByRole("region", { name: "Mesures avancées" });
  await expect(part.getByRole("button", { name: "Afficher" })).toBeVisible();
  expect(mock.asked).not.toContain("vitals/details");
  await part.getByRole("button", { name: "Afficher" }).click();

  await expect(part.getByRole("row", { name: "Monde principal 306 182 106" })).toBeVisible();
  await expect(part.getByRole("row", { name: "Arènes des mini-jeux 625 Inconnu Inconnu" })).toBeVisible();
  await expect(part.getByRole("list", { name: "Arènes chargées" })).toContainText("Rush · salle 2 (chargement)");
  await expect(part.getByText("Endormies")).toBeVisible();
  await expect(part.getByRole("list", { name: "Derniers réveils" })).toContainText("699 ms");
  await expect(part.getByText("0,7 %")).toBeVisible();
  expect(mock.sent).toEqual(['vitals/settings {"level":"advanced","interval_seconds":10,"slow_tps":18,"slow_tick_ms":500}']);
  await part.getByRole("button", { name: "Masquer" }).click();
  await expect(part.getByRole("table")).toHaveCount(0);
});

test("an older version of the minigames does not tell its arenas", async ({ page }) => {
  const settings = { ...SETTINGS, level: "advanced" };
  await open(page, { vitals: { ...VITALS, settings }, details: { ...DETAILS, arenas: null, arenas_missing: "version", wakes: null as never } });
  await expect(page.getByText("Non disponible. Cette version ne donne pas cette mesure.")).toBeVisible();
  await expect(page.getByText("Temps de réveil des cartes")).toHaveCount(0);
});

test("the diagnosis is set as wished, and can be turned off", async ({ page }) => {
  const mock = await open(page);
  await page.getByRole("button", { name: "Régler" }).click();
  const form = page.getByRole("form", { name: "Réglages du diagnostic" });
  await form.getByLabel("Une mesure toutes les").selectOption("30");
  await form.getByLabel("Ralentissement sous").selectOption("15");
  await form.getByRole("radio", { name: /Coupé/ }).check();
  await expect(form.getByLabel("Une mesure toutes les")).toBeDisabled();
  mock.vitals = { ...NOTHING, status: "running", ticks_missing: "off", heap_missing: "off", gc_missing: "off" };
  await form.getByRole("button", { name: "Enregistrer" }).click();
  await expect(form).toBeHidden();
  expect(mock.sent).toEqual(['vitals/settings {"level":"off","interval_seconds":30,"slow_tps":15,"slow_tick_ms":500}']);
  await expect(page.getByText("Le diagnostic est coupé.", { exact: true })).toBeVisible();
  await expect(page.getByRole("region", { name: "Mesures avancées" })).toHaveCount(0);
});

test("what is wrong comes with what to do", async ({ page }) => {
  const anomalies = [
    { code: "plugin_missing", severity: "critical", number: 1, names: ["zMenu"] },
    { code: "disk_low", severity: "warning", number: 1.5 * GIB, names: [] },
    { code: "minigames_outdated", severity: "info", number: 52, names: [] },
  ];
  await open(page, { checks: { ...CHECKS, anomalies } });
  const list = page.getByRole("list", { name: "Anomalies détectées" });
  await expect(list.getByRole("listitem")).toHaveCount(3);
  await expect(list).toContainText("Il reste 1,5 Go.");
  await list.getByRole("link", { name: "Ouvrir les plugins" }).click();
  await expect(page).toHaveURL(/onglet=plugins/);
});

test("the files of the minigames are checked, and the older version comes back", async ({ page }) => {
  const mock = await open(page, { vitals: NOTHING, server: STOPPED });
  const journal = page.getByRole("list", { name: "Journal des mises à jour" });
  await expect(journal).toContainText("Passage de la version 50 à la 51");
  await expect(journal).toContainText(/10.592 fichiers vérifiés/);
  await expect(journal).toContainText("Interrompue, puis annulée toute seule : rien n’a changé");

  await page.getByRole("button", { name: "Vérifier les fichiers" }).click();
  await expect(page.getByText("1 fichier est abîmé ou absent")).toBeVisible();
  await expect(page.getByText("Absents : plugins/zMenu/config.yml")).toBeVisible();

  await page.getByRole("button", { name: "Revenir à la version précédente" }).click();
  const dialog = page.getByRole("alertdialog", { name: "Revenir à la version 50 ?" });
  await expect(dialog).toContainText("Le monde, le classement, les profils, les records et les succès ne changent pas.");
  await dialog.getByRole("button", { name: "Revenir" }).click();
  await expect(dialog).toBeHidden();
  expect(mock.sent).toEqual(["minigames/check", 'minigames/go-back {"revision":50}']);
  await expect(page.getByRole("button", { name: "Revenir à la version précédente" })).toHaveCount(0);
});

test("a running server is not brought back to an older version", async ({ page }) => {
  await open(page);
  await expect(page.getByRole("button", { name: "Revenir à la version précédente" })).toBeDisabled();
  await expect(page.getByText("Arrêtez le serveur pour revenir à la version 50.")).toBeVisible();
});

test("the panel fits a phone", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await open(page, { vitals: { ...VITALS, settings: { ...SETTINGS, level: "advanced" } } });
  await expect(page.getByRole("list", { name: "Derniers réveils" })).toBeVisible();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(0);
});
