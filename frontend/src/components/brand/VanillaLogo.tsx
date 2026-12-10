import { useSvgId } from "@/components/brand/svgId";
import { cn } from "@/lib/utils";

/**
 * Vanilla's icon (ADR 0036): a pixel sprout on a dark green tile. MineControl's
 * own drawing: Minecraft's logo and grass block belong to Mojang.
 */
export function VanillaLogo({ className }: { className?: string }) {
  const id = useSvgId();
  return (
    <svg viewBox="0 0 32 32" className={cn("size-8 shrink-0", className)} aria-hidden focusable="false">
      <defs>
        <linearGradient id={`${id}-bg`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#1f2b22" />
          <stop offset="1" stopColor="#111814" />
        </linearGradient>
      </defs>
      <rect width="32" height="32" rx="8" fill={`url(#${id}-bg)`} />
      <rect x="15" y="13" width="2" height="12" fill="#a16207" />
      <g fill="#4ade80">
        <rect x="7" y="9" width="3" height="3" />
        <rect x="10" y="11" width="3" height="3" />
        <rect x="13" y="13" width="2" height="2" />
      </g>
      <g fill="#22c55e">
        <rect x="22" y="7" width="3" height="3" />
        <rect x="19" y="9" width="3" height="3" />
        <rect x="17" y="11" width="2" height="2" />
      </g>
      <g fill="#86efac">
        <rect x="10" y="8" width="3" height="3" />
        <rect x="19" y="6" width="3" height="3" />
      </g>
      <rect x="9" y="25" width="14" height="2" rx=".5" fill="#713f12" />
    </svg>
  );
}
