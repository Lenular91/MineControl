// WCAG 2.x contrast of the theme's colors, computed from src/index.css.
//
// Each pair in contrast-pairs.json is a color used on a background (layers
// listed bottom first, "name/60" for an opacity), with its minimum: 4.5 for
// text, 3 for the outline of a control or the focus ring. Run after changing
// a color: npm run check:contrast. Exits 1 if a pair is below its minimum.
import fs from "node:fs";
const here = new URL(".", import.meta.url);
const css = fs.readFileSync(new URL("../src/index.css", here), "utf8");
const rules = new Map(
  [...css.matchAll(/(:root|(?::root)?\[data-(?:theme|accent)="[a-z]+"\])\s*\{([^}]+)\}/g)]
    .map(([, selector, body]) => [selector, body]),
);
const vars = {};
function readPalette(...selectors) {
  const aliases = new Map();
  for (const selector of selectors) {
    for (const [, name, value, alias] of rules.get(selector).matchAll(/--([\w-]+):\s*(?:oklch\(([^)]+)\)|var\(--([\w-]+)\))/g)) {
      if (alias) {
        aliases.set(name, alias);
        continue;
      }
      aliases.delete(name);
      const [l, c, h, , a] = value.replace("/", " / ").split(/\s+/).filter(Boolean);
      vars[name] = { l: +l, c: +c, h: +h, a: a ? parseFloat(a) / (a.endsWith("%") ? 100 : 1) : 1 };
    }
  }
  for (const [name, alias] of aliases) vars[name] = vars[alias];
}
function oklchToLinear({ l, c, h }) {
  const hr = (h * Math.PI) / 180, A = c * Math.cos(hr), B = c * Math.sin(hr);
  const l_ = (l + 0.3963377774 * A + 0.2158037573 * B) ** 3;
  const m_ = (l - 0.1055613458 * A - 0.0638541728 * B) ** 3;
  const s_ = (l - 0.0894841775 * A - 1.291485548 * B) ** 3;
  return [
    4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_,
    -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_,
    -0.0041960863 * l_ - 0.7034186147 * m_ + 1.707614701 * s_,
  ].map((v) => Math.min(1, Math.max(0, v)));
}
const toSrgb = (v) => (v <= 0.0031308 ? 12.92 * v : 1.055 * v ** (1 / 2.4) - 0.055);
const toLin = (v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
// A color: "name", "name/60" (opacity), or "white"; laid over `under` (sRGB).
function rgb(spec, under) {
  let [name, op] = spec.split("/");
  const base = name === "white" ? { l: 1, c: 0, h: 0, a: 1 } : vars[name];
  if (!base) throw new Error("unknown " + name);
  const alpha = base.a * (op ? +op / 100 : 1);
  const s = oklchToLinear(base).map(toSrgb);
  return under ? s.map((v, i) => alpha * v + (1 - alpha) * under[i]) : s;
}
const lum = (s) => { const [r, g, b] = s.map(toLin); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
function ratio(fg, bgStack) {
  let bg = null;
  for (const layer of bgStack) bg = rgb(layer, bg);
  const f = rgb(fg, bg);
  const [a, b] = [lum(f), lum(bg)].sort((x, y) => y - x);
  return (a + 0.05) / (b + 0.05);
}
const PAIRS = JSON.parse(fs.readFileSync(new URL("contrast-pairs.json", here), "utf8"));
const themes = [...rules.keys()].filter((name) => name.startsWith(":root"));
const accents = [...rules.keys()].filter((name) => name.startsWith("[data-accent"));
if (themes.length < 4 || accents.length < 8) throw new Error("Missing theme or accent rules");
let failed = 0;
for (const theme of themes) {
  for (const accent of accents) {
    readPalette(":root", theme, accent);
    for (const [use, fg, bg, min] of PAIRS) {
      const r = ratio(fg, bg);
      if (r >= min) continue;
      failed++;
      console.error("FAIL", theme, accent, use, r.toFixed(2), "<", min);
    }
  }
}
console.log(themes.length, "themes x", accents.length, "accents x", PAIRS.length, "pairs,", failed, "failures");
process.exitCode = failed ? 1 : 0;
