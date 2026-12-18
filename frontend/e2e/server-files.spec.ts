import { expect, test, type Page, type Route } from "@playwright/test";

// The backend is mocked: a small server folder held in memory.
const ID = "a".repeat(32);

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

const MODIFIED = "2026-12-05T09:00:00Z";

interface Node {
  kind: "directory" | "file" | "link";
  content?: string;
  size?: number;
}

type Tree = Map<string, Node>;

function fresh(): Tree {
  return new Map<string, Node>([
    ["config", { kind: "directory" }],
    ["config/paper-global.yml", { kind: "file", content: "a: 1\nb: 2\n" }],
    ["world", { kind: "directory" }],
    ["world/level.dat", { kind: "file", size: 2048 }],
    ["eula.txt", { kind: "file", content: "eula=true\n" }],
    ["server.jar", { kind: "file", size: 50 * 2 ** 20 }],
    ["server.properties", { kind: "file", content: "pvp=true\n" }],
    ["notes.txt", { kind: "file", content: "Bonjour\n" }],
    ["junction", { kind: "link" }],
  ]);
}

const TEXT = /\.(txt|yml|properties|json)$/;

function parent(path: string): string {
  const index = path.lastIndexOf("/");
  return index < 0 ? "" : path.slice(0, index);
}

function listing(tree: Tree, folder: string) {
  const entries = [...tree.entries()]
    .filter(([path]) => parent(path) === folder)
    .map(([path, node]) => ({
      name: path.split("/").pop() ?? path,
      path,
      kind: node.kind,
      size: node.kind === "file" ? (node.size ?? (node.content ?? "").length) : null,
      modified: node.kind === "link" ? null : MODIFIED,
      text: node.kind === "file" && TEXT.test(path),
    }))
    .sort((a, b) => Number(a.kind !== "directory") - Number(b.kind !== "directory") || a.name.localeCompare(b.name));
  return { server_id: ID, path: folder, entries, truncated: false };
}

function content(path: string, node: Node, version = "v1") {
  return {
    server_id: ID,
    path,
    content: node.content ?? "",
    size: (node.content ?? "").length,
    modified: MODIFIED,
    encoding: "utf-8",
    crlf: false,
    version,
  };
}

interface Call {
  method: string;
  url: string;
  body: unknown;
}

function error(route: Route, status: number, code: string) {
  return route.fulfill({ status, json: { error: { code, message: code, details: [] } } });
}

async function mockBackend(page: Page, tree: Tree, server: Record<string, unknown> = SERVER) {
  const calls: Call[] = [];
  const versions = new Map<string, number>();
  const failure = { status: 503, json: { error: { code: "x", message: "x", details: [] } } };
  await page.route("**/api/v1/servers", (route) =>
    route.fulfill({ json: { items: [server], total: 1, running: server.running ? 1 : 0 } }),
  );
  for (const part of ["metrics", "players", "backups", "properties"]) {
    await page.route(`**/api/v1/servers/${ID}/${part}`, (route) => route.fulfill(failure));
  }
  await page.route(`**/api/v1/servers/${ID}/diagnostics`, (route) =>
    route.fulfill({ json: { run: null, source: "none", findings: [], crash_report: null, crash_description: null } }),
  );
  await page.route(`**/api/v1/servers/${ID}/console/commands`, (route) => route.fulfill({ json: { items: [] } }));
  await page.routeWebSocket(/\/ws\/servers\/[^/]+\/console/, (ws) => {
    ws.send(JSON.stringify({ type: "snapshot", run: 1, live: true, source: "memory", after: 0, lines: [] }));
  });
  await page.route(`**/api/v1/servers/${ID}/files**`, async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const method = request.method();
    const params = url.searchParams;
    const action = url.pathname.split("/files")[1] ?? "";
    if (method !== "GET") {
      const body = action === "/upload" ? null : (request.postDataJSON() as unknown);
      calls.push({ method, url: `${action}?${params.toString()}`, body });
    }
    const version = (path: string) => `v${String(versions.get(path) ?? 1)}`;
    if (method === "GET" && action === "") return route.fulfill({ json: listing(tree, params.get("path") ?? "") });
    if (method === "GET" && action === "/content") {
      const path = params.get("path") ?? "";
      const node = tree.get(path);
      return node ? route.fulfill({ json: content(path, node, version(path)) }) : error(route, 404, "file_not_found");
    }
    if (method === "PUT") {
      const body = request.postDataJSON() as { path: string; content: string; base_version: string | null };
      if (body.base_version !== null && body.base_version !== version(body.path)) return error(route, 409, "file_changed");
      if (body.base_version === null && tree.has(body.path)) return error(route, 409, "file_exists");
      if (server.status !== "stopped" && body.path.startsWith("world/")) return error(route, 409, "world_in_use");
      versions.set(body.path, (versions.get(body.path) ?? 1) + 1);
      tree.set(body.path, { kind: "file", content: body.content });
      return route.fulfill({ json: content(body.path, { kind: "file", content: body.content }, version(body.path)) });
    }
    if (action === "/folders") {
      const body = request.postDataJSON() as { path: string };
      tree.set(body.path, { kind: "directory" });
      return route.fulfill({ status: 201, json: listing(tree, parent(body.path)) });
    }
    if (action === "/rename") {
      const body = request.postDataJSON() as { path: string; new_name: string };
      const node = tree.get(body.path);
      if (node) {
        tree.delete(body.path);
        tree.set(`${parent(body.path) ? `${parent(body.path)}/` : ""}${body.new_name}`, node);
      }
      return route.fulfill({ json: listing(tree, parent(body.path)) });
    }
    if (method === "DELETE") {
      const path = params.get("path") ?? "";
      for (const key of [...tree.keys()]) if (key === path || key.startsWith(`${path}/`)) tree.delete(key);
      return route.fulfill({ json: listing(tree, parent(path)) });
    }
    // upload
    const folder = params.get("folder") ?? "";
    const target = `${folder ? `${folder}/` : ""}${params.get("name") ?? ""}`;
    if (tree.has(target) && params.get("overwrite") !== "true") return error(route, 409, "file_exists");
    tree.set(target, { kind: "file", size: request.postDataBuffer()?.length ?? 0 });
    return route.fulfill({ status: 201, json: listing(tree, folder) });
  });
  return calls;
}

