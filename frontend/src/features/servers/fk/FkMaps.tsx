import { ExternalLink, Map, Upload } from "lucide-react";
import { useState } from "react";

import type { FkView, ServerItem } from "@/api/queries";
import { useFkArena } from "@/api/queries/fallenKingdom";
import { Input } from "@/components/ui/input";
import { maps as catalog } from "../create/fkFormat";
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
  compact: boolean;
}

export function FkMaps({ server, view, dirty, compact }: Props) {
  const { data, isError, error, refetch } = useWorlds(server.id, server.status);
  const [operation, setOperation] = useState<Operation | null>(null);
  const [message, setMessage] = useState("");
  const reason = server.status !== "stopped" ? "Arrêtez le serveur pour importer ou changer de carte."
    : dirty ? "Enregistrez vos changements avant de changer de carte."
    : data?.busy ? "Opération en cours sur les mondes du serveur." : "";
  const locked = !data || isError || Boolean(reason);
  const playing = Boolean(view.live.last_phase && view.live.last_phase !== "waiting");
  const noSwitch = locked || playing || data.pregen_pending;
  const count = view.target_teams ?? view.teams.length;
  const maps = (data?.worlds ?? []).filter((item) => item.name.toLowerCase() !== data?.current.toLowerCase()).map((item) => {
    const plan = view.plans.find((p) => p.world === item.name.toLowerCase() && p.teams === count);
    const capacity = view.capacities[item.name.toLowerCase()];
    return { ...item, capacity, plan, score: plan ? Math.abs(plan.players - view.expected_players) : Infinity };
  }).sort((a,b) => {
    const rank = (capacity: number | undefined) => !capacity ? 2 : capacity < count ? 3 : capacity === count ? 0 : 1;
    return rank(a.capacity) - rank(b.capacity) || a.score - b.score;
  });
  return (
    <Card className="gap-2 py-4">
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
        {isError && <ErrorState title="Cartes indisponibles" error={error} onRetry={() => void refetch()} />}
        {message && <Notice tone="success">{message}</Notice>}
        <details open={!compact || Boolean(message)} className="space-y-3">
          <summary className="cursor-pointer text-sm font-medium text-primary">
            {view.arena ? `Terrain aménagé · ${String(view.arena.capacity)} bases · ${String(view.arena.side)} blocs` : "Changer de monde ou ajuster la bordure"}
          </summary>
          <Terrain server={server} view={view} disabled={noSwitch} />
          {reason ? <p className="text-xs text-muted-foreground">{reason}</p> : playing ? <Notice>Terminez la partie enregistrée avant de changer de monde.</Notice>
            : data?.pregen_pending && <Notice>Terminez la pré-génération de la carte actuelle avant de changer de monde.</Notice>}
          {maps.length > 0 && (
            <ul className="divide-y rounded-lg border px-3">
              {maps.map(({name,plan,score,capacity}) => (
                <li key={name} className="flex flex-wrap items-center justify-between gap-2 py-3">
                  <div className="min-w-0">
                    <p className="text-sm font-medium wrap-anywhere">{name}{capacity && <span className={capacity < count ? "text-warning" : "text-primary"}> · {capacity} bases{capacity < count ? " · insuffisant" : ""}</span>}</p>
                    <p className={score === 0 ? "text-xs text-primary" : "text-xs text-muted-foreground"}>
                      {plan ? `${score === 0 ? "Même format" : "Plan enregistré"} · ${String(plan.players)} joueurs · ${String(count)} équipes`
                        : "Aucun plan pour cette répartition"}
                    </p>
                  </div>
                  <Button variant="outline" size="sm" disabled={noSwitch || (capacity !== undefined && capacity < count)} onClick={() => {
                    if (data) setOperation({ kind: "select", target: name, current: data.current });
                  }}>Choisir</Button>
                </li>
              ))}
            </ul>
          )}
        </details>
        {data && operation && (
          <WorldDialog serverId={server.id} operation={operation} names={[data.current,...data.worlds.map((w) => w.name)]}
            disabled={operation.kind === "select" ? noSwitch : locked} onClose={() => { setOperation(null); }}
            onDone={(text) => { setMessage(text); setOperation(null); }} />
        )}
      </CardContent>
    </Card>
  );
}

