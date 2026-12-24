import { expect, test, type Page } from "@playwright/test";

// The backend is mocked: export and import of a server (ADR 0035).
const ID = "8".repeat(32);
const NEW_ID = "9".repeat(32);
const JOB = "a".repeat(32);

const SERVER = {
  id: ID,
  name: "Survie",
  software: "vanilla",
  minecraft_version: "1.21.4",
  software_build: null,
  loader_version: null,
  java_major: 21,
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

const failure = { status: 503, json: { error: { code: "x", message: "x", details: [] } } };

function exportJob(phase: string, overrides: Record<string, unknown> = {}) {
  return {
    server_id: ID,
    phase,
    done_bytes: 10,
    total_bytes: 100,
    file_name: phase === "done" ? "Survie-2026-12-10.minecontrol.zip" : null,
    error_code: null,
    error_message: null,
    started_at: "2026-12-10T10:00:00Z",
    ...overrides,
  };
}

function importJob(phase: string, overrides: Record<string, unknown> = {}) {
  return {
    job_id: JOB,
    phase,
    server_id: phase === "checking" ? null : NEW_ID,
    adjustments: [] as unknown[],
    done_bytes: 0,
    total_bytes: 0,
    error_code: null,
    error_message: null,
    started_at: "2026-12-10T10:00:00Z",
    ...overrides,
  };
}

async function serverPage(page: Page) {
  await page.route("**/api/v1/servers", (route) => route.fulfill({ json: { items: [SERVER], total: 1, running: 0 } }));
  for (const part of ["metrics", "players", "backups", "properties", "plugins", "friends", "stats", "datapacks"]) {
    await page.route(`**/api/v1/servers/${ID}/${part}**`, (route) => route.fulfill(failure));
  }
  await page.route(`**/api/v1/servers/${ID}/diagnostics`, (route) =>
    route.fulfill({ json: { run: null, source: "none", findings: [], crash_report: null, crash_description: null } }),
  );
  await page.route(`**/api/v1/servers/${ID}/recommendations`, (route) =>
    route.fulfill({ json: { server_id: ID, lagging: false, items: [] } }),
  );
  await page.route(`**/api/v1/servers/${ID}/console/commands`, (route) => route.fulfill({ json: { items: [] } }));
  await page.routeWebSocket(/\/ws\/servers\/[^/]+\/console/, (ws) => {
    ws.send(JSON.stringify({ type: "snapshot", run: 1, live: true, source: "memory", after: 0, lines: [] }));
  });
}

test("export shows progress then offers the download", async ({ page }) => {
  await serverPage(page);
  const phases = ["backing_up", "packing", "done"];
  let started = false;
  let polls = 0;
  await page.route(`**/api/v1/servers/${ID}/export`, (route) => {
    if (route.request().method() === "POST") {
      started = true;
      return route.fulfill({ status: 202, json: exportJob("backing_up") });
    }
    if (!started) return route.fulfill({ json: null });
    polls += 1;
    const phase = phases[Math.min(Math.floor(polls / 2), phases.length - 1)] ?? "done";
    return route.fulfill({ json: exportJob(phase) });
  });

  await page.goto(`/servers/${ID}`);
  await page.getByRole("button", { name: "Exporter" }).click();
  const panel = page.getByRole("group", { name: "Exporter ce serveur" });
  await expect(
    panel.getByText("Le fichier contient le monde, les réglages, toutes les sauvegardes et l'historique des statistiques."),
  ).toBeVisible();
  await panel.getByRole("button", { name: "Exporter le serveur" }).click();

  await expect(panel.getByText("Sauvegarde en cours…")).toBeVisible();
  await expect(panel.getByText("Préparation du fichier…")).toBeVisible();
  const download = panel.getByRole("link", { name: "Télécharger le transfert privé" });
  await expect(download).toBeVisible();
  await expect(download).toHaveAttribute("href", `/api/v1/servers/${ID}/export/file`);
});

test("the export panel hides the banner behind its text", async ({ page }) => {
  await serverPage(page);
  await page.route(`**/api/v1/servers/${ID}/export`, (route) => route.fulfill({ json: null }));
  await page.goto(`/servers/${ID}`);
  await page.getByRole("button", { name: "Exporter" }).click();
  const panel = page.getByRole("group", { name: "Exporter ce serveur" });
  await expect(panel).toBeVisible();
  const background = await panel.evaluate((node) => getComputedStyle(node.parentElement ?? node).backgroundColor);
  expect(background).not.toBe("rgba(0, 0, 0, 0)");
});

test("map export never offers the private transfer link for a shared map", async ({ page }) => {
  await serverPage(page);
  const map = exportJob("done", { world_only: true, file_name: "Carte.zip" });
  let mode: string | null = null;
  await page.route(`**/api/v1/servers/${ID}/export**`, (route) => {
    if (route.request().method() === "POST") {
      mode = new URL(route.request().url()).searchParams.get("world_only");
      return route.fulfill({ status: 202, json: map });
    }
    return route.fulfill({ json: null });
  });
  await page.goto(`/servers/${ID}`);
  await page.getByRole("button", { name: "Exporter" }).click();
  const panel = page.getByRole("group", { name: "Exporter ce serveur" });
  await panel.getByRole("button", { name: "Exporter la carte seule" }).click();
  await expect(panel.getByRole("link", { name: "Télécharger la carte" })).toHaveAttribute(
    "href",
    `/api/v1/servers/${ID}/export/file?world_only=true`,
  );
  expect(mode).toBe("true");
  await expect(panel.getByRole("link")).toHaveCount(1);
});

test("import sends the file, shows phases and adjustments, then opens the server", async ({ page }) => {
  await page.route("**/api/v1/servers", (route) => route.fulfill({ json: { items: [SERVER], total: 1, running: 0 } }));
  let sent: { size: string | null; body: string | null } | null = null;
  await page.route("**/api/v1/servers/import?**", (route) => {
    const url = new URL(route.request().url());
    sent = { size: url.searchParams.get("size"), body: route.request().postData() };
    return route.fulfill({ status: 202, json: importJob("checking") });
  });
  const phases = ["checking", "installing", "restoring", "done"];
  let polls = 0;
  await page.route(`**/api/v1/servers/import/${JOB}`, (route) => {
    polls += 1;
    const phase = phases[Math.min(Math.floor(polls / 2), phases.length - 1)] ?? "done";
    return route.fulfill({
      json: importJob(phase, {
        adjustments:
          phase === "checking"
            ? []
            : [
                { field: "name", before: "Survie", after: "Survie (2)" },
                { field: "port", before: "25565", after: "25566" },
                { field: "memory", before: "8192", after: "4096" },
              ],
      }),
    });
  });

  await page.goto("/servers");
  await page.getByRole("button", { name: "Importer un serveur" }).click();
  const panel = page.getByRole("group", { name: "Importer un serveur" });
  await expect(panel.getByText("Choisissez un fichier .minecontrol.zip exporté depuis MineControl.")).toBeVisible();
  await panel.locator('input[type="file"]').setInputFiles({
    name: "Survie-2026-12-10.minecontrol.zip",
    mimeType: "application/zip",
    buffer: Buffer.from("PK fake export"),
  });

  await expect(panel.getByText("Installation du serveur…")).toBeVisible();
  await expect(panel.getByText("Restauration du monde…")).toBeVisible();
  await expect(panel.getByText("Serveur importé. Acceptez le CLUF Minecraft avant de le démarrer.")).toBeVisible();
  await expect(panel.getByText("Nom changé en « Survie (2) » (déjà pris)")).toBeVisible();
  await expect(panel.getByText("Port changé en 25566 (déjà pris)")).toBeVisible();
  await expect(panel.getByText("Mémoire ramenée à 4096 Mo (ce PC en a moins)")).toBeVisible();
  expect(sent).toEqual({ size: String("PK fake export".length), body: "PK fake export" });
  await expect(panel.getByRole("link", { name: "Ouvrir le serveur" })).toHaveAttribute("href", `/servers/${NEW_ID}`);
});

test("import of an invalid file explains the error", async ({ page }) => {
  await page.route("**/api/v1/servers", (route) => route.fulfill({ json: { items: [SERVER], total: 1, running: 0 } }));
  await page.route("**/api/v1/servers/import?**", (route) =>
    route.fulfill({ status: 202, json: importJob("checking") }),
  );
  await page.route(`**/api/v1/servers/import/${JOB}`, (route) =>
    route.fulfill({
      json: importJob("failed", {
        server_id: null,
        error_code: "export_file_invalid",
        error_message: "This file is not a server exported by MineControl: x",
      }),
    }),
  );

  await page.goto("/servers");
  await page.getByRole("button", { name: "Importer un serveur" }).click();
  const panel = page.getByRole("group", { name: "Importer un serveur" });
  await panel.locator('input[type="file"]').setInputFiles({
    name: "photo.zip",
    mimeType: "application/zip",
    buffer: Buffer.from("not a package"),
  });

  await expect(panel.getByText("Ce fichier n'est pas un serveur exporté par MineControl.")).toBeVisible();
  await expect(panel.getByRole("link", { name: "Ouvrir le serveur" })).toHaveCount(0);
});
