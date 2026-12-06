import { expect, test, type Page, type Route } from "@playwright/test";

// Adoptium and the machine's Java are mocked: tests never install anything.
const RUNTIME = {
  id: "temurin-jdk-21.0.13.1_2-x64",
  major: 21,
  version: "21.0.13.1+2-LTS",
  architecture: "x64",
  path: "C:\\MineControl\\runtimes\\temurin-jdk-21.0.13.1_2-x64",
  installed_at: "2026-12-04T18:00:00Z",
};

function job(phase: string, overrides: Record<string, unknown> = {}) {
  return {
    id: "a".repeat(32),
    major: 17,
    phase,
    downloaded_bytes: 0,
    total_bytes: 0,
    runtime_id: null,
    error_code: null,
    error_message: null,
    created_at: "2026-12-04T18:00:00Z",
    ...overrides,
  };
}

function overview(overrides: Record<string, unknown> = {}) {
  return {
    runtimes: [RUNTIME],
    available: [
      { major: 17, version: "17.0.21.1+2", size: 47_000_000, installed: false },
      { major: 21, version: "21.0.13.1+2-LTS", size: 50_000_000, installed: true },
    ],
    adoptium_available: true,
    detected: [
      {
        path: "C:\\Program Files\\Java\\jre1.8.0_513",
        version: "1.8.0_513",
        major: 8,
        vendor: "Oracle Corporation",
        architecture: "amd64",
        sources: ["registry", "program_files"],
      },
    ],
    installs: [],
    ...overrides,
  };
}

async function mockOverview(page: Page, body: () => unknown) {
  await page.route("**/api/v1/java", (route) => route.fulfill({ json: body() }));
}

test("lists available, installed and detected Java", async ({ page }) => {
  await mockOverview(page, () => overview());
  await page.goto("/java");

  await expect(page.getByRole("heading", { name: "Java", exact: true })).toBeVisible();
  await expect(page.getByRole("region", { name: "Java 17" })).toContainText("Temurin 17.0.21.1+2");
  await expect(page.getByRole("region", { name: "Java 21" })).toContainText("Installé");
  await expect(page.getByRole("region", { name: "Java 21" }).getByRole("button")).toHaveCount(0);
  await expect(page.getByRole("list", { name: "Java installés par MineControl" })).toContainText(
    "21.0.13.1+2-LTS",
  );
  const detected = page.getByRole("list", { name: "Java détectés sur la machine" });
  await expect(detected).toContainText("Oracle Corporation");
  await expect(detected).toContainText("Registre Windows");
});

test("installs a version and follows its progress", async ({ page }) => {
  let installed = false;
  let polls = 0;
  await mockOverview(page, () =>
    installed
      ? overview({
          runtimes: [RUNTIME, { ...RUNTIME, id: "temurin-jdk-17", major: 17, version: "17.0.21.1+2" }],
          available: overview().available.map((java) => ({ ...java, installed: true })),
          installs: [job("done", { runtime_id: "temurin-jdk-17" })],
        })
      : overview({ installs: polls > 0 ? [job("downloading")] : [] }),
  );
  let body: unknown = null;
  await page.route("**/api/v1/java/installs", (route) => {
    body = route.request().postDataJSON();
    polls = 1;
    return route.fulfill({ status: 202, json: job("queued") });
  });
  await page.route("**/api/v1/java/installs/*", (route: Route) => {
    polls += 1;
    if (polls >= 3) installed = true;
    const current = installed
      ? job("done", { runtime_id: "temurin-jdk-17" })
      : job("downloading", { downloaded_bytes: 23_500_000, total_bytes: 47_000_000 });
    return route.fulfill({ json: current });
  });
  await page.goto("/java");

  const card = page.getByRole("region", { name: "Java 17" });
  const posted = page.waitForResponse((response) => response.request().method() === "POST");
  await card.getByRole("button", { name: "Installer" }).click();
  await posted;
  expect(body).toEqual({ major: 17 });
  await expect(card.getByRole("progressbar", { name: "Installation de Java 17" })).toBeVisible();
  await expect(card).toContainText("Téléchargement");
  await expect(card).toContainText("Installé");
  await expect(card.getByRole("progressbar")).toHaveCount(0);
});

test("shows why an installation failed", async ({ page }) => {
  await mockOverview(page, () =>
    overview({
      installs: [
        job("failed", { error_code: "checksum_mismatch", error_message: "The download is corrupted." }),
      ],
    }),
  );
  await page.goto("/java");

  await expect(page.getByRole("region", { name: "Java 17" }).getByRole("alert")).toContainText(
    "ne correspond pas à l'empreinte publiée",
  );
});

test("removing a runtime needs a confirmation", async ({ page }) => {
  let removed = false;
  await mockOverview(page, () => (removed ? overview({ runtimes: [] }) : overview()));
  let url = "";
  await page.route("**/api/v1/java/runtimes/**", (route) => {
    url = route.request().url();
    expect(route.request().method()).toBe("DELETE");
    removed = true;
    return route.fulfill({ status: 204 });
  });
  await page.goto("/java");

  const list = page.getByRole("list", { name: "Java installés par MineControl" });
  await list.getByRole("button", { name: "Supprimer" }).click();
  await page.getByRole("alertdialog").getByRole("button", { name: "Annuler" }).click();
  expect(removed).toBe(false);

  await list.getByRole("button", { name: "Supprimer" }).click();
  await page.getByRole("button", { name: "Confirmer la suppression" }).click();
  await expect(page.getByRole("heading", { name: "Aucun Java installé" })).toBeVisible();
  expect(url).toContain(`/api/v1/java/runtimes/${RUNTIME.id}?confirm=${RUNTIME.id}`);
});

test("removal errors are shown in French", async ({ page }) => {
  await mockOverview(page, () => overview());
  await page.route("**/api/v1/java/runtimes/**", (route) =>
    route.fulfill({
      status: 409,
      json: { error: { code: "runtime_in_use", message: "In use.", details: [] } },
    }),
  );
  await page.goto("/java");

  await page.getByRole("button", { name: "Supprimer" }).click();
  await page.getByRole("button", { name: "Confirmer la suppression" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "Suppression impossible" })).toContainText(
    "arrêtez d'abord les serveurs",
  );
});

test("Adoptium unreachable", async ({ page }) => {
  await mockOverview(page, () => overview({ available: [], adoptium_available: false }));
  await page.goto("/java");

  await expect(page.getByText("Adoptium injoignable")).toBeVisible();
  await expect(page.getByRole("list", { name: "Java installés par MineControl" })).toBeVisible();
});
