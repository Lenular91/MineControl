import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Crosshair, LocateFixed, PackageOpen } from "lucide-react";
import { useState } from "react";
import { getJson, sendJson } from "@/api/client";
import { type FkView, type ServerItem, type TerrainQuery, useServerPlayers } from "@/api/queries";
import type { components } from "@/api/schema";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { FkMap } from "./FkMap";
import { FkInventory } from "./FkInventory";

type Schemas = components["schemas"];
interface Props {
  server: ServerItem;
  view: FkView;
  terrain: TerrainQuery;
  events: boolean;
  dirty: boolean;
}

export function FkSteward({server, view, terrain, events, dirty}: Props) {
  const path = `/api/v1/servers/${server.id}/fk` as const;
  const cache = useQueryClient();
  const moduleKey = ["fk-module",server.id,server.status];
  const adapter = useQuery({
    queryKey: moduleKey,
    queryFn: ({signal}) => getJson<Schemas["Module"]>(`${path}/module`, signal),
    retry: false,
  });
  const enable = useMutation({
    mutationFn: () => sendJson<Schemas["Module"]>("POST", `${path}/module`),
    onSuccess: data => { cache.setQueryData(moduleKey,data); },
  });
  const live = server.running && !!adapter.data?.installed && !adapter.error;
  const poll = useQuery({
    queryKey: ["fk-scan",server.id,view.world],
    queryFn: () => sendJson<Schemas["Scan"]>("POST", `${path}/scan`),
    enabled: live,
    retry: false,
    refetchInterval: query => query.state.error ? false : 3000,
    gcTime: 0,
  });
  const data = live && !poll.error && poll.isFetchedAfterMount ? poll.data : undefined;
  const canSend = server.running && !!view.game_master && !dirty;
  return <section className="min-w-0 space-y-3 rounded-xl border bg-card p-4 text-sm">
    <h3 className="flex items-center gap-2 font-semibold">
      {events ? <PackageOpen size={18} className="text-primary" /> : <LocateFixed size={18} className="text-primary" />}
      {events ? "Coffres à crocheter" : "Position des joueurs"}
    </h3>
    {adapter.error && <ErrorState title="Module de suivi indisponible" error={adapter.error} />}
    {adapter.data && !adapter.data.installed && <div className="space-y-2 rounded-lg border p-3">
      <p>Le module Paper facultatif MineControlFK transmet les positions et les inventaires des coffres repérés au journal du serveur.</p>
      {!adapter.data.supported ? <p>Disponible à partir de Paper 1.18.</p>
        : !adapter.data.built ? <p>Relancez MineControl avec un JDK 17 ou plus récent pour compiler le module.</p>
        : server.status !== "stopped" ? <p>Arrêtez le serveur pour installer le module.</p>
        : <Button size="sm" variant="outline" disabled={enable.isPending} onClick={() => { enable.mutate(); }}>Installer MineControlFK</Button>}
      {enable.error && <ErrorState title="Installation impossible" error={enable.error} />}
    </div>}
    {!server.running && adapter.data?.installed && <p>Module installé. Démarrez Paper pour obtenir les données en jeu.</p>}
    {live && poll.error && <ErrorState title="Suivi interrompu" error={poll.error} onRetry={() => void poll.refetch()} />}
    {live && poll.isFetching && !data && <p role="status">Lecture du serveur…</p>}
    {!canSend && <p className="text-xs text-muted-foreground">Enregistrez le maître du jeu dans Équipes et connectez-le au serveur pour envoyer des commandes.</p>}
    {events
      ? <Locks items={adapter.data?.items ?? {}} path={path} canSend={canSend} data={data} />
      : <Positions path={path} canSend={canSend} data={data} server={server} view={view} terrain={terrain} />}
  </section>;
}

interface Controls { path: `/api/${string}`; canSend: boolean; data: Schemas["Scan"] | undefined }

