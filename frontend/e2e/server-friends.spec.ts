import { expect, test, type Page } from "@playwright/test";

import { onLinux } from "./linux";

// The page keeps polling: a relayed answer may still be on its way when a test ends.
test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: "ignoreErrors" });
});

// The backend is mocked: the server's port on the box (ADR 0032).
const ID = "8".repeat(32);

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
  open_to_friends: true,
  crash_restart: null,
  crash_restart_abandoned: false,
  scheduled_restart_at: null,
};

interface FriendsBody {
  whitelist_enabled: boolean;
  whitelist_empty: boolean | null;
  allow_public: boolean;
  open_to_friends: boolean;
  state: string;
  address: string | null;
  external_port: number | null;
  error_code: string | null;
  error_message: string | null;
}

const CLOSED: FriendsBody = {
  whitelist_enabled: true,
  whitelist_empty: false,
  allow_public: false,
  open_to_friends: false,
  state: "closed",
  address: null,
  external_port: null,
  error_code: null,
  error_message: null,
};
const OPEN: FriendsBody = { ...CLOSED, open_to_friends: true, state: "open", address: "86.1.2.3", external_port: 25565 };

interface Options {
  friends: FriendsBody[]; // answered in turn, then the last one
  server?: Record<string, unknown>;
  remote?: boolean;
}

async function mockBackend(page: Page, { friends, server = {}, remote = false }: Options) {
  const queue = [...friends];
  const puts: unknown[] = [];
  const firewall: string[] = [];
  const failure = { status: 503, json: { error: { code: "x", message: "x", details: [] } } };
  await page.route("**/api/v1/remote/session", (route) =>
    route.fulfill({ json: { remote, authenticated: true } }),
  );
  await page.route("**/api/v1/servers", (route) =>
    route.fulfill({ json: { items: [{ ...SERVER, ...server }], total: 1, running: 1 } }),
  );
  for (const part of ["metrics", "players", "backups", "properties", "plugins"]) {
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
  await page.route(`**/api/v1/servers/${ID}/friends`, (route) => {
    if (route.request().method() === "PUT") {
      const body = route.request().postDataJSON() as { open: boolean };
      puts.push(body);
      const next = body.open ? { ...OPEN, state: "opening", address: null, external_port: null } : CLOSED;
      queue.splice(0, queue.length, next, ...(body.open ? [OPEN] : []));
      return route.fulfill({ json: next });
    }
    const current = queue.length > 1 ? queue.shift() : queue[0];
    return route.fulfill({ json: current });
  });
  await page.route(`**/api/v1/servers/${ID}/friends/firewall`, (route) => {
    firewall.push(route.request().method());
    return route.fulfill({ status: 204 });
  });
  return { puts, firewall };
}

function card(page: Page) {
  return page.locator('[data-slot="card"]').filter({ hasText: "Jouer avec des amis" });
}

test("closed, then opened with the address to copy", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  const { puts } = await mockBackend(page, { friends: [CLOSED] });
  await page.goto(`/servers/${ID}`);

  const friends = card(page);
  await expect(friends.getByText("MineControl ne demande aucune ouverture")).toBeVisible();
  await friends.getByRole("checkbox", { name: /Ouvrir sur Internet/ }).check();

  await expect(friends.getByText("Ouverture du port sur la box…")).toBeVisible();
  await expect(friends.getByText("86.1.2.3", { exact: true })).toBeVisible({ timeout: 10_000 });
  expect(puts).toEqual([{ open: true }]);
  await friends.getByRole("button", { name: "Copier" }).click();
  await expect(friends.getByRole("button", { name: "Copié" })).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe("86.1.2.3");
});

test("another port is shown in the address", async ({ page }) => {
  await mockBackend(page, { friends: [{ ...OPEN, address: "86.1.2.3:25566", external_port: 25566 }] });
  await page.goto(`/servers/${ID}`);

  await expect(card(page).getByText("86.1.2.3:25566")).toBeVisible();
});

test("UPnP off on the box: help to turn it on", async ({ page }) => {
  await mockBackend(page, {
    friends: [{ ...OPEN, state: "failed", address: null, external_port: null, error_code: "upnp_not_found", error_message: "Aucune box compatible UPnP n'a répondu." }],
  });
  await page.goto(`/servers/${ID}`);

  const friends = card(page);
  await expect(friends.getByText("Impossible")).toBeVisible();
  await expect(friends.getByText("Activez l'UPnP dans l'interface de votre box")).toBeVisible();
});

