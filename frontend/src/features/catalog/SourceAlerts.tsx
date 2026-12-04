import { CloudOff } from "lucide-react";

import type { Catalog } from "@/api/queries";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { formatDateTime } from "@/lib/format";

/** Tells when the catalogue comes from the cache or Paper is unreachable. */
export function SourceAlerts({ catalog }: { catalog: Catalog }) {
  const { mojang, paper } = catalog;
  return (
    <>
      {mojang.stale && mojang.fetched_at && (
        <Alert>
          <CloudOff className="text-warning" />
          <AlertTitle>Hors ligne</AlertTitle>
          <AlertDescription>
            Mojang est injoignable : liste des versions du {formatDateTime(new Date(mojang.fetched_at))}.
          </AlertDescription>
        </Alert>
      )}
      {!paper.available ? (
        <Alert>
          <CloudOff className="text-warning" />
          <AlertTitle>Paper injoignable</AlertTitle>
          <AlertDescription>La disponibilité de Paper est inconnue pour le moment.</AlertDescription>
        </Alert>
      ) : (
        paper.stale &&
        paper.fetched_at && (
          <Alert>
            <CloudOff className="text-warning" />
            <AlertTitle>Paper injoignable</AlertTitle>
            <AlertDescription>
              Disponibilité de Paper du {formatDateTime(new Date(paper.fetched_at))}.
            </AlertDescription>
          </Alert>
        )
      )}
    </>
  );
}
