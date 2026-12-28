import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ArchiveRestore, Download, ExternalLink, Save } from "lucide-react";
import { useState } from "react";
import { sendJson } from "@/api/client";
import { type FkView, type ServerItem, useFkPlayers } from "@/api/queries";
import { useServerBackups, useCreateBackup, useRestoreBackup } from "@/api/queries/backups";
import { useFkGuard } from "@/api/queries/fallenKingdom";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Input, NativeSelect } from "@/components/ui/input";
import { isActive } from "../backups/backupLabels";
import { JobStatus } from "../backups/BackupParts";
import { authorMaps, hanami, supportsOldschool } from "../create/fkFormat";
import { fkBorderSide } from "../create/form";
import { FkHanamiCard } from "./FkHanamiCard";

interface Props { server: ServerItem; view: FkView; dirty: boolean; underway: boolean }

export function FkCatalog({ server, view, dirty, underway }: Props) {
  const update = useFkPlayers(server.id);
  const [size, setSize] = useState(String(view.expected_players));
  const [teams, setTeams] = useState(String(view.target_teams ?? Math.max(2, view.teams.length)));
  const count = Number(teams);
  const n = Number(size);
  const valid = Number.isInteger(n) && n >= 2 && n <= 40 && Number.isInteger(count) && count >= 2 && count <= Math.min(n, 10);
  const changed = n !== view.expected_players || count !== view.target_teams;
  const options = authorMaps.filter(map => map.bases >= count &&
    (map.id !== "oldschool" || (supportsOldschool(server.minecraft_version) && n === 6)));
  const guard = useFkGuard(server.id);
  const cache = useQueryClient();
  const backups = useServerBackups(server.id);
  const create = useCreateBackup(server.id);
  const restore = useRestoreBackup(server.id);
  const [label, setLabel] = useState("");
  const [backupId, setBackupId] = useState("");
  const [confirm, setConfirm] = useState("");
  const [reset, setReset] = useState(false);
  const install = useMutation({
    mutationFn: (source: string) => sendJson<{ name: string }>("POST", `/api/v1/servers/${server.id}/worlds/fk-install`,
      { source, expected: view.world, confirm: source === "original" ? confirm : null }),
    onSuccess: async () => {
      setReset(false);
      await Promise.all(["fallen-kingdom", "server-worlds", "fk-terrain"].map(key =>
        cache.invalidateQueries({ queryKey: [key, server.id] })));
    },
  });
  const job = backups.data?.job;
  const busy = dirty || isActive(job) || create.isPending || restore.isPending || install.isPending || update.isPending;
  const stopped = server.status === "stopped";
  const blocked = busy || !stopped || underway;
  return <>
    <section className="space-y-4 rounded-xl border bg-card p-4">
      <h3 className="font-semibold">Format de la partie</h3>
      <div className="flex flex-wrap items-end gap-3">
        <label className="grid gap-1 text-sm">Joueurs prévus
          <Input className="w-32" type="number" min={2} max={40} value={size} onChange={e => { setSize(e.target.value); }} />
        </label>
        <label className="grid gap-1 text-sm">Nombre d’équipes
          <Input className="w-32" type="number" min={2} max={Math.min(10,n)} value={teams} onChange={e => { setTeams(e.target.value); }} />
        </label>
        <Button disabled={!changed || !valid || busy || underway}
          onClick={() => { update.mutate({ expected_players: n, teams: count }); }}>Valider le format</Button>
      </div>
      {!valid ? <p role="alert" className="text-sm text-warning">Prévoyez 2 à 40 joueurs et 2 à 10 équipes, avec au moins un joueur par équipe.</p>
        : <p className="text-sm text-muted-foreground">{Math.floor(n/count)}{n%count ? ` à ${String(Math.ceil(n/count))}` : ""} joueur{n === count ? "" : "s"} par équipe · Maître du jeu en plus · Monde généré de {fkBorderSide(n)} blocs de côté si vous gardez le monde par défaut.</p>}
      {update.error && <ErrorState title="Format non enregistré" error={update.error} />}
      {valid && <>
        <div className="border-t pt-3">
          <h4 className="text-sm font-medium">Cartes pour {count} équipes</h4>
          <p className="text-xs text-muted-foreground">D’après les bases disponibles. Rien ne s’installe sans votre clic.
            {changed ? " Validez le format pour installer." : !stopped ? " Arrêtez le serveur pour installer." : " L’installation active un nouveau monde et conserve le précédent."}</p>
        </div>
        {hanami.bases >= count && <FkHanamiCard version={server.minecraft_version} teams={count}
          disabled={blocked || changed || view.teams.length > hanami.bases} installing={install.isPending && install.variables === hanami.id}
          install={() => { install.mutate(hanami.id); }} />}
        {options.length > 0 && <p className="text-xs text-muted-foreground">Autres cartes, à télécharger chez leurs auteurs. Vérifiez la version et la taille sur leur fiche.</p>}
        <div className="grid gap-2 @min-[38rem]/fk:grid-cols-2 @min-[60rem]/fk:grid-cols-3">
          {options.map(map => <article key={map.id} className="flex flex-col gap-2 rounded-lg border bg-muted/15 p-3 text-sm">
            <div><p className="text-xs font-medium text-primary">{map.bases} bases · {map.bases === count ? "Format exact" : `${String(map.bases-count)} en réserve`}</p>
              <h4 className="mt-1 font-semibold">{map.name}</h4>
              <p className="text-xs text-muted-foreground">{map.theme} · {map.author}</p>
            </div>
            <div className="mt-auto flex flex-wrap items-center gap-2">
              {["gfight","fk10","oldschool"].includes(map.id) &&
                <Button size="sm" variant="outline" aria-label={`Installer ${map.name}`}
                  disabled={blocked || changed || view.teams.length > map.bases}
                  onClick={() => { install.mutate(map.id); }}><Download />{install.isPending && install.variables === map.id ? "Installation…" : "Installer"}</Button>}
              <a className="inline-flex items-center gap-1 text-xs text-primary underline" href={map.url} target="_blank" rel="noopener noreferrer">Site de l’auteur <ExternalLink size={12}/></a>
            </div>
          </article>)}
        </div>
        <p className="text-xs text-muted-foreground">Sans bouton ou si le téléchargement échoue, récupérez la carte chez l’auteur puis importez le dossier du monde en ZIP ci-dessous.</p>
      </>}
      {install.error && <ErrorState title="Opération sur la carte impossible" error={install.error} />}
      {install.isSuccess && install.variables === "reference" && <p role="status">Terrain de référence enregistré.</p>}
    </section>
    <section className="space-y-1 rounded-xl border bg-card p-4 text-sm">
      <label className="flex items-center gap-2 font-medium">
        <input type="checkbox" className="size-4" checked={guard.isPending ? guard.variables : view.guarded}
          aria-busy={guard.isPending} disabled={guard.isPending} onChange={e => { guard.mutate(e.target.checked); }} />
        Protéger la carte avant la partie
      </label>
      <p className="text-muted-foreground">Avant le lancement et après l’arrêt de la partie, les joueurs ne peuvent rien casser ni poser : ils passent en mode aventure, même ceux qui étaient en créatif. {view.game_master
        ? <>Seul le maître du jeu, <strong>{view.game_master}</strong>, garde son mode.</>
        : "Choisissez un maître du jeu dans Équipes : lui seul pourra préparer la carte."} Au lancement, tout redevient normal.</p>
      {guard.error && <ErrorState title="Protection non modifiée" error={guard.error} />}
    </section>
    <details className="space-y-3 rounded-xl border bg-card p-4 text-sm">
      <summary className="cursor-pointer font-medium">Sauvegarder, restaurer ou réinitialiser</summary>
      <p className="text-muted-foreground">Un point de reprise sauvegarde tout le serveur, y compris les mondes, les équipes, les règles et les bases enregistrées. Pour figer une partie, arrêtez le serveur avant la sauvegarde.</p>
      <div className="flex flex-wrap gap-2">
        <Input className="min-w-40 flex-1" aria-label="Nom de la sauvegarde" value={label} maxLength={48} placeholder="Bases et équipes prêtes" onChange={e => { setLabel(e.target.value); }} />
        <Button disabled={busy || !label.trim()} onClick={() => { create.mutate(label.trim()); }}><Save />Sauvegarder la partie</Button>
      </div>
      {job?.operation === "backup" && <JobStatus job={job} />}
      {create.error && <ErrorState title="Sauvegarde impossible" error={create.error} />}
      {backups.error && <ErrorState title="Sauvegardes indisponibles" error={backups.error} />}
      <NativeSelect aria-label="Point de reprise" value={backupId} onChange={e => { setBackupId(e.target.value); setReset(false); setConfirm(""); }}>
        <option value="">Choisir une sauvegarde du serveur</option>
        {backups.data?.items.map(b => <option value={b.id} key={b.id}>{b.label ?? b.kind} · {new Date(b.created_at).toLocaleString("fr-FR")}</option>)}
      </NativeSelect>
      <div className="space-y-2 border-t pt-3">
        <p className="text-muted-foreground">{view.original ? "La carte d’origine ouvre une copie intacte du ZIP, sans supprimer le monde actuel. Les paramètres du serveur et les données du plugin sont conservés." : "Après avoir généré votre monde, vous pouvez définir son terrain actuel comme référence pour les remises à zéro. Cette référence ne sera pas remplacée."}</p>
        {!view.original && <Button variant="outline" disabled={blocked}
          onClick={() => { install.mutate("reference"); }}>Mémoriser le terrain actuel</Button>}
        {view.original && <Button variant="outline" disabled={blocked} onClick={() => { setReset(true); setBackupId(""); setConfirm(""); }}>Reprendre la carte d’origine</Button>}
        {!stopped && <p>Arrêtez le serveur pour restaurer une sauvegarde ou changer de carte.</p>}
      </div>
      {(reset || backupId) && <div className="space-y-2 rounded-lg border p-3">
        <p>{reset ? "Activer la copie du terrain d’origine" : "Remplacer tout le serveur par cette sauvegarde"} en recopiant <strong>{server.name}</strong>.</p>
        <Input aria-label="Confirmer le nom du serveur" value={confirm} onChange={e => { setConfirm(e.target.value); }} />
        <Button variant="destructive" disabled={busy || !stopped || (reset && underway) || confirm !== server.name}
          onClick={() => { if (reset) install.mutate("original"); else restore.mutate({backupId,confirm}); setConfirm(""); }}>
          <ArchiveRestore />{reset ? "Réinitialiser la carte" : "Restaurer le serveur"}</Button>
      </div>}
      {restore.error && <ErrorState title="Restauration impossible" error={restore.error} />}
    </details>
  </>;
}
