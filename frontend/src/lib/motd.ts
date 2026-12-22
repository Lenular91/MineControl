/**
 * The server's message in Minecraft's multiplayer list (ADR 0040): « § »
 * formatting codes, typed as « & » in the editor, two lines, as wide as the
 * list shows them.
 */

export interface MotdColor {
  code: string;
  name: string;
  hex: string;
}

/** Minecraft's sixteen chat colours. */
export const MOTD_COLORS: readonly MotdColor[] = [
  { code: "0", name: "Noir", hex: "#000000" },
  { code: "1", name: "Bleu foncé", hex: "#0000AA" },
  { code: "2", name: "Vert foncé", hex: "#00AA00" },
  { code: "3", name: "Cyan foncé", hex: "#00AAAA" },
  { code: "4", name: "Rouge foncé", hex: "#AA0000" },
  { code: "5", name: "Violet", hex: "#AA00AA" },
  { code: "6", name: "Or", hex: "#FFAA00" },
  { code: "7", name: "Gris", hex: "#AAAAAA" },
  { code: "8", name: "Gris foncé", hex: "#555555" },
  { code: "9", name: "Bleu", hex: "#5555FF" },
  { code: "a", name: "Vert", hex: "#55FF55" },
  { code: "b", name: "Cyan", hex: "#55FFFF" },
  { code: "c", name: "Rouge", hex: "#FF5555" },
  { code: "d", name: "Rose", hex: "#FF55FF" },
  { code: "e", name: "Jaune", hex: "#FFFF55" },
  { code: "f", name: "Blanc", hex: "#FFFFFF" },
];

export const MOTD_STYLES = [
  { code: "l", name: "Gras" },
  { code: "o", name: "Italique" },
  { code: "n", name: "Souligné" },
  { code: "m", name: "Barré" },
  { code: "k", name: "Brouillé" },
  { code: "r", name: "Réinitialiser" },
] as const;

/** A MOTD without codes is grey in the list. */
export const MOTD_DEFAULT_COLOR = "#AAAAAA";
/** Width of the MOTD in the multiplayer list, in the font's pixels. */
export const MOTD_WIDTH = 270;
export const MOTD_LINES = 2;

const CODE = /^[0-9a-fk-or]$/i;
const COLORS = new Map(MOTD_COLORS.map((color) => [color.code, color.hex]));

/** « &6 » becomes « §6 »; an « & » that starts no code stays as it is. */
export function toSection(text: string): string {
  return text.replace(/&([0-9a-fk-or])/gi, "§$1");
}

export function fromSection(text: string): string {
  return text.replace(/§([0-9a-fk-or])/gi, "&$1");
}

export interface MotdSegment {
  text: string;
  color: string;
  bold: boolean;
  italic: boolean;
  underline: boolean;
  strike: boolean;
  obfuscated: boolean;
}

const PLAIN = {
  color: MOTD_DEFAULT_COLOR,
  bold: false,
  italic: false,
  underline: false,
  strike: false,
  obfuscated: false,
};

/** One line, cut where its format changes. */
export function parseMotdLine(line: string): MotdSegment[] {
  const segments: MotdSegment[] = [];
  let style = { ...PLAIN };
  let text = "";
  const flush = () => {
    if (text) segments.push({ text, ...style });
    text = "";
  };
  for (let index = 0; index < line.length; index += 1) {
    const character = line.charAt(index);
    if (character !== "§" || index + 1 >= line.length) {
      text += character;
      continue;
    }
    const code = line.charAt(index + 1).toLowerCase();
    index += 1; // Minecraft drops « § » and the character after it, known or not
    if (!CODE.test(code)) continue;
    flush();
    const color = COLORS.get(code);
    if (color !== undefined) style = { ...PLAIN, color };
    else if (code === "r") style = { ...PLAIN };
    else if (code === "l") style.bold = true;
    else if (code === "o") style.italic = true;
    else if (code === "n") style.underline = true;
    else if (code === "m") style.strike = true;
    else style.obfuscated = true;
  }
  flush();
  return segments;
}

