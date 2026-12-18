import { expect, test, type Page, type WebSocketRoute } from "@playwright/test";

// The backend and its console WebSocket are mocked: no Java process is started.
const ID = "c".repeat(32);

const SERVER = {
  id: ID,
  name: "Créative",
  software: "paper",
  minecraft_version: "26.3",
  software_build: 271,
  loader_version: null,
  java_major: 25,
  memory_min_mb: 1024,
  memory_max_mb: 2048,
  port: 25571,
  max_players: 10,
  gamemode: "creative",
  difficulty: "peaceful",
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
  },
  created_at: "2026-12-04T17:00:00Z",
  updated_at: "2026-12-04T17:00:00Z",
  reliability: { restart_on_crash: false, daily_restart_time: null, start_with_app: false },
  crash_restart: null,
  crash_restart_abandoned: false,
  scheduled_restart_at: null,
};

interface Line {
  seq: number;
  text: string;
}

function lines(from: number, texts: string[]): Line[] {
  return texts.map((text, index) => ({ seq: from + index, text }));
}

interface Console {
  sockets: WebSocketRoute[];
  urls: URL[];
  history: string[];
  sent: string[];
  error: { status: number; code: string } | null;
}

async function mockBackend(
  page: Page,
  onConnect: (ws: WebSocketRoute, url: URL) => void,
  server: Record<string, unknown> = SERVER,
): Promise<Console> {
  const console: Console = { sockets: [], urls: [], history: [], sent: [], error: null };
  await page.route("**/api/v1/servers", (route) =>
    route.fulfill({ json: { items: [server], total: 1, running: 1 } }),
  );
  await page.route(`**/api/v1/servers/${ID}/players`, (route) =>
    route.fulfill({
      json: {
        server_id: ID,
        running: false,
        online: null,
        whitelist_enabled: false,
        whitelist: [],
        operators: [],
        banned_players: [],
        banned_ips: [],
        unreadable: [],
      },
    }),
  );
  await page.route(`**/api/v1/servers/${ID}/backups`, (route) =>
    route.fulfill({ json: { items: [], total_bytes: 0, job: null, schedule: { interval_hours: null, keep: 7 } } }),
  );
  await page.route(`**/api/v1/servers/${ID}/properties`, (route) =>
    route.fulfill({ json: { server_id: ID, status: "stopped", exists: true, generated: false, items: [] } }),
  );
  await page.route(`**/api/v1/servers/${ID}/metrics`, (route) =>
    route.fulfill({
      json: {
        server_id: ID,
        status: server.status,
        live: false,
        interval_seconds: 5,
        uptime_seconds: null,
        memory_max_bytes: 2048 * 2 ** 20,
        max_players: 10,
        players: null,
        tps: null,
        samples: [],
      },
    }),
  );
  await page.route(`**/api/v1/servers/${ID}/files**`, (route) =>
    route.fulfill({ json: { server_id: ID, path: "", entries: [], truncated: false } }),
  );
  await page.route(`**/api/v1/servers/${ID}/plugins**`, (route) =>
    route.fulfill({ json: { server_id: ID, supported: true, status: server.status, items: [] } }),
  );
  await page.route(`**/api/v1/servers/${ID}/diagnostics`, (route) =>
    route.fulfill({ json: { run: null, source: "none", findings: [], crash_report: null, crash_description: null } }),
  );
  await page.route(`**/api/v1/servers/${ID}/console/commands`, (route) => {
    const request = route.request();
    const item = (command: string, id: number) => ({ id, command, sent_at: "2026-12-05T10:00:00Z" });
    if (request.method() === "GET") {
      return route.fulfill({ json: { items: console.history.map(item) } });
    }
    const { command } = request.postDataJSON() as { command: string };
    console.sent.push(command);
    if (console.error) {
      return route.fulfill({
        status: console.error.status,
        json: { error: { code: console.error.code, message: "error", details: [] } },
      });
    }
    console.history.push(command);
    return route.fulfill({
      json: { command: item(command, console.history.length), stopping: false, server },
    });
  });
  await page.routeWebSocket(/\/ws\/servers\/[^/]+\/console/, (ws) => {
    const url = new URL(ws.url());
    console.sockets.push(ws);
    console.urls.push(url);
    onConnect(ws, url);
  });
  return console;
}

