import type { ServerItem } from "@/api/queries";
import { VanillaLogo } from "@/components/brand/VanillaLogo";
import { cn } from "@/lib/utils";

/** Official logos, shipped with the app (public/logos/README.md). */
const FILES: Record<Exclude<ServerItem["software"], "vanilla">, { src: string; pixelated: boolean; padded: boolean }> = {
  paper: { src: "/logos/paper.svg", pixelated: false, padded: true },
  fabric: { src: "/logos/fabric.png", pixelated: true, padded: true },
  neoforge: { src: "/logos/neoforge.png", pixelated: true, padded: false },
  forge: { src: "/logos/forge.png", pixelated: false, padded: false },
};

/**
 * A server's icon (ADR 0036): its software's logo on a tile, shown as it is
 * (never recolored or distorted), with a violet glow around the tile while it
 * runs. Decorative: the software is written next to it.
 */
export function ServerLogo({ server, className }: { server: ServerItem; className?: string }) {
  const running = server.status === "running";
  const software = server.software;
  return (
    <span
      data-logo={software}
      data-running={running ? "" : undefined}
      className={cn(
        "inline-flex size-8 shrink-0 overflow-hidden rounded-[25%]",
        software !== "vanilla" && "bg-zinc-900",
        software !== "vanilla" && FILES[software].padded && "p-[10%]",
        running && "shadow-[0_0_10px_2px_oklch(0.62_0.2_293/55%)]",
        className,
      )}
    >
      {software === "vanilla" ? (
        <VanillaLogo className="size-full" />
      ) : (
        <img
          src={FILES[software].src}
          alt=""
          draggable={false}
          className={cn("size-full object-contain", FILES[software].pixelated && "[image-rendering:pixelated]")}
        />
      )}
    </span>
  );
}
