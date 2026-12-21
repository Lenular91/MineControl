import { useMutation } from "@tanstack/react-query";
import { PackageOpen } from "lucide-react";
import { useState } from "react";
import { sendJson } from "@/api/client";
import type { FkView, ServerItem } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

interface Props { server: ServerItem; view: FkView; dirty: boolean }
interface Lock { day: number; seconds: number; name: string }

/** Lock chests: declare one in game through the game master's chat link. */
export function FkChests({ server, view, dirty }: Props) {
  const path = `/api/v1/servers/${server.id}/fk` as const;
  const canSend = server.running && !!view.game_master && !dirty;
  return <section className="min-w-0 space-y-3 rounded-xl border bg-card p-4 text-sm">
    <h3 className="flex items-center gap-2 font-semibold"><PackageOpen size={18} className="text-primary" />Coffres à crocheter</h3>
    {!canSend && <p className="text-xs text-muted-foreground">Enregistrez le maître du jeu dans Équipes et connectez-le au serveur pour envoyer des commandes.</p>}
    <LockForm path={path} canSend={canSend} />
  </section>;
}

function LockForm({ path, canSend }: { path: `/api/${string}`; canSend: boolean }) {
  const [name, setName] = useState("CoffreJour2");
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
