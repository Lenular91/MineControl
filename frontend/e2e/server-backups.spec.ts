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


const STOPPED = { ...SERVER, status: "stopped", running: false, process: null };
const B1 = "1".repeat(32);
const B2 = "2".repeat(32);
const MIB = 2 ** 20;

function backup(id: string, overrides: Record<string, unknown> = {}) {
  return {
    id,
    server_id: ID,
    created_at: "2026-12-05T09:00:00Z",
    kind: "manual",
    label: null,
    minecraft_version: "26.3",
    size_bytes: 12 * MIB,
    file_count: 42,
    sha256: "a".repeat(64),
    running: false,
    ...overrides,
  };
}

function job(overrides: Record<string, unknown> = {}) {
  return {
    server_id: ID,
    operation: "backup",
    kind: "manual",
    phase: "archiving",
    done_bytes: 6 * MIB,
    total_bytes: 12 * MIB,
    backup_id: null,
    safety_backup_id: null,
    error_code: null,
    error_message: null,
    started_at: "2026-12-05T10:00:00Z",
    ...overrides,
  };
}

interface State {
  items: unknown[];
  job: unknown;
  schedule: { interval_hours: number | null; keep: number };
}

interface Call {
  method: string;
  url: string;
  body: unknown;
}

async function mockBackend(page: Page, state: State, server: Record<string, unknown> = SERVER) {
  const calls: Call[] = [];
  await page.route("**/api/v1/servers", (route) =>
    route.fulfill({ json: { items: [server], total: 1, running: server === SERVER ? 1 : 0 } }),
  );
  await page.route(`**/api/v1/servers/${ID}/metrics`, (route) => route.fulfill({ status: 503, json: { error: { code: "x", message: "x", details: [] } } }));
  await page.route(`**/api/v1/servers/${ID}/players`, (route) => route.fulfill({ status: 503, json: { error: { code: "x", message: "x", details: [] } } }));
  await page.route(`**/api/v1/servers/${ID}/files**`, (route) =>
    route.fulfill({ json: { server_id: ID, path: "", entries: [], truncated: false } }),
  );
  await page.route(`**/api/v1/servers/${ID}/diagnostics`, (route) =>
    route.fulfill({ json: { run: null, source: "none", findings: [], crash_report: null, crash_description: null } }),
  );
  await page.route(`**/api/v1/servers/${ID}/console/commands`, (route) => route.fulfill({ json: { items: [] } }));
  await page.route(`**/api/v1/servers/${ID}/properties`, (route) =>
    route.fulfill({ json: { server_id: ID, status: "stopped", exists: true, generated: false, items: [] } }),
  );
  await page.routeWebSocket(/\/ws\/servers\/[^/]+\/console/, (ws) => {
    ws.send(JSON.stringify({ type: "snapshot", run: 1, live: true, source: "memory", after: 0, lines: [] }));
  });
  await page.route(`**/api/v1/servers/${ID}/backups**`, (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const method = request.method();
    if (method !== "GET") {
      calls.push({ method, url: url.pathname + url.search, body: request.postDataJSON() as unknown });
    }
    if (method === "GET") {
      const total = state.items.reduce<number>((sum, item) => sum + (item as { size_bytes: number }).size_bytes, 0);
      return route.fulfill({ json: { items: state.items, total_bytes: total, job: state.job, schedule: state.schedule } });
    }
    if (method === "PUT") {
      state.schedule = request.postDataJSON() as State["schedule"];
      return route.fulfill({ json: state.schedule });
    }
    if (method === "DELETE") {
      state.items = state.items.filter((item) => !url.pathname.endsWith((item as { id: string }).id));
      return route.fulfill({ status: 204 });
    }
    state.job = url.pathname.endsWith("/restore")
      ? job({ operation: "restore", kind: "pre_restore", phase: "restoring", backup_id: B1 })
      : job();
    return route.fulfill({ status: 202, json: state.job });
  });
  return calls;
}

function fresh(): State {
  return {
    items: [
      backup(B1, { label: "Avant la mise à jour", running: true }),
      backup(B2, { kind: "automatic", created_at: "2026-12-04T09:00:00Z", size_bytes: 3 * MIB }),
    ],
    job: null,
    schedule: { interval_hours: 6, keep: 7 },
  };
}

test("lists the backups with what they hold", async ({ page }) => {
  await mockBackend(page, fresh());
  await page.goto(`/servers/${ID}?onglet=sauvegardes`);

  const list = page.getByRole("list", { name: "Sauvegardes" });
  await expect(list.getByRole("listitem")).toHaveCount(2);
  await expect(list).toContainText("Avant la mise à jour");
  await expect(list).toContainText("Manuelle");
  await expect(list).toContainText("Automatique");
  await expect(list).toContainText("12,0 Mo · 42 fichiers · Minecraft 26.3 · serveur en marche");
  await expect(page.getByText("2 sauvegardes, 15,0 Mo au total.")).toBeVisible();
  await expect(list.getByRole("link", { name: /^Télécharger la sauvegarde/ }).first()).toHaveAttribute(
    "href",
    `/api/v1/servers/${ID}/backups/${B1}/download`,
  );
  await expect(page.getByLabel("Fréquence")).toHaveValue("6");
});