// Advance of each character in Minecraft's font, spacing included, measured in
// the game (1.21 to 26.x); the symbols are those people put in such messages.
const WIDTHS: Record<string, number> = {};
for (const [width, characters] of [
  [2, "!.,:;'|i·¡"],
  [3, "`l‘’•ìí"],
  [4, " It[]\"(){}*îïÌÍÎÏ☾►◄✓✗"],
  [5, "fk<>°“”●"],
  [7, "@~«»–€▶◀✔❖"],
  [8, "…→←★☆✦✧✩✪✯✿❀❁❃✾✽✻❄❤⚔⛩☠♫➤"],
  [9, "—─═☀☁☽▀▄█"],
  [10, "æÆœŒ"],
] as const) {
  for (const character of characters) WIDTHS[character] = width;
}
const DEFAULT_WIDTH = 6;
const SPACE_WIDTH = 4;
/** Chinese, Japanese and Korean, drawn by the game with its wide font. */
const WIDE = /[\u3000-\u30ff\u3400-\u9fff\uac00-\ud7a3\uff01-\uff60]/;
const WIDE_WIDTH = 9;

/** Advance of one character in the font's pixels; bold adds one. */
export function charWidth(character: string, bold: boolean): number {
  return (WIDTHS[character] ?? (WIDE.test(character) ? WIDE_WIDTH : DEFAULT_WIDTH)) + (bold ? 1 : 0);
}

/** Width of one line in the font's pixels. */
export function lineWidth(line: string): number {
  return parseMotdLine(line).reduce(
    (total, segment) =>
      total + Array.from(segment.text).reduce((sum, character) => sum + charWidth(character, segment.bold), 0),
    0,
  );
}

/** The « & » codes that give back the format in force at the end of ``typed``. */
function formatAt(typed: string): { color: string | null; styles: string } {
  let color: string | null = null;
  let styles = "";
  for (const [, found] of typed.matchAll(/&([0-9a-fk-or])/gi)) {
    const code = (found ?? "").toLowerCase();
    if (COLORS.has(code)) {
      color = code;
      styles = "";
    } else if (code === "r") {
      color = null;
      styles = "";
    } else if (!styles.includes(code)) styles += code;
  }
  return { color, styles: Array.from(styles, (code) => `&${code}`).join("") };
}

/**
 * A toolbar code in a line typed with « & »: on a selection, it applies to
 * the selected text only and the format around it comes back after; with no
 * selection, it goes at the cursor. Returns the line and what to select next.
 */
export function applyCode(
  line: string,
  start: number,
  end: number,
  code: string,
): { line: string; start: number; end: number } {
  if (start >= end) {
    const next = line.slice(0, start) + `&${code}` + line.slice(end);
    return { line: next, start: start + 2, end: start + 2 };
  }
  const before = formatAt(line.slice(0, start));
  // A colour resets the styles in Minecraft: the ones in force are put back.
  const open = COLORS.has(code.toLowerCase()) ? `&${code}${before.styles}` : `&${code}`;
  const close = `&r${before.color ? `&${before.color}` : ""}${before.styles}`;
  const selected = line.slice(start, end);
  return {
    line: line.slice(0, start) + open + selected + close + line.slice(end),
    start: start + open.length,
    end: start + open.length + selected.length,
  };
}

/** Spaces in front of each line put it in the middle of the list; codes may be « & » or « § ». */
export function centerMotd(text: string): string {
  return text
    .split("\n")
    .map((line) => {
      const content = line.replace(/^ +| +$/g, "");
      const free = MOTD_WIDTH - lineWidth(toSection(content));
      if (free <= 0) return content;
      return " ".repeat(Math.round(free / 2 / SPACE_WIDTH)) + content;
    })
    .join("\n");
}

/** Lines (from 1) wider than the list, which Minecraft cuts. */
export function tooWideLines(motd: string): number[] {
  return motd.split("\n").flatMap((line, index) => (lineWidth(line) > MOTD_WIDTH ? [index + 1] : []));
}
