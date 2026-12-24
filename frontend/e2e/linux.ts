import type { Page } from "@playwright/test";

/** The same system, seen as a Linux machine (ADR 0065). */
export async function onLinux(page: Page): Promise<void> {
  await page.route("**/api/v1/system", async (route) => {
    const response = await route.fetch();
    const system = (await response.json()) as { os: Record<string, unknown> };
    await route.fulfill({ response, json: { ...system, os: { ...system.os, name: "Linux" } } });
  });
}