function socket(mocked: Console, index = 0): WebSocketRoute {
  const ws = mocked.sockets[index];
  if (!ws) throw new Error(`no WebSocket #${String(index)}`);
  return ws;
}

function send(ws: WebSocketRoute, message: Record<string, unknown>) {
  ws.send(JSON.stringify(message));
}

function snapshot(ws: WebSocketRoute, texts: string[], extra: Record<string, unknown> = {}) {
  const sent = lines(1, texts);
  send(ws, { type: "snapshot", run: 1, live: true, source: "memory", after: sent.length, lines: sent, ...extra });
}

function output(page: Page) {
  return page.getByRole("log", { name: "Sortie du serveur" });
}

test("shows the live output, coloured by level, as plain text", async ({ page }) => {
  const mocked = await mockBackend(page, (ws) => {
    snapshot(ws, [
      "WARNING: sun.misc.Unsafe::objectFieldOffset will be removed in a future release",
      "[10:00:00 INFO]: Starting minecraft server version 26.3",
      "[10:00:05 WARN]: Can't keep up! Is the server overloaded?",
      "[10:00:06 ERROR]: Could not pass event",
      "\tat org.example.Plugin.onEvent(Plugin.java:42)",
      "[10:00:09 INFO]: <Alex> <img src=x onerror=alert(1)>",
    ]);
  });
  await page.goto("/servers");
  await page.getByRole("link", { name: "Console" }).click();

  await expect(page).toHaveURL(new RegExp(`/servers/${ID}$`));
  await expect(page.getByRole("heading", { name: "Créative" })).toBeVisible();
  await expect(page.getByText("En direct")).toBeVisible();
  await expect(output(page).locator("[data-level=warn]")).toHaveText([/^WARNING: sun.misc/, /Can't keep up/]);
  await expect(output(page).locator("[data-level=error]")).toHaveCount(2); // with its stack trace
  await expect(output(page)).toContainText("<Alex> <img src=x onerror=alert(1)>");
  await expect(output(page).locator("img")).toHaveCount(0);

  send(socket(mocked), { type: "lines", run: 1, live: true, after: 8, lines: lines(7, ["> say hi", "[10:01:00 INFO]: [Server] hi"]) });
  await expect(output(page).locator("[data-level=command]")).toHaveText("> say hi");
  await expect(output(page)).toContainText("[Server] hi");
});

test("search keeps the matching lines", async ({ page }) => {
  await mockBackend(page, (ws) => {
    snapshot(ws, ["Alex joined the game", "Steve joined the game", "Alex left the game"]);
  });
  await page.goto(`/servers/${ID}`);
  await expect(output(page)).toContainText("Steve");

  await page.getByRole("searchbox", { name: "Rechercher dans la console" }).fill("alex");
  await expect(output(page).locator("[data-level]")).toHaveCount(2);
  await expect(output(page).locator("mark")).toHaveText(["Alex", "Alex"]);
  await expect(page.getByText("2 lignes sur 3")).toBeVisible();

  await page.getByRole("searchbox", { name: "Rechercher dans la console" }).fill("creeper");
  await expect(output(page)).toContainText("Aucune ligne ne correspond à la recherche.");
});

test("scrolling up pauses the view until asked to follow again", async ({ page }) => {
  const mocked = await mockBackend(page, (ws) => {
    snapshot(ws, Array.from({ length: 200 }, (_, index) => `ligne ${String(index)}`));
  });
  await page.goto(`/servers/${ID}`);
  await expect(output(page)).toContainText("ligne 199");
  await expect.poll(() => output(page).evaluate((el) => el.scrollHeight - el.scrollTop - el.clientHeight)).toBeLessThan(5);

  await output(page).evaluate((el) => {
    el.scrollTop = 0;
  });
  await expect(page.getByRole("button", { name: "Reprendre le défilement" })).toBeVisible();
  send(socket(mocked), { type: "lines", run: 1, live: true, after: 202, lines: lines(201, ["nouvelle A", "nouvelle B"]) });
  const resume = page.getByRole("button", { name: "2 nouvelles lignes" });
  await expect(resume).toBeVisible();
  expect(await output(page).evaluate((el) => el.scrollTop)).toBe(0);

  await resume.click();
  await expect(resume).toBeHidden();
  await expect.poll(() => output(page).evaluate((el) => el.scrollHeight - el.scrollTop - el.clientHeight)).toBeLessThan(5);
});

test("reconnects after a cut and resumes from the last line", async ({ page }) => {
  const mocked = await mockBackend(page, (ws, url) => {
    if (url.searchParams.has("after")) {
      send(ws, { type: "lines", run: 1, live: true, after: 3, lines: lines(3, ["manquée"]) });
    } else {
      snapshot(ws, ["un", "deux"]);
    }
  });
  await page.goto(`/servers/${ID}`);
  await expect(output(page)).toContainText("deux");

  await socket(mocked).close();
  await expect(output(page)).toContainText("manquée");
  expect(mocked.urls[1]?.search).toBe("?run=1&after=2");
  await expect(output(page).locator("[data-level]")).toHaveText(["un", "deux", "manquée"]);
  await expect(page.getByText("En direct")).toBeVisible();
});

test("a stopped server shows its last log file, a new one invites to start it", async ({ page }) => {
  await mockBackend(page, (ws) => {
    send(ws, {
      type: "snapshot",
      run: 0,
      live: false,
      source: "log_file",
      after: 0,
      lines: [{ seq: 0, text: "[09:00:00 INFO]: Stopping server" }],
    });
  });
  await page.goto(`/servers/${ID}`);
  await expect(page.getByRole("region", { name: "Console" }).getByText("Serveur arrêté")).toBeVisible();
  await expect(page.getByText("Dernière exécution, lue dans")).toBeVisible();
  await expect(output(page)).toContainText("Stopping server");
});

test("an empty console and an unknown server", async ({ page }) => {
  await mockBackend(page, (ws) => {
    send(ws, { type: "snapshot", run: 0, live: false, source: "none", after: 0, lines: [] });
  });
  await page.goto(`/servers/${ID}`);
  await expect(output(page)).toContainText("Aucune sortie pour l'instant");

  await page.goto(`/servers/${"0".repeat(32)}`);
  await expect(page.getByRole("heading", { name: "Serveur introuvable" })).toBeVisible();
  await page.getByRole("main").getByRole("link", { name: "Serveurs" }).click();
  await expect(page).toHaveURL(/\/servers$/);
});

// --------------------------------------------------------------------------- commands

function commandField(page: Page) {
  return page.getByRole("textbox", { name: "Commande" });
}

test("sends a command, then recalls the previous ones with the arrows", async ({ page }) => {
  const mocked = await mockBackend(page, (ws) => {
    snapshot(ws, ["[10:00:09 INFO]: Done (9.1s)!"]);
  });
  mocked.history.push("time set day", "list", "list");
  await page.goto(`/servers/${ID}`);
  const field = commandField(page);

  await field.fill("/say Bonjour");
  await field.press("Enter");
  await expect(field).toHaveValue("");
  expect(mocked.sent).toEqual(["/say Bonjour"]);

  await field.fill("en cours");
  await field.press("ArrowUp");
  await expect(field).toHaveValue("/say Bonjour");
  await field.press("ArrowUp");
  await expect(field).toHaveValue("list"); // repeats in a row are recalled once
  await field.press("ArrowUp");
  await expect(field).toHaveValue("time set day");
  await field.press("ArrowUp");
  await expect(field).toHaveValue("time set day"); // the oldest
  await field.press("ArrowDown");
  await field.press("ArrowDown");
  await field.press("ArrowDown");
  await expect(field).toHaveValue("en cours"); // back to what was being typed

  await page.getByRole("button", { name: "Envoyer", exact: true }).click();
  expect(mocked.sent).toEqual(["/say Bonjour", "en cours"]);
});

test("a refused command is explained in French and kept in the field", async ({ page }) => {
  const mocked = await mockBackend(page, (ws) => {
    snapshot(ws, ["[10:00:09 INFO]: Done (9.1s)!"]);
  });
  mocked.error = { status: 409, code: "server_stopping" };
  await page.goto(`/servers/${ID}`);

  await commandField(page).fill("say trop tard");
  await commandField(page).press("Enter");

  await expect(page.getByRole("alert")).toHaveText("Le serveur est en train de s'arrêter.");
  await expect(commandField(page)).toHaveValue("say trop tard");
});

test("no command can be typed while the server is stopped", async ({ page }) => {
  await mockBackend(
    page,
    (ws) => {
      send(ws, { type: "snapshot", run: 0, live: false, source: "none", after: 0, lines: [] });
    },
    { ...SERVER, status: "stopped", running: false, process: null },
  );
  await page.goto(`/servers/${ID}`);

  await expect(commandField(page)).toBeDisabled();
  await expect(page.getByText("Démarrez le serveur pour lui envoyer des commandes.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Envoyer", exact: true })).toBeDisabled();
});

test("the console uses the preview size, spacing and wrapping settings", async ({ page }) => {
  await mockBackend(page, (ws) => { snapshot(ws, ["[12:00] " + "abc".repeat(300)]); });
  await page.goto("/settings?section=console");
  await page.getByText("16 px", { exact: true }).click();
  await page.getByText("Aéré", { exact: true }).click();
  await page.getByRole("switch", { name: "Retour à la ligne automatique" }).click();
  await page.goto("/servers/" + ID);
  const line = output(page).locator("[data-level=info]");
  await expect(line).toHaveCSS("font-size", "16px");
  await expect(line).toHaveCSS("line-height", "32px");
  await expect(line).toHaveCSS("white-space", "pre");
  expect(await output(page).evaluate((el) => el.scrollWidth > el.clientWidth)).toBe(true);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test("fullscreen and switching tabs keep the console stream, filter and draft", async ({ page }) => {
  const mock = await mockBackend(page, (ws) => { snapshot(ws, ["Alex joined the game", "Steve joined the game"]); });
  await page.goto(`/servers/${ID}`);
  await expect(output(page)).toContainText("Steve");
  const search = page.getByRole("searchbox", { name: "Rechercher dans la console" });
  const input = page.getByRole("textbox", { name: "Commande" });
  await search.fill("Alex");
  await input.fill("say Bienvenue");
  await page.getByRole("button", { name: "Console en plein écran" }).click();
  await expect.poll(() => page.evaluate(() => document.fullscreenElement?.getAttribute("aria-label"))).toBe("Console");
  await expect(input).toBeInViewport();
  await page.getByRole("button", { name: "Quitter le plein écran" }).click();
  await expect.poll(() => page.evaluate(() => document.fullscreenElement === null)).toBe(true);
  await page.getByRole("tab", { name: "Joueurs" }).click();
  await expect(output(page)).toBeHidden();
  await page.getByRole("tab", { name: "Console" }).click();
  await expect(input).toHaveValue("say Bienvenue");
  await expect(search).toHaveValue("Alex");
  await expect(output(page)).not.toContainText("Steve");
  expect(mock.sockets).toHaveLength(1);
  expect(mock.sent).toEqual([]);
});
