import { useSvgId } from "@/components/brand/svgId";
import { cn } from "@/lib/utils";

const HANDLE = "M12.7 2.6a3.3 1.8 0 0 1 6.6 0";
const PAPER = "M9 5h14c3.9 1.6 5.3 5.7 5.3 11S26.9 25.4 23 27H9C5.1 25.4 3.7 21.3 3.7 16S5.1 6.6 9 5Z";
const RIBS = "M5.2 9.3q10.8 1.5 21.6 0M3.9 13.8q12.1 1.5 24.2 0M3.9 18.4q12.1 1.5 24.2 0M5.2 22.9q10.8 1.5 21.6 0";
const BLOSSOM =
  "M16 16.7C12.1 14.2 9.6 8 13.9 6.1L16 8.2L18.1 6.1C22.4 8 19.9 14.2 16 16.7ZM16 16.7C17.2 12.2 22.3 8 25.4 11.4L24.1 14.1L26.7 15.4C26.2 20.1 19.6 19.7 16 16.7ZM16 16.7C20.7 16.4 26.3 20 23.9 24L21 23.6L20.5 26.5C16 27.5 14.3 21.1 16 16.7ZM16 16.7C17.7 21.1 16 27.5 11.5 26.5L11 23.6L8.1 24C5.7 20 11.3 16.4 16 16.7ZM16 16.7C12.4 19.7 5.8 20.1 5.3 15.4L7.9 14.1L6.6 11.4C9.7 8 14.8 12.2 16 16.7Z";
const RIM = "M9.4 2.5h13.2a1 1 0 0 1 1 1v1.3a1 1 0 0 1-1 1H9.4a1 1 0 0 1-1-1V3.5a1 1 0 0 1 1-1Z";
const FOOT = "M9.4 26.2h13.2a1 1 0 0 1 1 1v1.3a1 1 0 0 1-1 1H9.4a1 1 0 0 1-1-1v-1.3a1 1 0 0 1 1-1Z";
const LETTER = "M10 10h2v2h2v2h4v-2h2v-2h2v12h-2v-6h-2v2h-4v-2h-2v6h-2Z";

/**
 * MineControl's logo (ADR 0057): a lit paper lantern, a cherry blossom printed
 * on it, and the pixel "M" in ink as a shop writes its name on its own. The
 * paper takes the accent color. Same drawing as src/assets/favicon.svg.
 * Decorative: the name is next to it.
 */
export function MineControlLogo({ className }: { className?: string }) {
  const id = useSvgId();
  return (
    <svg
      viewBox="0 0 32 32"
      className={cn("size-8 shrink-0", className)}
      data-logo="minecontrol"
      aria-hidden
      focusable="false"
    >
      <defs>
        <linearGradient id={`${id}-paper`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="var(--primary)" />
          <stop offset="1" stopColor="var(--lantern)" />
        </linearGradient>
      </defs>
      <path d={HANDLE} fill="none" stroke="color-mix(in oklch, var(--lantern) 25%, oklch(0.5 0.07 312))" strokeWidth="1.2" />
      <path d={PAPER} fill={`url(#${id}-paper)`} />
      <path d={RIBS} fill="none" stroke="color-mix(in oklch, var(--lantern) 70%, black)" strokeWidth=".7" opacity=".45" />
      <path d={BLOSSOM} fill="color-mix(in oklch, var(--primary) 8%, white)" />
      <path d={RIM} fill="color-mix(in oklch, var(--lantern) 25%, oklch(0.5 0.07 312))" />
      <path d={FOOT} fill="color-mix(in oklch, var(--lantern) 20%, oklch(0.38 0.07 312))" />
      <path d={LETTER} fill="color-mix(in oklch, var(--lantern) 40%, black)" />
    </svg>
  );
}
