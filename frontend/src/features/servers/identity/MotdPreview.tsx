import { Server } from "lucide-react";
import { useEffect, useState } from "react";

import { MOTD_LINES, parseMotdLine, type MotdSegment } from "@/lib/motd";
import { cn } from "@/lib/utils";

const SCRAMBLE = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
const SCRAMBLE_MS = 80;

function useReducedMotion(): boolean {
  const [reduced] = useState(() => window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  return reduced;
}

/** « &k »: characters that keep changing, still when animations are reduced. */
function Scrambled({ text }: { text: string }) {
  const reduced = useReducedMotion();
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (reduced) return;
    const timer = window.setInterval(() => {
      setTick((value) => value + 1);
    }, SCRAMBLE_MS);
    return () => {
      window.clearInterval(timer);
    };
  }, [reduced]);
  const shown = Array.from(text, (character, index) =>
    character === " " ? " " : SCRAMBLE.charAt((index * 7 + tick * 13) % SCRAMBLE.length),
  ).join("");
  return <>{shown}</>;
}

function Segment({ segment }: { segment: MotdSegment }) {
  return (
    <span
      style={{ color: segment.color }}
      className={cn(
        segment.bold && "font-bold",
        segment.italic && "italic",
        segment.underline && segment.strike && "[text-decoration-line:underline_line-through]",
        segment.underline && !segment.strike && "underline",
        segment.strike && !segment.underline && "line-through",
      )}
    >
      {segment.obfuscated ? <Scrambled text={segment.text} /> : segment.text}
    </span>
  );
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
      className="flex gap-3 rounded-md border border-white/10 bg-black/70 p-2 font-mono text-[13px] leading-5"
    >
      {iconUrl ? (
        <img src={iconUrl} alt="" className="size-16 shrink-0 rounded-sm [image-rendering:pixelated]" />
      ) : (
        <span className="flex size-16 shrink-0 items-center justify-center rounded-sm bg-zinc-800 text-zinc-400">
          <Server className="size-7" aria-hidden />
        </span>
      )}
      <div className="min-w-0 flex-1 overflow-hidden">
        <div className="flex justify-between gap-2">
          <span className="truncate text-white">{serverName.trim() || "Mon serveur"}</span>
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
