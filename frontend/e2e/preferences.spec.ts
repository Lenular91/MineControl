import { expect, test, type Page } from "@playwright/test";

// The page keeps polling: a relayed answer may still be on its way when a test ends.
test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: "ignoreErrors" });
});

const key = "minecontrol.appearance.v2";
const nav = (page: Page) => page.getByRole("navigation", { name: "Navigation principale" });

test("the palette applies instantly, persists across reloads and synchronizes tabs", async ({ page, context }) => {
  await page.goto("/");
  await nav(page).getByRole("link", { name: "Paramètres" }).click();
  const other = await context.newPage();
  await other.goto("/servers");
  await expect(page.getByRole("heading", { name: "Paramètres" })).toBeVisible();
  await page.getByText("Boréal", { exact: true }).click();
  await expect(other.locator("html")).toHaveAttribute("data-accent", "mint");
  await page.getByTitle("Corail", { exact: true }).click();
  await page.getByText("Obsidienne", { exact: true }).click();
  await expect(other.locator("html")).toHaveAttribute("data-accent", "coral");
  await expect(other.locator("body")).toHaveCSS("background-color", "oklch(0 0 0)");
  await page.reload();
  await expect(page.getByRole("radio", { name: "Obsidienne" })).toBeChecked();
  await expect(page.getByRole("radio", { name: "Corail" })).toBeChecked();
  await page.getByTitle("Selon le thème").click();
  await expect(page.locator("html")).toHaveAttribute("data-accent", "silver");
  await page.getByRole("radio", { name: "Obsidienne" }).focus();
  await page.keyboard.press("ArrowLeft");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "aurora");
  await expect(page.locator("html")).toHaveAttribute("data-accent", "mint");
});

test("the sidebar logo is rendered in each of the eight accent colors", async ({ page }) => {
  await page.goto("/settings");
  const logo = page.locator('aside [data-logo="minecontrol"]');
  const renders = new Set<string>();
  for (const name of ["Violet", "Bleu", "Cyan", "Menthe", "Ambre", "Corail", "Rose", "Argent"]) {
    await page.getByTitle(name, { exact: true }).click();
    await expect(page.getByRole("radio", { name, exact: true })).toBeChecked();
    renders.add((await logo.screenshot({ animations: "disabled" })).toString("base64"));
  }
  expect(renders.size).toBe(8);
});

test("density, navigation and reset affect this app only and require confirmation to reset", async ({ page }) => {
  await page.goto("/settings");
  await page.evaluate(() => { localStorage.setItem("other", "kept"); });
  await page.getByText("Compacte", { exact: true }).click();
  await page.getByText("110 %").click();
  await page.getByText("Arrondis").click();
  await page.getByRole("switch", { name: "Menu réduit" }).click();
  await page.getByRole("switch", { name: "Pleine largeur" }).click();
  await page.getByRole("switch", { name: "Réduire les animations" }).click();
  await page.reload();
  await expect(page.getByRole("button", { name: "Développer le menu" })).toBeVisible();
  await expect(nav(page).getByRole("link", { name: "Serveurs" })).toHaveAttribute("title", "Serveurs");
  await expect(page.locator("html")).toHaveAttribute("data-density", "compact");
  await expect(page.locator("html")).toHaveAttribute("data-corners", "round");
  await expect(page.locator("html")).toHaveCSS("font-size", "17.6px");
  await expect(page.locator("main")).toHaveCSS("max-width", "none");
  const duration = await page.getByRole("button", { name: "Réinitialiser" })
    .evaluate((button) => parseFloat(getComputedStyle(button).transitionDuration));
  expect(duration).toBeLessThan(0.001);
  await page.getByRole("button", { name: "Réinitialiser" }).click();
  await page.getByRole("button", { name: "Annuler" }).click();
  await expect(page.getByRole("switch", { name: "Menu réduit" })).toBeChecked();
  await page.getByRole("button", { name: "Réinitialiser" }).click();
  await page.getByRole("alertdialog").getByRole("button", { name: "Réinitialiser" }).click();
  await expect(page.getByRole("switch", { name: "Menu réduit" })).not.toBeChecked();
  await expect(page.locator("html")).toHaveCSS("font-size", "16px");
  expect(await page.evaluate(() => localStorage.getItem("other"))).toBe("kept");
});

