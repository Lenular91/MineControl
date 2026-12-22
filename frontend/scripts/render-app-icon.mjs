// Renders src/assets/favicon.svg (the MineControl logo, ADR 0057) to the 256 px PNG
// the tray and the Windows icon are made from. Run: npm run icon:app
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { chromium } from "@playwright/test";

const SIZE = 256;
const svgPath = fileURLToPath(new URL("../src/assets/favicon.svg", import.meta.url));
const outPath = fileURLToPath(new URL("../../backend/src/minecontrol/desktop/MineControl.png", import.meta.url));

const svg = await readFile(svgPath, "utf8");
const browser = await chromium.launch();
try {
  const page = await browser.newPage({ viewport: { width: SIZE, height: SIZE } });
  await page.setContent(
    `<html><body style="margin:0;background:transparent">` +
      `<img src="data:image/svg+xml;base64,${Buffer.from(svg).toString("base64")}" width="${SIZE}" height="${SIZE}" style="display:block">` +
      `</body></html>`,
  );
  await page.locator("img").evaluate((img) => img.decode());
  await page.screenshot({ path: outPath, omitBackground: true, clip: { x: 0, y: 0, width: SIZE, height: SIZE } });
} finally {
  await browser.close();
}
console.log(`Wrote ${outPath}`);