function Positions({path, canSend, data, server, view, terrain}: Controls & Pick<Props,"server"|"view"|"terrain">) {
  const list = useServerPlayers(server.id);
  const online = data?.players.map(p => p.name) ?? (server.running && !list.error ? list.data?.online?.names : undefined);
  const [focus,setFocus] = useState<{x:number; z:number; radius:number} | null>(null);
  const tp = useMutation({mutationFn: (player: string) => sendJson("POST", `${path}/tp`, {player})});
  return <div className="grid items-start gap-3 @min-[40rem]/fk:grid-cols-[minmax(0,1.5fr)_minmax(15rem,1fr)]">
    <FkMap terrain={terrain} view={view} label="Carte des joueurs" players={data?.players.filter(p => p.dimension === "main") ?? []}
      teams={view.teams} focus={focus} choose={undefined} />
    <div className="space-y-2">
      {data && <p className="text-xs text-muted-foreground">Positions toutes les 3 secondes sur le terrain sauvegardé. Seul le monde principal est dessiné.</p>}
      {online?.length === 0 && <p>Aucun joueur connecté.</p>}
      <div className="max-h-96 divide-y overflow-auto">
        {online?.map(name => {
          const p = data?.players.find(item => item.name === name);
          return <div key={name} className="flex flex-wrap items-center justify-between gap-2 py-2">
            <div className="min-w-0 flex-1">
              <strong className="wrap-anywhere">{name}</strong>
              {p && <p className="text-xs text-muted-foreground tabular-nums">{p.dimension === "main" ? "" : p.dimension} {p.x} · {p.y} · {p.z}</p>}
            </div>
            {p?.dimension === "main" && <Button variant="outline" size="icon-sm" aria-label={`Centrer sur ${name}`}
              onClick={() => { setFocus({x:p.x,z:p.z,radius:20}); }}><Crosshair /></Button>}
            {name.toLowerCase() !== view.game_master?.toLowerCase() && <Button size="sm" variant="outline" disabled={!canSend || tp.isPending}
              aria-label={`Téléporter le maître du jeu vers ${name}`} onClick={() => { tp.mutate(name); }}>Rejoindre</Button>}
          </div>;
        })}
      </div>
      {tp.isSuccess && <p role="status">Téléportation demandée vers {tp.variables}.</p>}
      {tp.error && <ErrorState title="Téléportation impossible" error={tp.error} />}
    </div>
  </div>;
}

function Locks({path,canSend,data,items}: Controls & {items: Record<string,number>}) {
  const [name,setName] = useState("CoffreJour2");
  const [day,setDay] = useState("2");
  const [seconds,setSeconds] = useState("30");
  const [current,setCurrent] = useState("");
  const send = useMutation({mutationFn: (body: Schemas["Lock"]) => sendJson("POST", `${path}/locks`, body)});
  const valid = /^[a-zA-Z0-9_-]{1,32}$/.test(name) && Number.isInteger(Number(day)) && Number(day) >= 1 && Number(day) <= 99
    && Number.isInteger(Number(seconds)) && Number(seconds) >= 1 && Number(seconds) <= 3600;
  const open = data?.chests.find(c => c.id === current);
  return <>
    <p>Posez un coffre simple et visez-le en jeu. Cliquez ensuite sur le lien reçu dans le chat du maître du jeu ou saisissez la commande directement.</p>
    <div className="flex flex-wrap items-end gap-3">
      <label className="grid min-w-0 flex-1 gap-1">Nom du coffre<Input className="min-w-36" value={name} maxLength={32} onChange={e => { setName(e.target.value); }} /></label>
      <label className="grid gap-1">Jour d’ouverture<Input type="number" className="w-28" min={1} max={99} value={day} onChange={e => { setDay(e.target.value); }} /></label>
      <label className="grid gap-1">Crochetage (s)<Input type="number" className="w-28" min={1} max={3600} value={seconds} onChange={e => { setSeconds(e.target.value); }} /></label>
      <Button disabled={!canSend || !valid || send.isPending} onClick={() => { send.mutate({day:Number(day),seconds:Number(seconds),name}); }}>Envoyer le lien</Button>
    </div>
    {valid ? <code className="block rounded-md bg-muted p-2 text-xs wrap-anywhere">/fk chests add {day} {seconds} {name}</code>
      : <p role="alert">Nom sans espaces ni accents, jour de 1 à 99 et durée de 1 à 3 600 secondes.</p>}
    {send.isSuccess && <p role="status">Lien envoyé pour {send.variables.name}. Visez le coffre avant de cliquer.</p>}
    {send.error && <ErrorState title="Envoi impossible" error={send.error} />}
    {data && <div className="space-y-2 border-t pt-3">
      <h4 className="font-medium">Commandes détectées dans le monde principal ({data.chests.length})</h4>
      <p className="text-xs text-muted-foreground">Le module repère le coffre visé par un opérateur. Vérifiez la réponse de FallenKingdom dans le chat avant de le remplir.</p>
      {data.chests.map(c => <div key={c.id} className="flex flex-wrap items-center justify-between gap-2 rounded-md border p-2">
        <div><strong className="wrap-anywhere">{c.name}</strong> · Jour {c.day} · {c.seconds} s
          <p className="text-xs text-muted-foreground">{c.x} · {c.y} · {c.z} · {c.owner}</p>
        </div>
        <Button size="sm" aria-pressed={current === c.id} variant="outline" onClick={() => { setCurrent(current === c.id ? "" : c.id); }}>
          {current === c.id ? "Fermer" : "Ouvrir le coffre"}</Button>
      </div>)}
    </div>}
    {open && <FkInventory items={items} key={open.id} path={`${path}/locks/${open.id}`} title={open.name} />}
  </>;
}
