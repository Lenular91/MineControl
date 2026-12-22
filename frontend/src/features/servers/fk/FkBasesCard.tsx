import { Copy, Flag, Navigation, Save } from "lucide-react";
import { useId, useState } from "react";

import { useFkGoToBase, useFkTour, type TerrainQuery, type FkTeam, type FkView, type ServerItem } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { FkPlan } from "./FkPlan";
import { detectPlan } from "./fkDetection";
import { wallBlocks } from "./fkWalls";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import type { TeamsDraft } from "@/features/servers/fk/FallenKingdomTab";

function layoutIssue(teams: FkTeam[], side: number, x = 0, z = 0) {
  for (const [i, team] of teams.entries()) {
    if (!Number.isInteger(team.radius) || team.radius < 4 || team.radius > 200) return `${team.name} · choisissez un rayon de 4 à 200 blocs.`;
    if (Math.max(Math.abs(team.x - x), Math.abs(team.z - z)) + team.radius >= side / 2)
      return `${team.name} · la base touche ou dépasse la bordure.`;
    const overlap = teams.slice(0, i).find((other) =>
      Math.max(Math.abs(team.x - other.x), Math.abs(team.z - other.z)) <= team.radius + other.radius);
    if (overlap) return `Les bases ${team.name} et ${overlap.name} se chevauchent ou se touchent.`;
  }
  return "";
}

