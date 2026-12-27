import { expect, test, type Page } from "@playwright/test";

// The server's Discord channel (ADR 0075). The backend is mocked, with a small state.
const ID = "a".repeat(32);
const LINK = "https://discord.com/api/webhooks/123456789012345678/jeton-secret";

function server(minigames: boolean) {
  return {
    id: ID, name: "Hanami", software: "paper", minecraft_version: "26.1.2", software_build: 12, loader_version: null,
    java_major: 25, memory_min_mb: 1024, memory_max_mb: 4096, port: 25565, max_players: 20, gamemode: "adventure",
    difficulty: "peaceful", motd: "Hanami", jvm_profile: "optimized", install_state: "installed",
    eula_accepted_at: "2026-12-14T18:00:00Z", running: false, status: "stopped", process: null,
    created_at: "2026-12-14T17:00:00Z", updated_at: "2026-12-14T17:00:00Z",
    reliability: { restart_on_crash: false, daily_restart_time: null, start_with_app: false },
    open_to_friends: false, vanilla_optimized: false, minigames, fallen_kingdom: null,
    crash_restart: null, crash_restart_abandoned: false, scheduled_restart_at: null,
  };
}

const NONE = { connected: false, name: null as string | null, state: false, results: false, waiting_rounds: 0, problem: null as string | null };
const LINKED = { ...NONE, connected: true, name: "Hanami", state: true, results: true };

interface Mock {
  view: typeof NONE;
  sent: string[];
  refuse?: string;
}

async function open(page: Page, view: Partial<typeof NONE>, minigames = true): Promise<Mock> {
  const mock: Mock = { view: { ...NONE, ...view }, sent: [] };
  await page.route("**/api/v1/servers", (route) => route.fulfill({ json: { items: [server(minigames)], total: 1, running: 0 } }));
  await page.route(`**/api/v1/servers/${ID}/**`, (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname.split(`/servers/${ID}/`)[1] ?? "";
    if (!path.startsWith("discord")) {
      return route.fulfill({ status: 503, json: { error: { code: "x", message: "x", details: [] } } });
    }
    const method = request.method();
    if (method !== "GET") {
      mock.sent.push(`${method} ${path} ${request.postData() ?? ""}`.trim());
      if (mock.refuse) return route.fulfill({ status: 409, json: { error: { code: mock.refuse, message: "x", details: [] } } });
      if (method === "PUT") mock.view = { ...LINKED, results: minigames };
      if (method === "PATCH") mock.view = { ...mock.view, ...(request.postDataJSON() as Partial<typeof NONE>) };
      if (method === "DELETE") mock.view = NONE;
      if (method === "POST") mock.view = { ...mock.view, waiting_rounds: 0 };
    }
    return route.fulfill({ json: mock.view });
  });
  await page.routeWebSocket(/\/ws\/servers\/[^/]+\/console/, (ws) => {
    ws.send(JSON.stringify({ type: "snapshot", run: 1, live: true, source: "memory", after: 0, lines: [] }));
  });
  await page.goto(`/servers/${ID}`);
  return mock;
}

test("a channel is linked, and the link is not shown again", async ({ page }) => {
  const mock = await open(page, {});
  await page.getByRole("button", { name: "Relier un salon" }).click();
  await expect(page.getByRole("button", { name: "Relier le salon" })).toBeDisabled();
  const field = page.getByLabel("Lien du webhook");
  await expect(field).toHaveAttribute("type", "password");
  await field.fill(`  ${LINK} `);
  await page.getByRole("button", { name: "Relier le salon" }).click();
  await expect(page.getByText("Salon relié par le webhook Hanami.")).toBeVisible();
  await expect(page.getByLabel("État du serveur")).toBeChecked();
  await expect(page.getByLabel("Résultats de la soirée")).toBeChecked();
  await expect(field).toHaveCount(0);
  expect(mock.sent).toEqual([`PUT discord {"url":"${LINK}"}`]);
});

test("a wrong link says what to do", async ({ page }) => {
  const mock = await open(page, {});
  mock.refuse = "discord_webhook_gone";
  await page.getByRole("button", { name: "Relier un salon" }).click();
  await page.getByLabel("Lien du webhook").fill(LINK);
  await page.getByRole("button", { name: "Relier le salon" }).click();
  await expect(page.getByText("il a été supprimé, ou le lien est incomplet")).toBeVisible();
});

test("each message can be turned off", async ({ page }) => {
  const mock = await open(page, LINKED);
  await page.getByLabel("État du serveur").click();
  await expect(page.getByLabel("État du serveur")).not.toBeChecked();
  await expect(page.getByLabel("Résultats de la soirée")).toBeChecked();
  expect(mock.sent).toEqual(['PATCH discord {"state":false,"results":true}']);
});

test("the results are published at once", async ({ page }) => {
  const mock = await open(page, { ...LINKED, waiting_rounds: 3 });
  await page.getByRole("button", { name: "Publier les résultats" }).click();
  await expect(page.getByText("Résultats publiés sur Discord.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Publier les résultats" })).toBeDisabled();
  expect(mock.sent).toEqual(["POST discord/results"]);
});

test("a deleted webhook asks for another link", async ({ page }) => {
  await open(page, { ...LINKED, problem: "discord_webhook_gone" });
  await expect(page.getByText("Discord ne connaît plus ce webhook.")).toBeVisible();
  await expect(page.getByLabel("Lien du webhook")).toBeVisible();
});

test("a channel is unlinked after a confirmation", async ({ page }) => {
  const mock = await open(page, LINKED);
  await page.getByRole("button", { name: "Délier" }).click();
  await page.getByRole("alertdialog", { name: "Délier ce salon ?" }).getByRole("button", { name: "Délier" }).click();
  await expect(page.getByRole("button", { name: "Relier un salon" })).toBeVisible();
  expect(mock.sent).toEqual(["DELETE discord"]);
});

test("another server only shows its state", async ({ page }) => {
  await open(page, { ...LINKED, results: false }, false);
  await expect(page.getByLabel("État du serveur")).toBeVisible();
  await expect(page.getByLabel("Résultats de la soirée")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Publier les résultats" })).toHaveCount(0);
});
