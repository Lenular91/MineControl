import { expect, test, type Page } from "@playwright/test";

// The backend is mocked with a small state machine: no Java process is started.
const ID = "e".repeat(32);

const PROCESS = {
  pid: 4242,
  started_at: "2026-12-04T18:05:00Z",
  ready_at: null as string | null,
  stop_requested_at: null as string | null,
  can_force_stop: false,
  graceful_stop_available: true,
};

type Server = Record<string, unknown> & { status: string; process: typeof PROCESS | null };

function server(overrides: Partial<Server> = {}): Server {
  return {
    id: ID,
    name: "Aventure",
    software: "vanilla",
    minecraft_version: "26.3",
    software_build: null,
    loader_version: null,
    java_major: 25,
    memory_min_mb: 1024,
    memory_max_mb: 2048,
    port: 25570,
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
    ...overrides,
  };
}

interface Backend {
  current: Server | null;
  requests: string[];
}

async function mockBackend(page: Page, initial: Server, errors: Record<string, unknown> = {}): Promise<Backend> {
  const backend: Backend = { current: initial, requests: [] };
  const set = (changes: Partial<Server>) => {
    if (!backend.current) return;
    backend.current = { ...backend.current, ...changes };
    backend.current.running = backend.current.status !== "stopped";
  };
  await page.route("**/api/v1/servers", (route) => {
    const items = backend.current ? [backend.current] : [];
    return route.fulfill({
      json: { items, total: items.length, running: items.filter((item) => item.running).length },
    });
  });
  await page.route(`**/api/v1/servers/${ID}**`, async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const action = url.pathname.split("/").pop() ?? "";
    backend.requests.push(`${request.method()} ${action}${url.search}`);
    const error = errors[action];
    if (error) return route.fulfill({ status: 422, json: error });
    if (request.method() === "DELETE") {
      backend.current = null;
      return route.fulfill({ status: 204 });
    }
    switch (action) {
      case "start":
        set({ status: "starting", process: { ...PROCESS } });
        await route.fulfill({ json: backend.current });
        set({ status: "running", process: { ...PROCESS, ready_at: "2026-12-04T18:05:09Z" } });
        return;
      case "stop":
        set({ status: "stopping", process: { ...PROCESS, stop_requested_at: "2026-12-04T18:10:00Z" } });
        await route.fulfill({ json: backend.current });
        set({ status: "stopped", process: null });
        return;
      case "restart":
        set({ status: "stopping" });
        await route.fulfill({ json: backend.current });
        set({ status: "running", process: { ...PROCESS, pid: 5151, ready_at: "2026-12-04T18:12:00Z" } });
        return;
      case "force-stop":
        set({ status: "stopped", process: null });
        return route.fulfill({ json: backend.current });
      case "eula":
        set({ eula_accepted_at: "2026-12-04T18:30:00Z" });
        return route.fulfill({ json: backend.current });
      case "install":
        return route.fulfill({
          json: {
            server_id: ID,
            phase: "downloading",
            downloaded_bytes: 20 * 2 ** 20,
            total_bytes: 40 * 2 ** 20,
            error_code: null,
            error_message: null,
            started_at: "2026-12-04T18:00:00Z",
          },
        });
      default:
        return route.fulfill({ json: backend.current });
    }
  });
  return backend;
}

function card(page: Page) {
  return page.getByRole("article", { name: "Serveur Aventure" });
}

test("starts, restarts and stops a server", async ({ page }) => {
  const backend = await mockBackend(page, server());
  await page.goto("/servers");
  await expect(card(page)).toContainText("Arrêté");
  await expect(page.getByText("Fermer MineControl arrête les serveurs")).toHaveCount(0);

  await card(page).getByRole("button", { name: "Démarrer" }).click();
  await expect(card(page)).toContainText("En cours d'exécution");
  await expect(card(page)).toContainText("PID 4242");
  await expect(page.getByText("Fermer MineControl arrête les serveurs")).toBeVisible();

  await card(page).getByRole("button", { name: "Redémarrer" }).click();
  await expect(card(page)).toContainText("PID 5151");

  await card(page).getByRole("button", { name: "Arrêter" }).click();
  await expect(card(page).getByRole("button", { name: "Démarrer" })).toBeVisible();
  expect(backend.requests).toEqual(["POST start", "POST restart", "POST stop"]);
});

test("the EULA is accepted explicitly before the first start", async ({ page }) => {
  const backend = await mockBackend(page, server({ eula_accepted_at: null }));
  await page.goto("/servers");
  await expect(card(page).getByRole("button", { name: "Démarrer" })).toBeDisabled();

  await card(page).getByRole("button", { name: "Accepter l'EULA" }).click();
  const panel = card(page).getByRole("group", { name: "Accepter l'EULA" });
  await expect(panel.getByRole("link", { name: /EULA/ })).toHaveAttribute("href", "https://aka.ms/MinecraftEULA");
  const save = panel.getByRole("button", { name: "Enregistrer l'acceptation" });
  await expect(save).toBeDisabled();
  await panel.getByRole("checkbox").check();
  await save.click();

  await expect(card(page).getByRole("button", { name: "Démarrer" })).toBeEnabled();
  expect(backend.requests).toEqual(["POST eula"]);
});

test("a forced stop is confirmed by typing the name", async ({ page }) => {
  const backend = await mockBackend(
    page,
    server({
      status: "stopping",
      process: { ...PROCESS, stop_requested_at: "2026-12-04T18:10:00Z", can_force_stop: true },
    }),
  );
  await page.goto("/servers");

  await card(page).getByRole("button", { name: "Forcer l'arrêt" }).click();
  const panel = page.getByRole("alertdialog", { name: "Confirmer l'arrêt forcé" });
  await expect(panel).toContainText("peut être perdue");
  const confirm = panel.getByRole("button", { name: "Forcer l'arrêt" });
  await expect(confirm).toBeDisabled();
  await panel.getByLabel("Tapez « Aventure » pour confirmer").fill("aventure");
  await confirm.click();

  await expect(card(page)).toContainText("Arrêté");
  expect(backend.requests).toEqual(["POST force-stop?confirm=aventure"]);
});