test("no public address: friends cannot join directly", async ({ page }) => {
  await mockBackend(page, {
    friends: [{ ...OPEN, state: "failed", address: null, external_port: null, error_code: "upnp_no_public_address", error_message: "Pas d'adresse publique." }],
  });
  await page.goto(`/servers/${ID}`);

  await expect(card(page).getByText(/vos amis ne peuvent pas vous rejoindre directement/)).toBeVisible();
});

test("free ports refused by the box: the Free fullstack IP is suggested", async ({ page }) => {
  await mockBackend(page, {
    friends: [{ ...OPEN, state: "failed", address: null, external_port: null, error_code: "upnp_port_refused", error_message: "La box refuse d'ouvrir ces ports alors qu'ils sont libres." }],
  });
  await page.goto(`/servers/${ID}`);

  await expect(card(page).getByText(/demandez une « IP fullstack » \(gratuite\) dans votre espace abonné, redémarrez la box/)).toBeVisible();
});

test("stopped server: the address comes at its start", async ({ page }) => {
  await mockBackend(page, { friends: [{ ...CLOSED, open_to_friends: true }], server: { running: false, status: "stopped", process: null } });
  await page.goto(`/servers/${ID}`);

  await expect(card(page).getByText("Serveur arrêté : l'adresse apparaîtra au démarrage.")).toBeVisible();
});

test("firewall button on this PC", async ({ page }) => {
  const { firewall } = await mockBackend(page, { friends: [OPEN] });
  await page.goto(`/servers/${ID}`);

  await card(page).getByRole("button", { name: "Autoriser dans le pare-feu Windows" }).click();

  const said = page.getByRole("region", { name: /Notifications/ }).getByRole("listitem");
  await expect(said.filter({ hasText: "Le port du serveur est autorisé sur les réseaux privés." })).toHaveCount(1);
  expect(firewall).toEqual(["POST"]);
});

test("firewall button hidden from remote access", async ({ page }) => {
  await mockBackend(page, { friends: [OPEN], remote: true });
  await page.goto(`/servers/${ID}`);

  await expect(card(page).getByText("86.1.2.3", { exact: true })).toBeVisible();
  await expect(card(page).getByRole("button", { name: "Autoriser dans le pare-feu Windows" })).toHaveCount(0);
});

test("no Windows firewall button on Linux", async ({ page }) => {
  await onLinux(page);
  await mockBackend(page, { friends: [OPEN] });
  const system = page.waitForResponse("**/api/v1/system");
  await page.goto(`/servers/${ID}`);
  await system;

  await expect(card(page).getByText("86.1.2.3", { exact: true })).toBeVisible();
  await expect(card(page).getByRole("button", { name: "Autoriser dans le pare-feu Windows" })).toHaveCount(0);
});

test("a server without a whitelist needs explicit public consent", async ({ page }) => {
  const { puts } = await mockBackend(page, { friends: [{ ...CLOSED, whitelist_enabled: false }] });
  await page.goto(`/servers/${ID}`);
  const control = card(page).getByRole("checkbox", { name: /Ouvrir sur Internet/ });
  await control.click();
  await page.getByRole("button", { name: "Annuler" }).click();
  expect(puts).toEqual([]);
  await expect(control).not.toBeChecked();
  await control.click();
  await page.getByRole("button", { name: "Autoriser l’accès public" }).click();
  await expect.poll(() => puts).toEqual([{ open: true, allow_public: true }]);
});

test("a failed port closure is visible even with opening disabled", async ({ page }) => {
  const warning = "Fermeture du port 25565 non confirmée. Vérifiez la box.";
  await mockBackend(page, {
    friends: [{ ...CLOSED, state: "failed", error_code: "upnp_close_failed", error_message: warning }],
  });
  await page.goto(`/servers/${ID}`);
  await expect(card(page).getByRole("alert")).toHaveText(warning);
});