const dimensions = [
  ["capacity", "Bases construites", 2, 10], ["side", "Côté en blocs", 100, 10000],
  ["x", "Centre X", -29990000, 29990000], ["z", "Centre Z", -29990000, 29990000],
] as const;

function Terrain({ server, view, disabled }: Omit<Props, "dirty" | "compact"> & { disabled: boolean }) {
  const update = useFkArena(server.id);
  const picked = catalog.find((item) => item.id === view.requested_map);
  const [values, setValues] = useState(() => {
    const area = view.arena ?? { capacity: picked?.bases ?? Math.max(view.target_teams ?? 2, view.teams.length), side: picked?.side ?? view.border_side, x: 0, z: 0 };
    return { capacity: String(area.capacity), side: String(area.side), x: String(area.x), z: String(area.z) };
  });
  const [verified, setVerified] = useState(false);
  const arena = { capacity: Number(values.capacity), x: Number(values.x), z: Number(values.z), side: Number(values.side) };
  const invalid = dimensions.some(([key,,min,max]) => !values[key] || !Number.isInteger(arena[key]) || arena[key] < min || arena[key] > max);
  return (
    <details open={Boolean(picked)} className="space-y-3 rounded-lg border bg-muted/15 p-3 text-sm">
      <summary className="cursor-pointer font-medium text-primary">
        {picked ? `Finaliser · ${picked.name}` : "Régler la bordure et le nombre de bases à la main"}
      </summary>
      {picked && <p>1. <a className="text-primary underline" href={picked.url} target="_blank" rel="noopener noreferrer">
        Fiche de {picked.author}<ExternalLink className="ml-1 inline size-3" /></a> · 2. Vérifiez que le monde actif est le bon. · 3. Confirmez le terrain.</p>}
      <p className="text-xs text-muted-foreground">Si la détection dans Bases convient, utilisez directement les bases proposées. Ces champs permettent de choisir une autre bordure ou de configurer une carte non reconnue.</p>
      <fieldset disabled={disabled || update.isPending} className="min-w-0 space-y-3">
        <div className="grid grid-cols-2 gap-2 @min-[36rem]/fk:grid-cols-4">
          {dimensions.map(([key,label,min,max]) => (
            <label key={key} className="space-y-1 text-xs">{label}
              <Input value={values[key]} type="number" min={min} max={max} onChange={(e) => {
                setValues({ ...values, [key]: e.target.value });
                setVerified(false);
              }} />
            </label>
          ))}
        </div>
        {invalid || arena.capacity < view.teams.length
          ? <p role="alert" className="text-xs text-warning">Prévoyez 2 à 10 bases, au moins une par équipe, et un côté de 100 à 10 000 blocs.</p>
          : <label className="flex items-center gap-2"><input type="checkbox" className="accent-primary" checked={verified} onChange={(e) => { setVerified(e.target.checked); }} />
            J’ai vérifié le monde « {view.world} » et sa bordure.</label>}
        <div className="flex flex-wrap gap-2">
          <Button size="sm" disabled={invalid || arena.capacity < view.teams.length || !verified}
            onClick={() => { update.mutate({ world: view.world, arena }); }}>Confirmer ce terrain</Button>
          {(picked ?? view.arena) && <Button variant="outline" size="sm"
            onClick={() => { update.mutate({ world: view.world, arena: null }); }}>Utiliser la bordure automatique</Button>}
        </div>
      </fieldset>
      {update.error && <ErrorState title="Terrain non enregistré" error={update.error} />}
    </details>
  );
}