test("orphans are explained, and stopped the only way they can be", async ({ page }) => {
  await mockBackend(
    page,
    server({ status: "orphaned", process: { ...PROCESS, graceful_stop_available: false, can_force_stop: true } }),
  );
  await page.goto("/servers");

  await expect(card(page)).toContainText("Orphelin");
  await expect(card(page)).toContainText("seul un arrêt forcé est possible");
  await expect(card(page).getByRole("button", { name: "Arrêter" })).toHaveCount(0);
  await expect(card(page).getByRole("button", { name: "Forcer l'arrêt" })).toBeVisible();
});

test("an orphan with the management protocol is stopped normally", async ({ page }) => {
  const backend = await mockBackend(page, server({ status: "orphaned", process: { ...PROCESS } }));
  await page.goto("/servers");

  await expect(card(page).getByRole("button", { name: "Forcer l'arrêt" })).toHaveCount(0);
  await card(page).getByRole("button", { name: "Arrêter" }).click();
  await expect(card(page).getByRole("button", { name: "Démarrer" })).toBeVisible();
  expect(backend.requests).toEqual(["POST stop"]);
});

test("deleting a server is confirmed by typing its name", async ({ page }) => {
  const backend = await mockBackend(page, server());
  await page.goto("/servers");

  await card(page).getByRole("button", { name: "Ajouter aux favoris" }).click();
  await card(page).getByRole("button", { name: "Autres actions" }).click();
  await page.getByRole("menuitem", { name: "Supprimer" }).click();
  const panel = page.getByRole("alertdialog", { name: "Confirmer la suppression" });
  await expect(panel).toContainText("monde compris");
  await panel.getByLabel("Tapez « Aventure » pour confirmer").fill("Autre");
  await expect(panel.getByRole("button", { name: "Supprimer définitivement" })).toBeDisabled();
  await panel.getByRole("button", { name: "Annuler" }).click();
  await expect(panel).toHaveCount(0);

  await card(page).getByRole("button", { name: "Autres actions" }).click();
  await page.getByRole("menuitem", { name: "Supprimer" }).click();
  await panel.getByLabel("Tapez « Aventure » pour confirmer").fill("Aventure");
  await panel.getByRole("button", { name: "Supprimer définitivement" }).click();

  await expect(page.getByRole("heading", { name: "Aucun serveur" })).toBeVisible();
  expect(backend.requests).toEqual(["DELETE " + ID + "?confirm=Aventure"]);
  expect(await page.evaluate((id) => localStorage.getItem("minecontrol.library.v1." + id), ID)).toBeNull();
});

test("a confirmation is a dialog: focus in the field, Escape cancels, an error stays inside", async ({ page }) => {
  const backend = await mockBackend(page, server(), {
    [ID]: { error: { code: "server_running", message: "Running.", details: [] } },
  });
  await page.goto("/servers");

  await card(page).getByRole("button", { name: "Autres actions" }).click();
  await page.getByRole("menuitem", { name: "Supprimer" }).click();
  const dialog = page.getByRole("alertdialog", { name: "Confirmer la suppression" });
  const field = dialog.getByLabel("Tapez « Aventure » pour confirmer");
  await expect(field).toBeFocused();
  await page.mouse.click(5, 5); // beside the dialog: nothing destroyed, nothing closed
  await expect(dialog).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
  await expect(card(page).getByRole("button", { name: "Autres actions" })).toBeFocused(); // back where it was

  await card(page).getByRole("button", { name: "Autres actions" }).click();
  await page.getByRole("menuitem", { name: "Supprimer" }).click();
  await field.fill("Aventure");
  await field.press("Enter");
  await expect(dialog.getByRole("alert")).toContainText("Suppression impossible");
  await expect(dialog).toBeVisible();
  expect(backend.requests).toEqual(["DELETE " + ID + "?confirm=Aventure"]);
});

test("a refused start is explained in French", async ({ page }) => {
  await mockBackend(page, server(), {
    start: { error: { code: "java_not_installed", message: "Java 25 is not installed.", details: [] } },
  });
  await page.goto("/servers");

  await card(page).getByRole("button", { name: "Démarrer" }).click();

  await expect(card(page).getByRole("alert")).toContainText("Le Java de ce serveur n'est pas installé");
});

test("installing servers show their progress and no action", async ({ page }) => {
  await mockBackend(page, server({ install_state: "installing" }));
  await page.goto("/servers");
  await expect(card(page).getByRole("progressbar")).toBeVisible();
  await expect(card(page).getByRole("button")).toHaveCount(0);
});

test("a failed installation offers a reinstall", async ({ page }) => {
  const backend = await mockBackend(page, server({ install_state: "failed" }));
  await page.goto("/servers");

  await expect(card(page)).toContainText("Échec d'installation");
  await card(page).getByRole("button", { name: "Réinstaller" }).click();
  await expect.poll(() => backend.requests).toContain("POST install");
});

test("the firewall is explained, with commands to copy", async ({ page }) => {
  await mockBackend(page, server());
  await page.goto("/servers");

  await page.getByText("Jouer depuis un autre appareil").click();
  await expect(page.getByText(/netsh advfirewall firewall add rule name="MineControl - Aventure"/)).toContainText(
    "localport=25570 profile=private",
  );
});
