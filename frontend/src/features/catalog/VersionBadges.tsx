import type { CatalogVersion } from "@/api/queries";
import { Badge } from "@/components/ui/badge";

export function VersionBadges({ version }: { version: CatalogVersion }) {
  return (
    <span className="flex flex-wrap justify-end gap-1">
      {version.paper && <Badge variant="secondary">Paper</Badge>}
      {version.log4shell && <Badge variant="destructive">Log4Shell</Badge>}
      {version.historical && <Badge variant="outline">Historique</Badge>}
    </span>
  );
}
