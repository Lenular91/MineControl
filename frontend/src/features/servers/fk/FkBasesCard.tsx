import { Copy, Flag, Navigation, Save } from "lucide-react";
import { useState } from "react";

import { useFkGoToBase, type FkTeam, type FkView, type ServerItem } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { FkPlan } from "./FkPlan";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import type { TeamsDraft } from "@/features/servers/fk/FallenKingdomTab";

function layoutIssue(teams: FkTeam[], side: number, x = 0, z = 0) {
  for (const [i, team] of teams.entries()) {
    if (team.radius < 4 || team.radius > 200) return `${team.name} · choisissez un rayon de 4 à 200 blocs.`;
    if (Math.max(Math.abs(team.x - x), Math.abs(team.z - z)) + team.radius >= side / 2)
      return `${team.name} · la base touche ou dépasse la bordure.`;
    const overlap = teams.slice(0, i).find((other) =>
      Math.max(Math.abs(team.x - other.x), Math.abs(team.z - other.z)) <= team.radius + other.radius);
    if (overlap) return `Les bases ${team.name} et ${overlap.name} se chevauchent ou se touchent.`;
  }
  return "";
}

/** Each team's base: where it is, its size and wall; « Aller à la base » sets it in game. */
export function FkBasesCard({ server, view, draft, underway }: { server: ServerItem; view: FkView; draft: TeamsDraft; underway: boolean }) {
  const go = useFkGoToBase(server.id);
  const [sent, setSent] = useState<{ team: string; command: string } | null>(null);
  const [copied, setCopied] = useState(false);
  const running = server.status === "running";
  const issue = layoutIssue(draft.teams, view.border_side, view.arena?.x, view.arena?.z);
  const blocked = view.arena && draft.teams.some((t) => !t.manual) ? "Vérifiez tous les centres avant la pose."
    : view.requested_map ? "Confirmez la carte avant de placer les bases." : underway ? "La partie doit être terminée pour poser les bases." : !running
    ? "Démarrez le serveur pour poser les bases."
    : !draft.gameMaster
      ? "Choisissez d'abord le maître du jeu."
      : draft.dirty
        ? "Enregistrez d'abord les changements."
        : null;

  const change = (index: number, changes: Partial<FkTeam>) => {
    draft.setTeams(draft.teams.map((team, i) => (i === index ? { ...team, ...changes } : team)));
  };
  const integer = (text: string) => (text === "" || text === "-" ? 0 : Math.trunc(Number(text)) || 0);

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Flag className="size-4 text-primary" aria-hidden />
          Bases
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {view.arena && <p className="text-sm text-warning">Repérez les bases existantes en jeu, puis indiquez leur centre et leur rayon. Cliquez sur le lien de pose la main vide pour préserver les constructions.</p>}
        <FkPlan area={view.arena} side={view.border_side} draft={draft} />
        {issue && <p role="alert" className="text-sm text-destructive">{issue}</p>}
        {draft.error != null && <ErrorState title="Bases non enregistrées" error={draft.error} />}
        {draft.teams.length === 0 ? (
          <p className="text-sm text-muted-foreground">Les bases apparaissent avec les équipes.</p>
        ) : (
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
        )}
        <p className="text-xs text-muted-foreground">
          Chaque plan est enregistré pour cette carte et ce nombre d’équipes. « Aller à la base » téléporte le
          maître du jeu à l'emplacement et lui envoie un lien dans le chat.
        </p>
        {blocked && draft.teams.length > 0 && <p className="text-xs text-muted-foreground">{blocked}</p>}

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

        <div className="border-t pt-4">
          <Button type="button" disabled={!draft.dirty || draft.saving || Boolean(issue)} onClick={draft.save}>
            <Save />
            {draft.saving ? "Enregistrement…" : "Enregistrer les bases"}
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