test("layout choices keep recovery alerts and never render the hidden storage path", async ({ page }) => {
  await page.route("**/api/v1/health", async route => {
    const response = await route.fetch();
    const data = await response.json() as Record<string, unknown>;
    await route.fulfill({ response, json: { ...data, recovery_folders: 2, source_profile: true } });
  });
  await page.route("**/api/v1/system", async route => {
    const response = await route.fetch();
    const data = await response.json() as {data_disk: Record<string, unknown>};
    await route.fulfill({ response, json: { ...data, data_disk: { ...data.data_disk, path: "private-folder" } } });
  });
  await page.goto("/");
  await expect(page.getByTitle("private-folder")).toBeVisible();
  await page.getByRole("link", { name: "Personnaliser le tableau de bord" }).click();
  await page.getByText("Machine", { exact: true }).click();
  for (const name of ["Événements récents", "Machine hôte", "Bannière illustrée", "Graphique du processeur et de la mémoire"]) {
    await page.getByRole("switch", { name }).click();
  }
  await page.getByRole("tab", { name: "Confidentialité" }).click();
  await page.getByRole("switch", { name: "Masquer le chemin de stockage" }).click();
  await nav(page).getByRole("link", { name: "Tableau de bord" }).click();
  await expect(page.getByText("Profil de test")).toBeVisible();
  await expect(page.getByText(/Récupération manuelle à vérifier/)).toBeVisible();
  await expect(page.getByText("Stockage des données")).toBeVisible();
  await expect(page.getByText("Aucun serveur configuré")).toBeVisible();
  await expect(page.locator("main [data-slot=card]").first()).toContainText("Processeur");
  await expect(page.getByTitle("private-folder")).toHaveCount(0);
  await expect(page.locator("main")).not.toContainText("private-folder");
  await expect(page.locator('main img[src^="/themes/"]')).toHaveCount(0);
  await expect(page.getByText(/Événements récents|Machine hôte|Utilisation CPU/)).toHaveCount(0);
  // The dashboard keeps polling: a request still in a handler must not fail the test once it ends.
  await page.unrouteAll({ behavior: "ignoreErrors" });
});

test("blocked or malformed local storage cannot stop the app", async ({ page }) => {
  await page.goto("/settings");
  await page.evaluate((k) => { localStorage.setItem(k, "{"); }, key);
  await page.reload();
  await expect(page.getByRole("radio", { name: "Hanami" })).toBeChecked();
  await page.evaluate((k) => { localStorage.setItem(k, JSON.stringify({ scale: -1, theme: "../bad", wrap: false, hideAddress: "false" })); }, key);
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "sakura");
  await expect(page.locator("html")).toHaveCSS("font-size", "16px");
  await page.addInitScript(() => {
    Object.defineProperty(window, "localStorage", { get() { throw new DOMException("blocked"); } });
  });
  await page.reload();
  await page.getByText("Boréal", { exact: true }).click();
  await expect(page.getByText(/Stockage indisponible/)).toBeVisible();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "aurora");
  await nav(page).getByRole("link", { name: "Serveurs" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "aurora");
});

test("the mobile menu stays labelled and settings fit even at the largest scale", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 740 });
  await page.goto("/");
  await page.getByRole("button", { name: "Ouvrir le menu" }).click();
  await nav(page).getByRole("link", { name: "Paramètres" }).click();
  await page.getByText("120 %").click();
  for (const width of [768, 1024, 320]) {
    await page.setViewportSize({ width, height: 740 });
    const accent = page.getByRole("radiogroup", { name: "Couleur d’accent" });
    expect(await accent.evaluate((el) => el.getBoundingClientRect().right)).toBeLessThanOrEqual(width);
  }
  await page.getByRole("switch", { name: "Menu réduit" }).click();
  for (const name of ["Apparence", "Tableau de bord", "Console", "Confidentialité"]) {
    await page.getByRole("tab", { name }).click();
    await expect(page.getByRole("tab", { name })).toHaveAttribute("aria-selected", "true");
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  }
  await page.getByRole("button", { name: "Ouvrir le menu" }).click();
  await expect(nav(page).getByText("Paramètres")).toBeVisible();
});
