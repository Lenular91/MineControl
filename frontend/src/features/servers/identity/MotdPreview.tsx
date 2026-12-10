import { Server } from "lucide-react";
import { useEffect, useState } from "react";

import { MOTD_LINES, MOTD_WIDTH, charWidth, parseMotdLine, type MotdSegment } from "@/lib/motd";
import { cn } from "@/lib/utils";

const SCRAMBLE = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
const SCRAMBLE_MS = 80;
const SAME_WIDTH = new Map<number, string>();
for (const character of SCRAMBLE) {
  const width = charWidth(character, false);
  SAME_WIDTH.set(width, (SAME_WIDTH.get(width) ?? "") + character);
}
/** Screen pixels per pixel of Minecraft's font: the list is 270 wide, shown 540. */
const SCALE = 2;

function useReducedMotion(): boolean {
  const [reduced] = useState(() => window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  return reduced;
}

/** « &k »: characters that keep changing, still when animations are reduced. */
function useScrambled(text: string, active: boolean): string {
  const reduced = useReducedMotion();
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (reduced || !active) return;
    const timer = window.setInterval(() => {
      setTick((value) => value + 1);
    }, SCRAMBLE_MS);
    return () => {
      window.clearInterval(timer);
    };
  }, [reduced, active]);
  if (!active) return text;
  return Array.from(text, (character, index) => {
    // Like Minecraft: a random character of the same width.
    const pool = SAME_WIDTH.get(charWidth(character, false));
    return character === " " || !pool ? character : pool.charAt((index * 7 + tick * 13) % pool.length);
  }).join("");
}

/**
 * Each character takes the room it takes in Minecraft's font, so centring
 * and cut lines look as in the game, without using the game's font.
 */
function Glyphs({ text, widths, bold, className }: { text: string; widths: string; bold: boolean; className?: string }) {
  const kept = Array.from(widths);
  return Array.from(text, (character, index) => (
    <span
      key={index}
      className={cn("inline-block", className)}
      style={{ width: charWidth(kept[index] ?? character, bold) * SCALE }}
    >
      {character === " " ? "\u00a0" : character}
    </span>
  ));
}

function Segment({ segment }: { segment: MotdSegment }) {
  const shown = useScrambled(segment.text, segment.obfuscated);
  // Decorations do not reach inline blocks: each character carries its own.
  const decoration = cn(
    segment.underline && segment.strike && "[text-decoration-line:underline_line-through]",
    segment.underline && !segment.strike && "underline",
    segment.strike && !segment.underline && "line-through",
  );
  return (
    <span style={{ color: segment.color }} className={cn(segment.bold && "font-bold", segment.italic && "italic")}>
      <Glyphs text={shown} widths={segment.text} bold={segment.bold} className={decoration} />
    </span>
  );
}

/** The message in its colours, without codes, each line cut to its box (for summaries). */
export function MotdText({ motd }: { motd: string }) {
  return motd
    .split("\n")
    .slice(0, MOTD_LINES)
    .map((line, index) => (
      <span key={index} className="block truncate">
        {parseMotdLine(line.replace(/^ +/, "")).map((segment, part) => (
          <span
            key={part}
            style={{ color: segment.color }}
            className={cn(segment.bold && "font-bold", segment.italic && "italic")}
          >
            {segment.text}
          </span>
        ))}
      </span>
    ));
}

interface MotdPreviewProps {
  /** With Minecraft's « § » codes. */
  motd: string;
  serverName: string;
  maxPlayers: number;
  iconUrl?: string | null | undefined;
}

/**
 * One entry of Minecraft's multiplayer list, as friends will see it: the
 * layout only, never the game's own font or pictures (ADR 0040).
 */
export function MotdPreview({ motd, serverName, maxPlayers, iconUrl }: MotdPreviewProps) {
  const lines = motd.split("\n").slice(0, MOTD_LINES);
  return (
    <section
      aria-label="Aperçu dans la liste Multijoueur"
      className="flex gap-3 overflow-x-auto rounded-md border border-white/10 bg-black/70 p-2 text-[16px] leading-[22px]"
    >
      {iconUrl ? (
        <img src={iconUrl} alt="" className="size-16 shrink-0 rounded-sm [image-rendering:pixelated]" />
      ) : (
        <span className="flex size-16 shrink-0 items-center justify-center rounded-sm bg-zinc-800 text-zinc-400">
          <Server className="size-7" aria-hidden />
        </span>
      )}
      <div className="shrink-0 overflow-hidden" style={{ width: MOTD_WIDTH * SCALE }}>
        <div className="flex justify-between gap-2">
          <span className="overflow-hidden whitespace-pre text-white">
            <Glyphs text={serverName.trim() || "Mon serveur"} widths="" bold={false} />
          </span>
          <span className="shrink-0 text-[#AAAAAA]">0/{String(maxPlayers)}</span>
        </div>
        {lines.map((line, index) => (
          <div key={index} className="overflow-hidden whitespace-pre">
            {parseMotdLine(line).map((segment, part) => (
              <Segment key={part} segment={segment} />
            ))}
            {line === "" && " "}
          </div>
        ))}
      </div>
    </section>
  );
}