test("whitelist changes refresh the friends card without reloading the page", async ({ page }) => {
  const { puts } = await mockBackend(page, { friends: [CLOSED] });
  let enabled = true;
  let listed = false;
  let reads = 0;
  const players = () => ({
    server_id: ID, running: true, online: null, whitelist_enabled: enabled,
    whitelist: listed ? [{ name: "Alex", uuid: null }] : [],
    operators: [], banned_players: [], banned_ips: [], unreadable: [],
  });
  await page.route(`**/api/v1/servers/${ID}/friends`, (route) => {
    if (route.request().method() !== "GET") return route.fallback();
    reads += 1;
    return route.fulfill({ json: { ...CLOSED, whitelist_enabled: enabled, whitelist_empty: enabled ? !listed : null } });
  });
  await page.route(`**/api/v1/servers/${ID}/players`, (route) => route.fulfill({ json: players() }));
  await page.route(`**/api/v1/servers/${ID}/players/actions`, (route) => {
    const { action } = route.request().postDataJSON() as { action: string };
    if (action === "whitelist_off") enabled = false;
    if (action === "whitelist_on") enabled = true;
    if (action === "whitelist_add") listed = true;
    return route.fulfill({ json: { command: action, applied: true, players: players() } });
  });

  await page.goto(`/servers/${ID}`);
  const warning = card(page).getByText(/La liste blanche est vide/);
  await expect(warning).toBeVisible();
  await warning.getByRole("link", { name: "Joueurs" }).click();
  const whitelist = page.getByRole("region", { name: "Liste blanche" });
  const control = card(page).getByRole("checkbox", { name: /Ouvrir sur Internet/ });

  const before = reads;
  await whitelist.getByRole("button", { name: "Désactiver" }).click();
  await expect.poll(() => reads).toBeGreaterThan(before);
  await expect(warning).toHaveCount(0);
  await control.click();
  await expect(page.getByText("Ouvrir sans liste blanche ?")).toBeVisible();
  await page.getByRole("button", { name: "Annuler" }).click();
  expect(puts).toEqual([]);

  const after = reads;
  await whitelist.getByRole("button", { name: "Activer" }).click();
  await expect.poll(() => reads).toBeGreaterThan(after);
  await expect(warning).toBeVisible();
  await whitelist.getByPlaceholder("Nom du joueur").fill("Alex");
  await whitelist.getByRole("button", { name: "Ajouter" }).click();
  await expect(warning).toHaveCount(0);
  await control.click();
  await expect.poll(() => puts).toEqual([{ open: true }]);
});

test("a stale whitelist prompts for explicit consent after a refusal", async ({ page }) => {
  const { puts } = await mockBackend(page, { friends: [CLOSED] });
  let refused = false;
  await page.route(`**/api/v1/servers/${ID}/friends`, (route) => {
    if (!refused && route.request().method() === "PUT") {
      refused = true;
      puts.push(route.request().postDataJSON());
      return route.fulfill({
        status: 409, json: { error: { code: "whitelist_required", message: "x", details: [] } },
      });
    }
    if (refused && route.request().method() === "GET") {
      return route.fulfill({ json: { ...CLOSED, whitelist_enabled: false, whitelist_empty: null } });
    }
    return route.fallback();
  });
  await page.goto(`/servers/${ID}`);
  const control = card(page).getByRole("checkbox", { name: /Ouvrir sur Internet/ });
  await control.click();
  await expect(page.getByText("Ouvrir sans liste blanche ?")).toBeVisible();
  await expect(card(page).getByText("Réglage non enregistré")).toHaveCount(0);
  await page.getByRole("button", { name: "Annuler" }).click();
  await expect(control).not.toBeChecked();
  await expect(card(page).getByText(/Pour jouer entre amis/)).toBeVisible();
  expect(puts).toEqual([{ open: true }]);
  await control.click();
  await page.getByRole("button", { name: "Autoriser l’accès public" }).click();
  await expect.poll(() => puts).toEqual([{ open: true }, { open: true, allow_public: true }]);
});

test("unrelated refusals do not offer public access or claim an unreadable list is empty", async ({ page }) => {
  await mockBackend(page, { friends: [{ ...CLOSED, whitelist_empty: null }] });
  await page.route(`**/api/v1/servers/${ID}/friends`, (route) => {
    if (route.request().method() !== "PUT") return route.fallback();
    return route.fulfill({
      status: 409, json: { error: { code: "unrelated", message: "Impossible", details: [] } },
    });
  });
  await page.goto(`/servers/${ID}`);
  await card(page).getByRole("checkbox", { name: /Ouvrir sur Internet/ }).click();
  await expect(card(page).getByText("Réglage non enregistré")).toBeVisible();
  await expect(page.getByText("Ouvrir sans liste blanche ?")).toHaveCount(0);
  await expect(card(page).getByText(/La liste blanche est vide/)).toHaveCount(0);
});

test("a hidden public address remains copyable without changing access", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  const address = "203.0.113.42";
  const { puts } = await mockBackend(page, { friends: [{ ...OPEN, address }] });
  await page.goto("/settings?section=privacy");
  await page.getByRole("switch", { name: "Masquer l’adresse publique" }).click();
  await page.goto("/servers/" + ID);
  await expect(card(page).getByText("Adresse masquée")).toBeVisible();
  await expect(card(page)).not.toContainText(address);
  await card(page).getByRole("button", { name: "Copier" }).click();
  await expect(card(page).getByText("Copié")).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(address);
  expect(puts).toEqual([]);
});