async function open(page: Page, tree = fresh(), server: Record<string, unknown> = SERVER) {
  const calls = await mockBackend(page, tree, server);
  await page.goto(`/servers/${ID}?onglet=fichiers`);
  const files = page.getByRole("list", { name: "Fichiers" });
  await expect(files).toBeVisible();
  return { calls, files };
}

test("lists the server folder, folders first, and browses into a folder", async ({ page }) => {
  const { files } = await open(page);

  await expect(files.getByRole("listitem")).toHaveCount(7);
  await expect(files.getByRole("listitem").first()).toContainText("config");
  await expect(files.getByRole("button", { name: "Renommer server.jar" })).toBeDisabled();
  await expect(files.getByRole("button", { name: "Supprimer eula.txt" })).toBeDisabled();
  await expect(files.getByRole("button", { name: "Supprimer junction" })).toBeDisabled();
  await expect(files.getByRole("link", { name: "Télécharger server.jar" })).toHaveAttribute(
    "href",
    `/api/v1/servers/${ID}/files/download?path=server.jar`,
  );
  await expect(files).toContainText("50,0 Mo");

  await files.getByRole("button", { name: "world", exact: true }).click();
  await expect(files.getByRole("listitem")).toHaveCount(1);
  await expect(page.getByRole("navigation", { name: "Emplacement" })).toContainText("Serveurworld");
  await page.getByRole("navigation", { name: "Emplacement" }).getByRole("button", { name: "Serveur" }).click();
  await expect(files.getByRole("listitem")).toHaveCount(7);
});

test("a text file is edited and saved over the version read", async ({ page }) => {
  const { calls, files } = await open(page);

  await files.getByRole("button", { name: "notes.txt", exact: true }).click();
  const editor = page.getByRole("form", { name: "Modifier notes.txt" });
  const text = editor.getByLabel("Contenu de notes.txt");
  await expect(text).toHaveValue("Bonjour\n");
  await expect(editor.getByRole("button", { name: "Enregistrer", exact: true })).toBeDisabled();
  await text.fill("Bonjour à tous\n");
  await editor.getByRole("button", { name: "Enregistrer", exact: true }).click();

  await expect(page.getByText("Fichier enregistré.")).toBeVisible();
  expect(calls).toEqual([
    { method: "PUT", url: "/content?", body: { path: "notes.txt", content: "Bonjour à tous\n", base_version: "v1" } },
  ]);
  await expect(text).toHaveValue("Bonjour à tous\n");
});

test("a file changed meanwhile is not overwritten, and can be reloaded", async ({ page }) => {
  const tree = fresh();
  const { files } = await open(page, tree);
  await files.getByRole("button", { name: "notes.txt", exact: true }).click();
  const text = page.getByLabel("Contenu de notes.txt");
  await expect(text).toHaveValue("Bonjour\n");

  await page.route(`**/api/v1/servers/${ID}/files/content`, (route) =>
    route.request().method() === "PUT" ? error(route, 409, "file_changed") : route.fallback(),
  );
  await text.fill("Mine\n");
  await page.getByRole("button", { name: "Enregistrer", exact: true }).click();
  const editorPanel = page.getByRole("region", { name: "Éditeur" });
  await expect(editorPanel.getByRole("alert")).toContainText("Le fichier a changé depuis son ouverture");

  tree.set("notes.txt", { kind: "file", content: "Changé ailleurs\n" });
  await page.getByRole("button", { name: /^Recharger/ }).click();
  await expect(text).toHaveValue("Changé ailleurs\n");
});

