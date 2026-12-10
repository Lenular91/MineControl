import { serverIconUrl, type ServerItem } from "@/api/queries";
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
  // A Vanilla optimisé runs on Fabric but is Vanilla for its players (ADR 0038).
  const software = server.vanilla_optimized ? "vanilla" : server.software;
  const icon = serverIconUrl(server);
  if (icon) {
    // The server's own icon (ADR 0040), the one friends see in Minecraft.
    return (
      <span
        data-logo="icon"
        data-running={running ? "" : undefined}
        className={cn(
          "inline-flex size-8 shrink-0 overflow-hidden rounded-[25%]",
          running && "shadow-[0_0_10px_2px_oklch(0.62_0.2_293/55%)]",
          className,
        )}
      >
        <img src={icon} alt="" draggable={false} className="size-full [image-rendering:pixelated]" />
      </span>
    );
  }
  return (
    <span
      data-logo={software}
      data-running={running ? "" : undefined}
      className={cn(
        "inline-flex size-8 shrink-0 items-center justify-center overflow-hidden rounded-[25%]",
        software !== "vanilla" && "bg-zinc-900",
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
          className={cn(
            // A margin as a share of the tile: padding in % would follow the parent's width.
            FILES[software].padded ? "size-[80%]" : "size-full",
            "object-contain",
            FILES[software].pixelated && "[image-rendering:pixelated]",
          )}
        />
      )}
    </span>
  );
}
