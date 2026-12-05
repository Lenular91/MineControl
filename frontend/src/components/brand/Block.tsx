import { cn } from "@/lib/utils";

interface BlockProps {
  /** A theme color variable, such as "--block-paper". */
  color: string;
  className?: string | undefined;
  /** A soft violet glow around it: something that is running. */
  glowing?: boolean;
}

/**
 * An isometric block: MineControl's mark, and the icon of each server. Its
 * three faces are one color, lit from above. Decorative: the name or the
 * label next to it says what it is.
 */
export function Block({ color, className, glowing = false }: BlockProps) {
  const base = `var(${color})`;
  return (
    <svg
      viewBox="0 0 32 32"
      className={cn(
        "size-8 shrink-0",
        glowing && "drop-shadow-[0_0_6px_oklch(0.62_0.2_293/55%)]",
        className,
      )}
      aria-hidden
      focusable="false"
    >
      <path
        d="M16 3 28 9.5 16 16 4 9.5Z"
        style={{ fill: `color-mix(in oklch, ${base} 70%, white)` }}
      />
      <path d="M4 9.5 16 16v13L4 22.5Z" style={{ fill: base }} />
      <path
        d="M28 9.5 16 16v13l12-6.5Z"
        style={{ fill: `color-mix(in oklch, ${base} 65%, black)` }}
      />
    </svg>
  );
}