test("a folder and a file are created; the new file opens", async ({ page }) => {
  const { calls, files } = await open(page);

  await page.getByRole("button", { name: "Nouveau dossier" }).click();
  const folder = page.getByRole("form", { name: "Nom du nouveau dossier" });
  await folder.getByRole("textbox").fill("plug:ins");
  await folder.getByRole("button", { name: "Créer" }).click();
  await expect(folder.getByText('Pas de caractère < > : " / \\ | ? *.')).toBeVisible();
  await folder.getByRole("textbox").fill("plugins");
  await folder.getByRole("button", { name: "Créer" }).click();
  await expect(files.getByRole("button", { name: "plugins", exact: true })).toBeVisible();

  await page.getByRole("button", { name: "Nouveau fichier" }).click();
  const file = page.getByRole("form", { name: "Nom du nouveau fichier" });
  await file.getByRole("textbox").fill("ops-notes.txt");
  await file.getByRole("button", { name: "Créer" }).click();
  await expect(page.getByLabel("Contenu de ops-notes.txt")).toHaveValue("");

  expect(calls).toEqual([
    { method: "POST", url: "/folders?", body: { path: "plugins" } },
    { method: "PUT", url: "/content?", body: { path: "ops-notes.txt", content: "", base_version: null } },
  ]);
});

test("an entry is renamed", async ({ page }) => {
  const { calls, files } = await open(page);

  await files.getByRole("button", { name: "Renommer notes.txt" }).click();
  const panel = files.getByRole("group", { name: "Renommer notes.txt" });
  await panel.getByRole("textbox").fill("CON.txt");
  await expect(panel.getByText("Nom réservé par Windows.")).toBeVisible();
  await panel.getByRole("textbox").fill("lisez-moi.txt");
  await panel.getByRole("button", { name: "Renommer" }).click();

  await expect(files.getByRole("button", { name: "lisez-moi.txt", exact: true })).toBeVisible();
  expect(calls).toEqual([{ method: "POST", url: "/rename?", body: { path: "notes.txt", new_name: "lisez-moi.txt" } }]);
});

test("a file is deleted after a confirmation, a folder after typing its name", async ({ page }) => {
  const { calls, files } = await open(page);

  await files.getByRole("button", { name: "Supprimer notes.txt" }).click();
  await page.getByRole("alertdialog", { name: "Confirmer la suppression de notes.txt" }).getByRole("button", { name: "Supprimer" }).click();
  await expect(files.getByRole("button", { name: "notes.txt", exact: true })).toHaveCount(0);

  await files.getByRole("button", { name: "Supprimer config" }).click();
  const confirm = page.getByRole("alertdialog", { name: "Confirmer la suppression de config" });
  await expect(confirm).toContainText("et tout son contenu");
  await expect(confirm.getByRole("button", { name: "Supprimer le dossier" })).toBeDisabled();
  await confirm.getByLabel("Tapez « config » pour confirmer").fill("config");
  await confirm.getByRole("button", { name: "Supprimer le dossier" }).click();
  await expect(files.getByRole("button", { name: "config", exact: true })).toHaveCount(0);

  expect(calls).toEqual([
    { method: "DELETE", url: "?path=notes.txt&confirm=notes.txt", body: null },
    { method: "DELETE", url: "?path=config&confirm=config", body: null },
  ]);
});

test("a file is sent, and replacing an existing one is asked first", async ({ page }) => {
  const { calls, files } = await open(page);
  const input = page.getByLabel("Fichier à envoyer");

  await input.setInputFiles({ name: "Plugin.jar", mimeType: "application/java-archive", buffer: Buffer.from("PK jar") });
  await expect(files.getByText("Plugin.jar")).toBeVisible();

  await input.setInputFiles({ name: "Plugin.jar", mimeType: "application/java-archive", buffer: Buffer.from("PK v2") });
  const prompt = page.getByRole("alertdialog", { name: "Remplacer le fichier" });
  await expect(prompt).toContainText("« Plugin.jar » existe déjà");
  await prompt.getByRole("button", { name: "Remplacer" }).click();
  await expect(prompt).toHaveCount(0);

  expect(calls.map((call) => call.url)).toEqual([
    "/upload?folder=&name=Plugin.jar&overwrite=false",
    "/upload?folder=&name=Plugin.jar&overwrite=false",
    "/upload?folder=&name=Plugin.jar&overwrite=true",
  ]);
});

test("a running server's worlds are read only, explained in French", async ({ page }) => {
  const { files } = await open(page, fresh(), RUNNING);

  await expect(page.getByText("ses mondes sont en lecture seule")).toBeVisible();
  await files.getByRole("button", { name: "world", exact: true }).click();
  await page.getByRole("button", { name: "Nouveau fichier" }).click();
  const file = page.getByRole("form", { name: "Nom du nouveau fichier" });
  await file.getByRole("textbox").fill("notes.txt");
  await file.getByRole("button", { name: "Créer" }).click();
  const panel = page.getByRole("tabpanel", { name: "Fichiers" });
  await expect(panel.getByRole("alert")).toHaveText("Le serveur est en marche et écrit ses mondes : arrêtez-le d'abord.");
});

test("a file that cannot be opened shows why", async ({ page }) => {
  const { files } = await open(page);
  await page.route(`**/api/v1/servers/${ID}/files/content**`, (route) => error(route, 422, "file_too_large"));

  await files.getByRole("button", { name: "notes.txt", exact: true }).click();

  await expect(page.getByRole("region", { name: "Éditeur" })).toContainText("Fichier trop gros");
});
