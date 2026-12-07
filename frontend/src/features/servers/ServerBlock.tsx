import type { ServerItem } from "@/api/queries";
import { Block } from "@/components/brand/Block";

const COLORS: Record<ServerItem["software"], string> = {
  vanilla: "--block-vanilla",
  paper: "--block-paper",
  fabric: "--block-fabric",
  neoforge: "--block-neoforge",
  forge: "--block-forge",
};

/** A server's icon: a block in its software's color, glowing while it runs. */
export function ServerBlock({ server, className }: { server: ServerItem; className?: string }) {
  return <Block color={COLORS[server.software]} glowing={server.status === "running"} className={className} />;
}
