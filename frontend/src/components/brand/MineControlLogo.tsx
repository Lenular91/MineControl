import { useSvgId } from "@/components/brand/svgId";
import { cn } from "@/lib/utils";

/**
 * MineControl's logo (ADR 0036): a pixel "M" inside the outline of a block
 * seen from an angle, on an anthracite tile. Decorative: the name is next to it.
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
        <linearGradient id={`${id}-bg`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#23202c" />
          <stop offset="1" stopColor="#121116" />
        </linearGradient>
        <linearGradient id={`${id}-vi`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#c4b5fd" />
          <stop offset="1" stopColor="#7c3aed" />
        </linearGradient>
        <linearGradient id={`${id}-ring`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#c4b5fd" />
          <stop offset="1" stopColor="#6d28d9" />
        </linearGradient>
      </defs>
      <rect width="32" height="32" rx="8" fill={`url(#${id}-bg)`} />
      <path
        d="M16 2.8 27.5 9.4v13.2L16 29.2 4.5 22.6V9.4Z"
        fill="none"
        stroke={`url(#${id}-ring)`}
        strokeWidth="1.8"
        strokeLinejoin="round"
      />
      <g transform="translate(16 16) scale(.72) translate(-16 -16)">
        <g fill={`url(#${id}-vi)`}>
          <rect x="6" y="8" width="4" height="16" rx=".6" />
          <rect x="22" y="8" width="4" height="16" rx=".6" />
          <rect x="10" y="10" width="4" height="4" rx=".6" />
          <rect x="18" y="10" width="4" height="4" rx=".6" />
          <rect x="14" y="14" width="4" height="4" rx=".6" />
        </g>
        <g fill="#fff" opacity=".35">
          <rect x="6.6" y="8.5" width="2.8" height=".8" />
          <rect x="22.6" y="8.5" width="2.8" height=".8" />
          <rect x="10.6" y="10.5" width="2.8" height=".8" />
          <rect x="18.6" y="10.5" width="2.8" height=".8" />
          <rect x="14.6" y="14.5" width="2.8" height=".8" />
        </g>
      </g>
    </svg>
  );
}