/** Each team's base: where it is, its size and wall; « Aller à la base » sets it in game. */
export function FkBasesCard({ server, view, draft, underway, terrain }: { terrain: TerrainQuery; server: ServerItem; view: FkView; draft: TeamsDraft; underway: boolean }) {
  const tour = useFkTour(server.id);
  const visit = view.tour;
  const visiting = visit?.state === "visiting";
  // A corrected radius or an exchanged site must survive reopening this screen.
  const [manual, setManual] = useState(() => view.teams.some(team => team.manual));
  const walls = wallBlocks(server.minecraft_version);
  const wallsId = useId();
  const plan = detectPlan(view, draft, terrain, manual, underway || visiting);
  const pending = plan.preview;
  const go = useFkGoToBase(server.id);
  const [sent, setSent] = useState<{ team: string; command: string } | null>(null);
  const [copied, setCopied] = useState(false);
  const running = server.status === "running";
  const issue = layoutIssue(draft.teams, view.border_side, view.arena?.x, view.arena?.z);
  const blocked = terrain.isFetching ? "Analyse en cours."
    : pending ? "Confirmez les bases proposées ou gardez votre plan avant de vous téléporter."
    : view.arena && draft.teams.some((t) => !t.manual) ? "Vérifiez tous les centres avant la pose."
    : view.requested_map ? "Confirmez la carte avant de placer les bases." : underway ? "La partie doit être terminée pour poser les bases." : !running
    ? "Démarrez le serveur pour poser les bases."
    : !draft.gameMaster
      ? "Choisissez d'abord le maître du jeu."
      : draft.dirty
        ? "Enregistrez d'abord les changements."
        : null;

  const change = (index: number, changes: Partial<FkTeam>) => {
    draft.setTeams(draft.teams.map((team, i) => (i === index ? { ...team, ...changes, manual: team.manual || !!changes.manual || "x" in changes || "z" in changes } : team)));
  };
  const integer = (text: string) => (text === "" || text === "-" ? 0 : Math.trunc(Number(text)) || 0);

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Flag className="size-4 text-primary" aria-hidden />
          Emplacements des bases
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <FkPlan plan={plan} manual={manual} setManual={setManual} serverId={server.id} terrain={terrain} view={view} stopped={server.status === "stopped"}
          locked={underway || visiting} draft={draft} />
        {!underway && draft.teams.length >= 2 && <div className="space-y-2 rounded-xl border bg-muted/20 p-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h4 className="text-sm font-semibold">Pose en jeu {visiting && `· ${String(visit.number)}/${String(visit.total)} · ${visit.team}`}</h4>
            <Button size="sm" variant={visiting ? "outline" : "secondary"}
              disabled={tour.isPending || (!visiting && (Boolean(blocked ?? issue) || draft.teams.some(t => !!t.block)))}
              onClick={() => { setSent(null); tour.mutate(visiting ? null : view.world); }}>
              <Navigation />{visiting ? "Arrêter le parcours" : "Parcourir les bases"}
            </Button>
          </div>
          <p className="text-sm text-muted-foreground">
            {visiting ? "Restez au centre, main vide. Cliquez sur le lien du chat pour passer à la base suivante. Si le lien ne fonctionne pas, arrêtez le parcours et utilisez la pose individuelle."
              : visit?.state === "finished" ? "Pour corriger un emplacement, utilisez la pose individuelle ci-dessous."
              : draft.teams.some(t => !!t.block) ? "Utilisez la pose individuelle pour les bases avec mur."
              : "Cliquez sur « Préparer » puis rejoignez la partie avec le compte du maître du jeu. MineControl vous téléporte à chaque centre. Cliquez une fois par base dans le chat, main vide."}
          </p>
          {visit?.state === "finished" && <p role="status" className="text-sm text-primary">Commandes de pose détectées. Vérifiez les réponses du plugin dans le chat avant de lancer.</p>}
          {visit?.state === "interrupted" && <p role="status" className="text-sm text-warning">Parcours interrompu. Vérifiez les bases restantes ou reprenez une par une.</p>}
          {!visiting && blocked && <p className="text-xs text-muted-foreground">{blocked}</p>}
          {tour.error && <ErrorState title="Parcours indisponible" error={tour.error} />}
        </div>}
        {issue && !pending && <p role="alert" className="text-sm text-destructive">{issue}</p>}
        {draft.error != null && <ErrorState title="Bases non enregistrées" error={draft.error} />}
        {draft.teams.length === 0 ? (
          <p className="text-sm text-muted-foreground">Les bases apparaissent avec les équipes.</p>
        ) : (
          <details open={!terrain.data && !terrain.isFetching} className="space-y-3">
            <summary className="cursor-pointer text-sm font-medium text-primary">Réglages manuels et pose individuelle</summary>
            <p className="text-xs text-muted-foreground">X et Z indiquent le centre au sol. Le rayon est la distance au bord. Pour une base de 31 × 31 blocs, indiquez 15.</p>
            {!view.arena && <>
              <p className="text-xs text-muted-foreground">
                Mur : le plugin pose seulement la première rangée de blocs sur le tour de la base, les joueurs montent la suite. Exemples pour Minecraft {server.minecraft_version} : {walls.slice(0, 4).join(", ")}.
              </p>
              <datalist id={wallsId}>{walls.map((block) => <option key={block} value={block} />)}</datalist>
            </>}
            <fieldset disabled={visiting || underway || pending || terrain.isFetching} className="min-w-0">
            <ul className="grid gap-3 @min-[44rem]/fk:grid-cols-2">
            {draft.teams.map((team, index) => (
              <li key={index} className="space-y-2 rounded-lg border p-3" aria-label={`Base de ${team.name}`}>
                <div className="flex items-center justify-between gap-2">
                  <span className="font-medium">{team.name}</span>
                  {view.arena && !team.manual && <Button size="sm" variant="outline" onClick={() => { change(index, { manual: true }); }}>Valider ce centre</Button>}
                  {team.manual && <Badge variant="outline">{view.arena ? "Centre choisi" : "Déplacée à la main"}</Badge>}
                </div>
                <div className="grid grid-cols-2 gap-2 text-xs text-muted-foreground">
                  <label className="space-y-1">X
                  <Input
                    aria-label={`X de la base ${team.name}`}
                    type="number"
                    value={String(team.x)}
                    onChange={(event) => {
                      change(index, { x: integer(event.target.value) });
                    }}
                  /></label>
                  <label className="space-y-1">Z
                  <Input
                    aria-label={`Z de la base ${team.name}`}
                    type="number"
                    value={String(team.z)}
                    onChange={(event) => {
                      change(index, { z: integer(event.target.value) });
                    }}
                  /></label>
                  <label className="space-y-1">Rayon
                  <Input
                    aria-label={`Rayon de la base ${team.name}`}
                    type="number"
                    min={4}
                    max={200}
                    value={String(team.radius)}
                    onChange={(event) => {
                      change(index, { radius: integer(event.target.value) });
                    }}
                  /></label>
                  {!view.arena && <label className="space-y-1">Bloc du mur
                  <Input
                    aria-label={`Bloc du mur de ${team.name}`}
                    placeholder="Aucun mur"
                    maxLength={40}
                    list={wallsId}
                    value={team.block ?? ""}
                    onChange={(event) => {
                      change(index, { block: event.target.value.trim() || null });
                    }}
                  /></label>}
                </div>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={blocked !== null || go.isPending}
                  onClick={() => {
                    setCopied(false);
                    go.mutate(team.name, {
                      onSuccess: (result) => {
                        setSent({ team: team.name, command: result.command });
                      },
                    });
                  }}
                >
                  <Navigation />
                  Aller à la base
                </Button>
              </li>
            ))}
            </ul>
            </fieldset>
          </details>
        )}
        {sent && !draft.dirty && (
          <div role="status" className="space-y-2 rounded-lg border border-primary/40 bg-primary/5 p-3 text-sm">
            <p>Cliquez le lien dans votre chat pour poser la base de l'équipe {sent.team}.</p>
            <p className="text-xs text-muted-foreground">Pas de lien ? Tapez cette commande en jeu :</p>
            <div className="flex items-center gap-2">
              <code className="min-w-0 truncate rounded bg-muted px-2 py-1 font-mono text-xs">{sent.command}</code>
              <Button
                type="button"
                size="sm"
                variant="ghost"
                onClick={() => {
                  void navigator.clipboard.writeText(sent.command).then(() => {
                    setCopied(true);
                  });
                }}
              >
                <Copy />
                {copied ? "Copiée" : "Copier"}
              </Button>
            </div>
          </div>
        )}
        {go.isError && <ErrorState title="Impossible d'aller à la base" error={go.error} />}

        {(draft.dirty || !terrain.data) && <div className="border-t pt-4">
          <Button type="button" disabled={visiting || underway || !draft.dirty || draft.saving || Boolean(issue)} onClick={draft.save}>
            <Save />
            {draft.saving ? "Enregistrement…" : "Enregistrer les bases"}
          </Button>
        </div>}
      </CardContent>
    </Card>
  );
}
