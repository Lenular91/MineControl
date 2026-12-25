import { useMutation } from "@tanstack/react-query";
import { MapPin, PackageOpen } from "lucide-react";
import { useState } from "react";
import { sendJson } from "@/api/client";
import { useFkChests, useFkChestTp, type FkChest, type FkView, type ServerItem, type TerrainQuery } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { FkChestDialog } from "./FkChestDialog";
import { FkMap } from "./FkMap";
import { FkSpots } from "./FkSpots";
import { lockName } from "./fkHanami";

interface Props { server: ServerItem; view: FkView; dirty: boolean; terrain: TerrainQuery }
interface Lock { day: number; seconds: number; name: string }

const STATES: Record<string, string> = { LOCKED: "Verrouillé", UNLOCKED: "Crocheté", UNLOCKING: "En cours", UNKNOWN: "État inconnu" };

/** Lock chests: declared in game through the game master's chat link, then
 * read from the plugin's save to show them on the map and edit their items. */
export function FkChests({ server, view, dirty, terrain }: Props) {
  const path = `/api/v1/servers/${server.id}/fk` as const;
  const canSend = server.running && !!view.game_master && !dirty;
  const chests = useFkChests(server);
  const [name, setName] = useState("CoffreJour2");
  const [opened, setOpened] = useState<string | null>(null);
  const list = chests.data ?? [];
  const current = list.find(chest => chest.key === opened);
  return <section className="min-w-0 space-y-3 rounded-xl border bg-card p-4 text-sm">
    <h3 className="flex items-center gap-2 font-semibold"><PackageOpen size={18} className="text-primary" />Coffres à crocheter</h3>
    {!canSend && <p className="text-xs text-muted-foreground">Enregistrez le maître du jeu dans Équipes et connectez-le au serveur pour envoyer des commandes.</p>}
    <LockForm path={path} canSend={canSend} name={name} setName={setName} />
    <FkSpots server={server} world={view.world} chests={list} canSend={canSend} choose={place => { setName(lockName(place)); }} />
    <div className="grid gap-4 @min-[48rem]/fk:grid-cols-2">
      <FkMap world={{ serverId: server.id, running: server.status === "running" }} terrain={terrain} view={view} teams={view.teams} label="Carte des coffres à crocheter" choose={undefined}
        markers={list.map(chest => ({ key: chest.key, x: chest.x, z: chest.z, label: chest.name }))} pick={setOpened} />
      <div className="min-w-0 space-y-2">
        <h4 className="font-medium">Coffres déclarés</h4>
        {chests.isPending ? <p className="text-muted-foreground">Lecture de la sauvegarde du plugin…</p>
          : chests.isError ? <ErrorState title="Liste indisponible" error={chests.error} />
          : list.length === 0 ? <p className="text-muted-foreground">Aucun coffre pour l’instant. Un coffre créé en jeu apparaît ici dès que le plugin le confirme.</p>
          : <ul className="space-y-2">{list.map(chest =>
            <ChestRow key={chest.key} server={server} view={view} chest={chest} open={() => { setOpened(chest.key); }} />)}</ul>}
      </div>
    </div>
    {current && <FkChestDialog server={server} view={view} chest={current} onClose={() => { setOpened(null); }} />}
  </section>;
}

function ChestRow({ server, view, chest, open }: { server: ServerItem; view: FkView; chest: FkChest; open: () => void }) {
  const tp = useFkChestTp(server.id, chest.key);
  const state = STATES[chest.state];
  return <li className="space-y-2 rounded-lg border p-3">
    <div className="flex flex-wrap items-center gap-2">
      <span className="min-w-0 flex-1 font-mono text-xs wrap-anywhere">{chest.name} · jour {chest.day} · {chest.seconds} s · {chest.x} {chest.y} {chest.z}</span>
      {state && <Badge variant="outline">{state}</Badge>}
    </div>
    <div className="flex flex-wrap gap-2">
      <Button type="button" size="sm" aria-label={`Ouvrir ${chest.name}`} onClick={open}><PackageOpen />Ouvrir</Button>
      <Button type="button" size="sm" variant="outline" aria-label={`Se téléporter à ${chest.name}`}
        disabled={!server.running || !view.game_master || tp.isPending} onClick={() => { tp.mutate(); }}><MapPin />Se téléporter</Button>
    </div>
    {tp.isSuccess && <p role="status" className="text-xs text-muted-foreground">Téléportation demandée pour {view.game_master}.</p>}
    {tp.error && <ErrorState title="Téléportation impossible" error={tp.error} />}
  </li>;
}

function LockForm({ path, canSend, name, setName }: { path: `/api/${string}`; canSend: boolean; name: string; setName: (name: string) => void }) {
  const [day, setDay] = useState("2");
  const [seconds, setSeconds] = useState("30");
  const send = useMutation({ mutationFn: (body: Lock) => sendJson("POST", `${path}/locks`, body) });
  const valid = /^[a-zA-Z0-9_-]{1,32}$/.test(name) && Number.isInteger(Number(day)) && Number(day) >= 1 && Number(day) <= 99
    && Number.isInteger(Number(seconds)) && Number(seconds) >= 1 && Number(seconds) <= 3600;
  return <>
    <p>Posez un coffre simple et visez-le en jeu. Cliquez ensuite sur le lien reçu dans le chat du maître du jeu ou saisissez la commande directement.</p>
    <div className="flex flex-wrap items-end gap-3">
      <label className="grid min-w-0 flex-1 gap-1">Nom du coffre<Input className="min-w-36" value={name} maxLength={32} onChange={e => { setName(e.target.value); }} /></label>
      <label className="grid gap-1">Jour d’ouverture<Input type="number" className="w-28" min={1} max={99} value={day} onChange={e => { setDay(e.target.value); }} /></label>
      <label className="grid gap-1">Crochetage (s)<Input type="number" className="w-28" min={1} max={3600} value={seconds} onChange={e => { setSeconds(e.target.value); }} /></label>
      <Button disabled={!canSend || !valid || send.isPending} onClick={() => { send.mutate({ day: Number(day), seconds: Number(seconds), name }); }}>Envoyer le lien</Button>
    </div>
    {valid ? <code className="block rounded-md bg-muted p-2 text-xs wrap-anywhere">/fk chests add {day} {seconds} {name}</code>
      : <p role="alert">Nom sans espaces ni accents, jour de 1 à 99 et durée de 1 à 3 600 secondes.</p>}
    {send.isSuccess && <p role="status">Lien envoyé pour {send.variables.name}. Visez le coffre avant de cliquer.</p>}
    {send.error && <ErrorState title="Envoi impossible" error={send.error} />}
  </>;
}
