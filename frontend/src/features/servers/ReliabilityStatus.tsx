import { useEffect, useState } from "react";

import type { ServerItem } from "@/api/queries";
import { Notice } from "@/components/states/Notice";
import { formatCountdown, formatHourMinute } from "@/lib/format";

const TICK_MS = 1_000;

/** The time now, read again every second while ``active``. */
function useNow(active: boolean): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!active) return;
    const timer = window.setInterval(() => {
      setNow(Date.now());
    }, TICK_MS);
    return () => {
      window.clearInterval(timer);
    };
  }, [active]);
  return now;
}

/**
 * What MineControl is about to do by itself (ADR 0023): start a crashed server
 * again, or restart it at its daily time. Nothing when there is nothing to tell.
 */
export function ReliabilityStatus({ server }: { server: ServerItem }) {
  const restart = server.crash_restart;
  const scheduled = server.scheduled_restart_at;
  const now = useNow(restart !== null || scheduled !== null);

  if (restart) {
    const left = (new Date(restart.at).getTime() - now) / 1000;
    const attempt = `(${String(restart.attempt)}/${String(restart.max_attempts)})`;
    return (
      <Notice tone="warning">
        {left > 0 ? (
          <>
            A planté : relance dans <span className="tabular-nums">{formatCountdown(left)}</span> {attempt}.
          </>
        ) : (
          <>A planté : relance en cours {attempt}…</>
        )}
      </Notice>
    );
  }
  if (server.crash_restart_abandoned) {
    return (
      <Notice tone="danger">
        Plus de relance automatique : il a planté 4 fois en 10 min. Réglez le problème, puis démarrez-le.
      </Notice>
    );
  }
  if (scheduled) {
    const at = new Date(scheduled);
    const left = (at.getTime() - now) / 1000;
    return (
      <Notice>
        Redémarrage programmé à {formatHourMinute(at)}
        {left > 0 && (
          <>
            , dans <span className="tabular-nums">{formatCountdown(left)}</span>
          </>
        )}
        . Les joueurs sont prévenus dans le chat.
      </Notice>
    );
  }
  return null;
}
