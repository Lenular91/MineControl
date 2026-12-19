import { Map, Upload } from "lucide-react";
import { useState } from "react";

import type { FkView, ServerItem } from "@/api/queries";
import { useWorlds } from "@/api/queries/worlds";
import { Notice } from "@/components/states/Notice";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { WorldDialog, type Operation } from "@/features/servers/worlds/WorldDialog";

interface Props {
  server: ServerItem;
  view: FkView;
  dirty: boolean;
}

export function FkMaps({ server, view, dirty }: Props) {
  const { data, isError, error, refetch } = useWorlds(server.id, server.status);
  const [operation, setOperation] = useState<Operation | null>(null);
  const [message, setMessage] = useState("");
  const reason = server.status !== "stopped" ? "Arrêtez le serveur pour importer ou changer de carte."
    : dirty ? "Enregistrez vos changements avant de changer de carte."
    : data?.busy ? "Opération en cours sur les mondes du serveur." : "";
  const locked = !data || isError || Boolean(reason);
  const playing = Boolean(view.live.last_phase && view.live.last_phase !== "waiting");
  const noSwitch = locked || playing || data.pregen_pending;
  const count = view.teams.length;
  const maps = (data?.worlds ?? []).filter((item) => item.name.toLowerCase() !== data?.current.toLowerCase()).map((item) => {
    const plan = view.plans.find((p) => p.world === item.name.toLowerCase() && p.teams === count);
    return { ...item, plan, score: plan ? Math.abs(plan.players - view.expected_players) : Infinity };
  }).sort((a,b) => a.score - b.score);
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex flex-wrap items-center justify-between gap-2">
          <span className="flex min-w-0 items-center gap-2 wrap-anywhere">
            <Map className="size-4 shrink-0 text-primary" aria-hidden />Carte · {view.world}
          </span>
          <Button size="sm" disabled={locked} onClick={() => { setMessage(""); setOperation({ kind: "import" }); }}>
            <Upload aria-hidden />Importer une carte
          </Button>
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        <p className="text-sm text-muted-foreground">{count >= 2
          ? `Les plans pour ${String(count)} équipes sont classés par nombre de joueurs, du plus proche au plus éloigné. Les positions suivent l’ordre des équipes.`
          : "Choisissez une répartition dans Équipes pour retrouver les cartes adaptées à votre groupe."}</p>
        {isError && <ErrorState title="Cartes indisponibles" error={error} onRetry={() => void refetch()} />}
        {message && <Notice tone="success">{message}</Notice>}
        {reason ? <Notice>{reason}</Notice> : playing ? <Notice>Terminez la partie enregistrée avant de changer de monde.</Notice>
          : data?.pregen_pending && <Notice>Terminez la pré-génération de la carte actuelle avant de changer de monde.</Notice>}
        {maps.length > 0 && (
          <ul className="divide-y rounded-lg border px-3">
            {maps.map(({name,plan,score}) => (
              <li key={name} className="flex flex-wrap items-center justify-between gap-2 py-3">
                <div className="min-w-0">
                  <p className="text-sm font-medium wrap-anywhere">{name}</p>
                  <p className={score === 0 ? "text-xs text-primary" : "text-xs text-muted-foreground"}>
                    {plan ? `${score === 0 ? "Même format" : "Plan enregistré"} · ${String(plan.players)} joueurs · ${String(count)} équipes`
                      : "Aucun plan pour cette répartition"}
                  </p>
                </div>
                <Button variant="outline" size="sm" disabled={noSwitch} onClick={() => {
                  if (data) setOperation({ kind: "select", target: name, current: data.current });
                }}>Choisir</Button>
              </li>
            ))}
          </ul>
        )}
        {data && operation && (
          <WorldDialog serverId={server.id} operation={operation} names={[data.current,...data.worlds.map((w) => w.name)]}
            disabled={operation.kind === "select" ? noSwitch : locked} onClose={() => { setOperation(null); }}
            onDone={(text) => { setMessage(text); setOperation(null); }} />
        )}
      </CardContent>
    </Card>
  );
}
