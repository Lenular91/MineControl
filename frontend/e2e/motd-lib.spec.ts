import { expect, test } from "@playwright/test";

import {
  MOTD_COLORS,
  MOTD_WIDTH,
  applyCode,
  centerMotd,
  charWidth,
  fromSection,
  lineWidth,
  parseMotdLine,
  toSection,
} from "../src/lib/motd";

// Pure functions of the MOTD editor (ADR 0040): no page needed.

test("toSection keeps a lone ampersand", () => {
  expect(toSection("Tom & Jerry &z")).toBe("Tom & Jerry &z");
  expect(toSection("&6Or")).toBe("§6Or");
  expect(toSection("&L&cGras")).toBe("§L§cGras");
  expect(toSection("a&")).toBe("a&");
});

test("fromSection undoes toSection", () => {
  for (const text of ["&6&lMon Serveur\n&aSurvie", "Tom & Jerry", "&r&kx"]) {
    expect(fromSection(toSection(text))).toBe(text);
  }
});

test("sixteen colours with French names", () => {
  expect(MOTD_COLORS).toHaveLength(16);
  expect(MOTD_COLORS.find((color) => color.code === "c")).toEqual({ code: "c", name: "Rouge", hex: "#FF5555" });
  expect(MOTD_COLORS.find((color) => color.code === "6")?.hex).toBe("#FFAA00");
});

test("segments carry colour and styles", () => {
  const segments = parseMotdLine("§6§lA§rB§cC§oD");

  expect(segments.map((segment) => segment.text)).toEqual(["A", "B", "C", "D"]);
  expect(segments[0]).toMatchObject({ color: "#FFAA00", bold: true });
  expect(segments[1]).toMatchObject({ color: "#AAAAAA", bold: false }); // reset: the MOTD's grey
  expect(segments[2]).toMatchObject({ color: "#FF5555", bold: false });
  expect(segments[3]).toMatchObject({ color: "#FF5555", italic: true });
});

test("a colour resets the styles", () => {
  const [, second] = parseMotdLine("§l§nA§aB");
  expect(second).toMatchObject({ color: "#55FF55", bold: false, underline: false });
});

test("widths follow Minecraft's default font", () => {
  expect(lineWidth("iii")).toBeLessThan(lineWidth("WWW"));
  expect(lineWidth("§lWWW")).toBe(lineWidth("WWW") + 3);
  expect(lineWidth("§6abc")).toBe(lineWidth("abc"));
});

test("centring adds spaces in front", () => {
  const centred = centerMotd("Salut\n§aSurvie entre amis");
  const [first = "", second = ""] = centred.split("\n");

  for (const [line, text] of [
    [first, "Salut"],
    [second, "§aSurvie entre amis"],
  ] as const) {
    const left = lineWidth(line) - lineWidth(text);
    const right = MOTD_WIDTH - lineWidth(line);
    expect(Math.abs(left - right)).toBeLessThanOrEqual(4);
    expect(line.trimStart()).toBe(text);
  }
});

test("centring leaves a wide line and re-centres", () => {
  const wide = "W".repeat(60);
  expect(centerMotd(wide)).toBe(wide);
  expect(centerMotd(centerMotd("Salut"))).toBe(centerMotd("Salut"));
});

test("a code on a selection applies to it only", () => {
  expect(applyCode("Bienvenue sur le serveur", 0, 9, "c")).toEqual({
    line: "&cBienvenue&r sur le serveur",
    start: 2,
    end: 11,
  });
});

test("a code on a selection gives back the format around it", () => {
  const line = "&6&lOr et argent";
  const start = line.indexOf("argent");
  expect(applyCode(line, start, line.length, "b").line).toBe("&6&lOr et &b&largent&r&6&l");
  expect(applyCode("&6Or", 2, 4, "l").line).toBe("&6&lOr&r&6");
});

test("a code without a selection goes at the cursor", () => {
  expect(applyCode("abc", 1, 1, "c")).toEqual({ line: "a&cbc", start: 3, end: 3 });
});

test("characters have Minecraft's widths", () => {
  expect(charWidth("i", false)).toBe(2);
  expect(charWidth("W", false)).toBe(6);
  expect(charWidth("W", true)).toBe(7);
  expect(charWidth(" ", false)).toBe(4);
});
