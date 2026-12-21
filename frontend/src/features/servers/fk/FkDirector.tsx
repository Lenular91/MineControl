import { Crosshair, LocateFixed, MapPin, PackageOpen, Radio, Users } from "lucide-react";
import { useState } from "react";

import {
  useFkChests, useFkJoin, useFkRoster,
  type FkOnlinePlayer, type FkView, type ServerItem, type TerrainQuery,
} from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { NativeSelect } from "@/components/ui/input";
import { FkChestDialog } from "./FkChestDialog";
import { FkMap, type PlayerPin } from "./FkMap";
import { COLOR_LABELS } from "./fkLabels";

interface Props {
  server: ServerItem;
  view: FkView;
  terrain: TerrainQuery;
  locked: boolean;
  dirty: boolean;
  events: () => void;
}

const dimensions: Record<string, string> = {
  "minecraft:overworld": "Surface",
  "minecraft:the_nether": "Nether",
  "minecraft:the_end": "End",
};

function showPosition({ location }: FkOnlinePlayer) {
  if (!location) return "Position indisponible";
  const { dimension, x, y, z } = location;
  return `${dimensions[dimension] ?? dimension} · X ${String(x)}  Y ${String(y)}  Z ${String(z)}`;
}

/** One place to see the action, inspect a chest and join an online player. */
export function FkDirector({ server, view, terrain, locked, dirty, events }: Props) {
  const [tracking, setTracking] = useState(false);
  const [teamFilter, setTeamFilter] = useState("");
  const [focus, setFocus] = useState<{ name: string; x: number; z: number; radius: number } | null>(null);
  const [opened, setOpened] = useState<string | null>(null);
  const running = server.status === "running" && !locked;
  const roster = useFkRoster(server, tracking, running);
  const join = useFkJoin(server.id);
  const chests = useFkChests(server);
  const listed = chests.isError ? [] : chests.data ?? [];
  const current = listed.find(c => c.key === opened);
  const snapshot = running && !roster.isError && !roster.isStale ? roster.data : undefined;
  const online = snapshot?.players;
  const master = view.game_master?.toLowerCase();
  const canJoin = !dirty && !!master && online?.some(p => p.name.toLowerCase() === master);
  const members = new Map(view.teams.flatMap(team =>
    (team.players ?? []).map(name => [name.toLowerCase(), team] as const)));
  const rows = (online ?? []).filter(p => !teamFilter || members.get(p.name.toLowerCase())?.name === teamFilter)
    .map(p => {
      const team = members.get(p.name.toLowerCase());
      const isMaster = p.name.toLowerCase() === master;
      return {
        ...p, team: isMaster ? (team ? `Maître du jeu · ${team.name}` : "Maître du jeu") : team?.name ?? "Hors équipe",
        color: team ? COLOR_LABELS[team.color]?.swatch ?? "white" : "white", isMaster,
      };
    });
  const pins: PlayerPin[] = rows.flatMap(({ name, color, location }) =>
    tracking && location?.dimension === "minecraft:overworld"
      ? [{ name, color, x: location.x, z: location.z, active: name === focus?.name }]
      : []);
  const inspect = (name: string) => {
    const player = pins.find(pin => pin.name === name);
    if (player) setFocus({ name, x: player.x, z: player.z, radius: 24 });
  };
  const hint = !master ? "Choisissez votre pseudo dans Équipes pour rejoindre un joueur."
    : dirty ? "Enregistrez les équipes avant de vous téléporter."
    : !canJoin && online ? `Connectez ${view.game_master ?? ""} pour rejoindre un joueur.` : null;
  return (
    <section className="space-y-3 rounded-xl border bg-card p-3 text-sm @min-[40rem]/fk:p-4" aria-label="Poste du maître du jeu">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 font-semibold">
          <Radio className="size-4 text-primary" aria-hidden />Maître du jeu
        </h3>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="outline" type="button" onClick={events}>
            <PackageOpen />Coffres{chests.data && !chests.isError ? ` (${String(listed.length)})` : ""}
          </Button>
          <Button size="sm" type="button" variant={tracking ? "secondary" : "default"} aria-pressed={tracking}
            disabled={!running || (!tracking && !snapshot?.supported)}
            onClick={() => { setTracking(!tracking); setFocus(null); }}>
            <LocateFixed />{tracking ? "Arrêter le suivi" : "Suivre en direct"}
          </Button>
        </div>
      </div>
      <div className="grid min-w-0 items-start gap-4 @min-[46rem]/fk:grid-cols-[minmax(0,1.3fr)_minmax(19rem,1fr)]">
        <div className="min-w-0 space-y-2">
          <FkMap world={{ serverId: server.id, running }} terrain={terrain} view={view} teams={view.teams} label="Carte des joueurs et des coffres"
            choose={undefined} focus={focus} players={pins} inspect={inspect}
            markers={listed.map(c => ({ key: c.key, x: c.x, z: c.z, label: c.name }))} pick={setOpened} />
          <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
            {view.teams.map((team, i) => <span key={team.name} className="flex items-center gap-1.5">
              <span className="grid size-5 place-content-center rounded border-2 bg-background text-foreground"
                style={{ borderColor: COLOR_LABELS[team.color]?.swatch }}>{i+1}</span>{team.name}
            </span>)}
          </div>
        </div>
        <div className="min-w-0 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h4 className="flex items-center gap-2 font-medium">
              <Users className="size-4 text-primary" aria-hidden />Connectés{online ? ` · ${String(online.length)}` : ""}
            </h4>
            {view.teams.length > 0 && <NativeSelect className="max-w-full" aria-label="Filtrer les joueurs par équipe"
              value={teamFilter} onChange={e => { setTeamFilter(e.target.value); setFocus(null); }}>
              <option value="">Tous les joueurs</option>
              {view.teams.map(team => <option key={team.name}>{team.name}</option>)}
            </NativeSelect>}
          </div>
          {!running ? <p className="text-muted-foreground">Le suivi sera disponible quand le serveur sera prêt.</p>
            : roster.isError ? <ErrorState title="Joueurs indisponibles" error={roster.error} onRetry={() => void roster.refetch()} />
            : !snapshot ? <p className="text-muted-foreground">Actualisation des joueurs…</p>
            : <>
              <p className="text-xs leading-relaxed text-muted-foreground">
                {!snapshot.supported ? "Positions à partir de Java 1.16. Vous pouvez toujours rejoindre un joueur."
                  : tracking ? "Relevé toutes les 3 secondes. Seuls les joueurs du monde principal apparaissent sur la carte."
                  : "Le suivi interroge le serveur toutes les 3 secondes. Les coordonnées apparaîtront dans la console et les journaux."}
              </p>
              {!online ? <p className="text-warning">Liste des joueurs indisponible.</p>
                : !rows.length ? <p className="text-muted-foreground">{teamFilter ? "Aucun membre connecté." : "Aucun joueur connecté."}</p>
                : <ul className="max-h-[28rem] divide-y overflow-y-auto rounded-lg border bg-background/40">
                  {rows.map(p => (
                    <li key={p.name} className="flex flex-wrap items-center gap-x-2 gap-y-1 p-2.5 data-[active=true]:bg-primary/10"
                      data-active={pins.some(pin => pin.name === p.name && pin.active)}>
                      <div className="min-w-0 flex-1 basis-32">
                        <p className="flex flex-wrap items-center gap-x-2">
                          <span className="size-2.5 rounded-full border border-white/40" style={{ backgroundColor: p.color }} />
                          <strong className="font-medium">{p.name}</strong>
                          <span className="text-xs text-muted-foreground">{p.team}</span>
                        </p>
                      </div>
                      <div className="flex flex-wrap gap-1">
                        {tracking && p.location?.dimension === "minecraft:overworld" &&
                          <Button type="button" size="icon-sm" variant="ghost" aria-label={`Centrer sur ${p.name}`}
                            title="Centrer la carte" onClick={() => { inspect(p.name); }}><Crosshair /></Button>}
                        {!p.isMaster && <Button type="button" size="sm" variant="outline" disabled={!canJoin || join.isPending}
                          aria-label={`Rejoindre ${p.name}`} onClick={() => { join.mutate(p.name); }}><MapPin />Rejoindre</Button>}
                      </div>
                      {tracking && <p className="w-full font-mono text-xs text-muted-foreground">{showPosition(p)}</p>}
                    </li>
                  ))}
                </ul>}
              {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
            </>}
          {join.isError && <ErrorState title="Téléportation refusée" error={join.error} />}
          {join.isSuccess && <p role="status" className="text-xs text-primary">Téléportation vers {join.variables} demandée.</p>}
        </div>
      </div>
      {current && <FkChestDialog server={server} view={view} chest={current} onClose={() => { setOpened(null); }} />}
    </section>
  );
}
