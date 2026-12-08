import { RefreshCw, RotateCw } from "lucide-react";

import { errorMessage } from "@/api/client";
import type { ServerDatapacks } from "@/api/queries";
import { Notice } from "@/components/states/Notice";
import { Button } from "@/components/ui/button";

interface ApplyBannerProps {
  pending: NonNullable<ServerDatapacks["pending"]>;
  busy: boolean;
  failure: unknown;
  onApply: () => void;
  onRestart: () => void;
}

/** Changes made while the server runs: a reload applies rules, world generation needs a restart. */
export function ApplyBanner({ pending, busy, failure, onApply, onRestart }: ApplyBannerProps) {
  return (
    <Notice
      tone="warning"
      actions={
        pending.worldgen ? (
          <Button type="button" size="sm" disabled={busy} onClick={onRestart}>
            <RotateCw />
            Redémarrer le serveur
          </Button>
        ) : (
          <Button type="button" size="sm" disabled={busy} onClick={onApply}>
            <RefreshCw className={busy ? "animate-spin" : undefined} />
            Appliquer maintenant
          </Button>
        )
      }
    >
      <div className="space-y-1">
        <p className="font-medium">Changements à appliquer</p>
        <p>
          {pending.worldgen
            ? "Redémarrez le serveur pour appliquer ces changements."
            : "Le serveur rechargera ses datapacks, sans redémarrer : les joueurs restent connectés."}
        </p>
        {failure ? <p className="text-destructive">{errorMessage(failure)}</p> : null}
      </div>
    </Notice>
  );
}
