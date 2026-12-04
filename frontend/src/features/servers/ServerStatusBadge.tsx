import type { ServerItem } from "@/api/queries";
import { Badge } from "@/components/ui/badge";
import { INSTALL_STATE_LABELS } from "@/lib/labels";

/** État réel connu du backend : en cours d'exécution, sinon état d'installation. */
export function ServerStatusBadge({ server }: { server: ServerItem }) {
  if (server.running) return <Badge>En cours d'exécution</Badge>;
  if (server.install_state === "failed") {
    return <Badge variant="destructive">{INSTALL_STATE_LABELS.failed}</Badge>;
  }
  return (
    <Badge variant="outline">
      {INSTALL_STATE_LABELS[server.install_state]}
    </Badge>
  );
}
