import { describe, expect, test } from "vitest";

import {
  MOTD_DEFAULT_COLOR,
  MOTD_WIDTH,
  applyCode,
  centerMotd,
  charWidth,
  fromSection,
  lineWidth,
  parseMotdLine,
  toSection,
  tooWideLines,
} from "./motd";

describe("codes typed with &", () => {
  test("only real codes become §", () => {
    expect(toSection("&6Or &LGras & moi &z")).toBe("§6Or §LGras & moi &z");
  });

  test("a saved message comes back as it was typed", () => {
    const typed = "&6&lSurvie &rentre amis\n&aBienvenue";
    expect(fromSection(toSection(typed))).toBe(typed);
  });
});

describe("parseMotdLine", () => {
  test("a line without codes is one grey segment", () => {
    expect(parseMotdLine("Salut")).toEqual([
      {
        text: "Salut",
        color: MOTD_DEFAULT_COLOR,
        bold: false,
        italic: false,
        underline: false,
        strike: false,
        obfuscated: false,
      },
    ]);
  });

  test("a colour resets the styles before it, as in Minecraft", () => {
    expect(parseMotdLine("§lA§cB§oC§rD")).toMatchObject([
      { text: "A", color: MOTD_DEFAULT_COLOR, bold: true },
      { text: "B", color: "#FF5555", bold: false, italic: false },
      { text: "C", color: "#FF5555", italic: true },
      { text: "D", color: MOTD_DEFAULT_COLOR, italic: false },
    ]);
  });

  test("an unknown code is dropped with its character, a final § is kept", () => {
    expect(parseMotdLine("A§zB§").map((segment) => segment.text)).toEqual(["AB§"]);
  });

  test("an empty line or codes alone show nothing", () => {
    expect(parseMotdLine("")).toEqual([]);
    expect(parseMotdLine("§6§l")).toEqual([]);
  });
});

describe("widths", () => {
  test("follow Minecraft's font; bold adds one pixel per character", () => {
    expect(["i", "l", "t", "f", "A", "@"].map((character) => charWidth(character, false))).toEqual([2, 3, 4, 5, 6, 7]);
    expect(lineWidth("Ali")).toBe(11);
    expect(lineWidth("§lAli")).toBe(14);
  });

  test("Japanese characters and symbols are wider than letters", () => {
    expect(["花", "見", "「", "✿", "⛩", "★", "•", "é"].map((character) => charWidth(character, false))).toEqual([
      9, 9, 9, 8, 8, 8, 3, 6,
    ]);
  });

  test("a line is too wide only past the list's width", () => {
    const full = "A".repeat(MOTD_WIDTH / 6);
    expect(tooWideLines(`${full}\n${full}i`)).toEqual([2]);
  });
});

describe("centerMotd", () => {
  test("puts each line in the middle, whatever spaces it had", () => {
    const [first = "", second = ""] = centerMotd("Salut\n          §lSalut").split("\n");
    for (const line of [first, second]) {
      const left = 4 * (line.length - line.trimStart().length);
      const right = MOTD_WIDTH - lineWidth(line);
      expect(Math.abs(left - right)).toBeLessThanOrEqual(4);
    }
  });

  test("centring twice changes nothing more", () => {
    const once = centerMotd("Survie\n§6Entre amis");
    expect(centerMotd(once)).toBe(once);
  });

  test("codes typed with & take no room", () => {
    const typed = "&7TNT Run &8| &7Spleef &8| &dEntre amis";
    expect(centerMotd(typed)).toBe(fromSection(centerMotd(toSection(typed))));
    expect(centerMotd(typed)).toMatch(/^ {16}&7TNT/);
  });

  test("spaces left at the end do not move the line", () => {
    expect(centerMotd("Survie     ")).toBe(centerMotd("Survie"));
  });

  test("a full line gets no space", () => {
    expect(centerMotd(`  ${"A".repeat(50)}`)).toBe("A".repeat(50));
  });
});

describe("applyCode", () => {
  test("without a selection, the code goes at the cursor", () => {
    expect(applyCode("Salut", 2, 2, "6")).toEqual({ line: "Sa&6lut", start: 4, end: 4 });
  });

  test.each([
    ["l", "§6Un §lserveur§r§6 ami"],
    ["c", "§6Un §cserveur§r§6 ami"],
  ])("%s on a word leaves the format around it", (code, expected) => {
    const line = "&6Un serveur ami";
    const next = applyCode(line, 5, 12, code);
    expect(toSection(next.line)).toBe(expected);
    expect(next.line.slice(next.start, next.end)).toBe("serveur");
  });

  test("a colour keeps the bold in force, inside and after the selection", () => {
    const next = applyCode("&lUn serveur ami", 5, 12, "c");
    expect(parseMotdLine(toSection(next.line))).toMatchObject([
      { text: "Un ", bold: true, color: MOTD_DEFAULT_COLOR },
      { text: "serveur", bold: true, color: "#FF5555" },
      { text: " ami", bold: true, color: MOTD_DEFAULT_COLOR },
    ]);
  });
});