test("a running server is backed up with a label, and the progress is shown", async ({ page }) => {
  const state = fresh();
  const calls = await mockBackend(page, state);
  await page.goto(`/servers/${ID}?onglet=sauvegardes`);

  await expect(page.getByText("Le serveur enregistre d'abord ses mondes")).toBeVisible();
  await page.getByLabel("Libellé (facultatif)").fill("Avant le dragon");
  await page.getByRole("button", { name: "Sauvegarder maintenant" }).click();

  const progress = page.getByRole("status", { name: "Opération en cours" });
  await expect(progress).toContainText("Sauvegarde : Copie des fichiers…");
  await expect(progress).toContainText("6,0 Mo sur 12,0 Mo");
  await expect(page.getByRole("button", { name: "Sauvegarder maintenant" })).toBeDisabled();
  expect(calls).toEqual([{ method: "POST", url: `/api/v1/servers/${ID}/backups`, body: { label: "Avant le dragon" } }]);

  state.job = job({ phase: "done", backup_id: B1 });
  await expect(page.getByRole("status").filter({ hasText: "Sauvegarde terminée" })).toBeVisible();
});

test("a failed backup is explained in French", async ({ page }) => {
  await mockBackend(page, { ...fresh(), job: job({ phase: "failed", error_code: "save_not_confirmed", error_message: "x" }) });
  await page.goto(`/servers/${ID}?onglet=sauvegardes`);

  await expect(page.getByRole("alert").filter({ hasText: "Le serveur n'a pas confirmé l'enregistrement" })).toBeVisible();
});

test("a restore needs a stopped server and its name", async ({ page }) => {
  const calls = await mockBackend(page, fresh(), STOPPED);
  await page.goto(`/servers/${ID}?onglet=sauvegardes`);

  await page.getByRole("button", { name: /^Restaurer la sauvegarde du/ }).first().click();
  const confirm = page.getByRole("alertdialog", { name: "Confirmer la restauration" });
  await expect(confirm).toContainText("Le dossier actuel est d'abord sauvegardé");
  await expect(confirm.getByRole("button", { name: "Restaurer" })).toBeDisabled();
  await confirm.getByLabel("Tapez « Survie » pour confirmer").fill("survie");
  await confirm.getByRole("button", { name: "Restaurer" }).click();

  await expect(page.getByRole("status", { name: "Opération en cours" })).toContainText(
    "Restauration : Remise en place des fichiers…",
  );
  expect(calls).toEqual([
    { method: "POST", url: `/api/v1/servers/${ID}/backups/${B1}/restore?confirm=survie`, body: null },
  ]);
});

test("no restore while the server runs", async ({ page }) => {
  await mockBackend(page, fresh());
  await page.goto(`/servers/${ID}?onglet=sauvegardes`);

  const button = page.getByRole("button", { name: /^Restaurer la sauvegarde du/ }).first();
  await expect(button).toBeDisabled();
  await expect(button).toHaveAttribute("title", "Arrêtez d'abord le serveur pour restaurer une sauvegarde.");
});

test("a deletion is confirmed first", async ({ page }) => {
  const calls = await mockBackend(page, fresh(), STOPPED);
  await page.goto(`/servers/${ID}?onglet=sauvegardes`);

  await page.getByRole("button", { name: /^Supprimer la sauvegarde du/ }).last().click();
  const confirm = page.getByRole("alertdialog", { name: "Confirmer la suppression de la sauvegarde" });
  await confirm.getByRole("button", { name: "Annuler" }).click();
  expect(calls).toEqual([]);

  await page.getByRole("button", { name: /^Supprimer la sauvegarde du/ }).last().click();
  await confirm.getByRole("button", { name: "Supprimer" }).click();

  await expect(page.getByRole("list", { name: "Sauvegardes" }).getByRole("listitem")).toHaveCount(1);
  expect(calls).toEqual([{ method: "DELETE", url: `/api/v1/servers/${ID}/backups/${B2}?confirm=${B2}`, body: null }]);
});

test("the schedule is changed and saved", async ({ page }) => {
  const calls = await mockBackend(page, fresh());
  await page.goto(`/servers/${ID}?onglet=sauvegardes`);

  const form = page.getByRole("form", { name: "Sauvegardes automatiques" });
  await expect(form.getByRole("button", { name: "Enregistrer" })).toBeDisabled();
  await form.getByLabel("Fréquence").selectOption("24");
  await form.getByLabel("Nombre à garder").fill("0");
  await expect(form.getByRole("button", { name: "Enregistrer" })).toBeDisabled();
  await form.getByLabel("Nombre à garder").fill("3");
  await form.getByRole("button", { name: "Enregistrer" }).click();

  await expect(form.getByRole("button", { name: "Enregistrer" })).toBeDisabled();
  expect(calls).toEqual([
    { method: "PUT", url: `/api/v1/servers/${ID}/backups/schedule`, body: { interval_hours: 24, keep: 3 } },
  ]);
});

test("no backup yet", async ({ page }) => {
  await mockBackend(page, { items: [], job: null, schedule: { interval_hours: null, keep: 7 } }, STOPPED);
  await page.goto(`/servers/${ID}?onglet=sauvegardes`);

  await expect(page.getByText("Aucune sauvegarde pour l'instant.")).toBeVisible();
  await expect(page.getByLabel("Nombre à garder")).toBeDisabled();
});
