import { expect, test, type Page } from "@playwright/test";

import { onLinux } from "./linux";

// The page keeps polling: a relayed answer may still be on its way when a test ends.
test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: "ignoreErrors" });
});

// Tailscale and the remote session are mocked: tests never touch the network.
function status(overrides: Record<string, unknown> = {}, tailscale: Record<string, unknown> = {}) {
  return {
    password_set: false,
    enabled: false,
    url: null,
    tailscale: { state: "not_installed", dns_name: null, serving: false, ...tailscale },
    ...overrides,
  };
}

async function mockStatus(page: Page, body: () => unknown) {
  await page.route("**/api/v1/remote", (route) => route.fulfill({ json: body() }));
}

test("guided steps reflect Tailscale state", async ({ page }) => {
  let current = status();
  await mockStatus(page, () => current);
  await page.goto("/remote");

  await expect(page.getByRole("heading", { name: "Accès à distance", exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "Télécharger Tailscale" })).toHaveAttribute(
    "href",
    "https://tailscale.com/download",
  );
  await expect(page.getByRole("button", { name: "Activer l'accès à distance" })).toBeDisabled();

  current = status(
    { password_set: true, enabled: true, url: "https://pc.tail1234.ts.net/" },
    { state: "running", dns_name: "pc.tail1234.ts.net", serving: true },
  );
  await page.getByRole("button", { name: "Vérifier à nouveau" }).click();
  await expect(page.getByText("https://pc.tail1234.ts.net/")).toBeVisible();
  await expect(page.getByRole("button", { name: "Copier" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Couper l'accès" })).toBeVisible();
});

test("on Linux, the steps give the commands of Linux", async ({ page }) => {
  await onLinux(page);
  await mockStatus(page, () => status({}, { state: "stopped" }));
  await page.goto("/remote");

  await expect(page.getByText("sudo tailscale up")).toBeVisible();
  await expect(page.getByText("menu Démarrer")).toHaveCount(0);
});

test("password must be long enough and confirmed", async ({ page }) => {
  await mockStatus(page, () => status());
  let saved: unknown = null;
  await page.route("**/api/v1/remote/password", async (route) => {
    saved = route.request().postDataJSON();
    await route.fulfill({ status: 204 });
  });
  await page.goto("/remote");

  const save = page.getByRole("button", { name: "Enregistrer le mot de passe" });
  await page.getByLabel("Mot de passe", { exact: true }).fill("court");
  await expect(page.getByText("Au moins 10 caractères.", { exact: true })).toBeVisible();
  await page.getByLabel("Mot de passe", { exact: true }).fill("un long mot de passe");
  await page.getByLabel("Confirmer le mot de passe").fill("un autre mot de passe");
  await expect(save).toBeDisabled();
  await page.getByLabel("Confirmer le mot de passe").fill("un long mot de passe");
  await save.click();
  await expect.poll(() => saved).toEqual({ password: "un long mot de passe" });
});

test("HTTPS consent link is shown when Tailscale asks for it", async ({ page }) => {
  const ready = status({ password_set: true }, { state: "running", dns_name: "pc.tail1234.ts.net" });
  await mockStatus(page, () => ready);
  await page.route("**/api/v1/remote/enable", (route) =>
    route.fulfill({ json: { status: ready, consent_url: "https://login.tailscale.com/f/serve?node=abc" } }),
  );
  await page.goto("/remote");

  await page.getByRole("button", { name: "Activer l'accès à distance" }).click();
  await expect(page.getByRole("link", { name: "Autoriser HTTPS sur votre réseau Tailscale" })).toHaveAttribute(
    "href",
    "https://login.tailscale.com/f/serve?node=abc",
  );
});

test("remote request without session shows login", async ({ page }) => {
  let signedIn = false;
  await page.route("**/api/v1/remote/session", (route) =>
    route.fulfill({ json: { remote: true, authenticated: signedIn } }),
  );
  let body: unknown = null;
  await page.route("**/api/v1/remote/login", async (route) => {
    body = route.request().postDataJSON();
    signedIn = true;
    await route.fulfill({ status: 204 });
  });
  await page.goto("/");

  await expect(page.getByText("Accès à distance : entrez votre mot de passe.")).toBeVisible();
  await expect(page.getByRole("checkbox", { name: "Rester connecté (30 jours)" })).toBeChecked();
  await page.getByLabel("Mot de passe").fill("correct horse battery");
  await page.getByRole("button", { name: "Se connecter" }).click();

  await expect(page.getByRole("heading", { name: "Tableau de bord" })).toBeVisible();
  expect(body).toEqual({ password: "correct horse battery", remember: true });
});

test("lockout message shows the wait", async ({ page }) => {
  await page.route("**/api/v1/remote/session", (route) =>
    route.fulfill({ json: { remote: true, authenticated: false } }),
  );
  await page.route("**/api/v1/remote/login", (route) =>
    route.fulfill({
      status: 429,
      json: { error: { code: "remote_locked", message: "Trop d'essais incorrects. Réessayez dans 2 min.", details: [] } },
    }),
  );
  await page.goto("/");
  await page.getByLabel("Mot de passe").fill("nope nope nope");
  await page.getByRole("button", { name: "Se connecter" }).click();

  await expect(page.getByText("Réessayez dans 2 min.")).toBeVisible();
});

test("remote device sees settings read-only and can sign out", async ({ page }) => {
  await page.route("**/api/v1/remote/session", (route) =>
    route.fulfill({ json: { remote: true, authenticated: true } }),
  );
  await mockStatus(page, () =>
    status(
      { password_set: true, enabled: true, url: "https://pc.tail1234.ts.net/" },
      { state: "running", dns_name: "pc.tail1234.ts.net", serving: true },
    ),
  );
  await page.goto("/remote");

  await expect(page.getByText("ces réglages se changent depuis le PC")).toBeVisible();
  await expect(page.getByRole("button", { name: "Couper l'accès" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Changer le mot de passe" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Se déconnecter" })).toBeVisible();
});

test("login page fits a 375 px phone", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.route("**/api/v1/remote/session", (route) =>
    route.fulfill({ json: { remote: true, authenticated: false } }),
  );
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Se connecter" })).toBeVisible();

  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(0);
});
