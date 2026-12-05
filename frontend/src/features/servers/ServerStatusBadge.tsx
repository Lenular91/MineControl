import { LoaderCircle } from "lucide-react";

import type { ServerItem } from "@/api/queries";
import { Badge } from "@/components/ui/badge";
import { INSTALL_STATE_LABELS, SERVER_STATUS_LABELS } from "@/lib/labels";

/** The server's real state: its process first, otherwise its installation. */
export function ServerStatusBadge({ server }: { server: ServerItem }) {
  switch (server.status) {
    case "running":
      return (
        <Badge className="shadow-[0_0_10px] shadow-primary/40">
          <span className="size-1.5 rounded-full bg-success motion-safe:animate-pulse" aria-hidden />
          {SERVER_STATUS_LABELS.running}
        </Badge>
      );
    case "starting":
    case "stopping":
      return (
        <Badge variant="secondary">
          <LoaderCircle className="animate-spin" aria-hidden />
          {SERVER_STATUS_LABELS[server.status]}
        </Badge>
      );
    case "orphaned":
      return (
        <Badge variant="outline" className="border-warning/60 text-warning">
          {SERVER_STATUS_LABELS.orphaned}
        </Badge>
      );
    case "stopped":
      break;
  }
  switch (server.install_state) {
    case "failed":
      return <Badge variant="destructive">{INSTALL_STATE_LABELS.failed}</Badge>;
    case "installed":
      return <Badge variant="outline">{SERVER_STATUS_LABELS.stopped}</Badge>;
    default:
      return <Badge variant="outline">{INSTALL_STATE_LABELS[server.install_state]}</Badge>;
  }
}
