import { Check, Pause, Play, RotateCcw, Square, Swords, Wand2, X } from "lucide-react";
import { useState } from "react";

import { codeMessage } from "@/api/client";
import {
  useFkGame,
  useFkPrepare,
  useFkReplay,
  type FkGameAction,
  type FkView,
  type ServerItem,
} from "@/api/queries";
import { ConfirmDialog } from "@/components/feedback/ConfirmDialog";
import { ErrorState } from "@/components/states/ErrorState";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ConfirmByName } from "@/features/servers/ConfirmByName";
import { TIMELINE, gameUnderway, liveText } from "@/features/servers/fk/fkLabels";
import { FK_COMBAT_LABELS } from "@/lib/labels";
import { cn } from "@/lib/utils";

type Dialog = "start" | "stop" | "replay" | null;

/** The game: its state (plugin save file and console), « Préparer » and the game's controls. */
export function FkGameCard({ server, view, dirty, blocked }: { server: ServerItem; view: FkView; dirty: boolean; blocked: boolean }) {
  const prepare = useFkPrepare(server.id);
  const game = useFkGame(server.id);
  const replay = useFkReplay(server.id);
  const [dialog, setDialog] = useState<Dialog>(null);
  const running = server.status === "running";
  const live = view.live;
  const notStarted = !gameUnderway(live) && !live.pending;
  const busy = blocked || game.isPending || prepare.isPending || !running || view.launching;
  const missingBases = view.arena && view.teams.some((team) => !team.manual);
  const canSetup = !busy && notStarted && !dirty && !view.requested_map;
  const count = view.teams.reduce((n, team) => n + (team.players?.length ?? 0), 0);
  const ready = view.teams.length >= 2 && view.teams.every((team) => team.players?.length);
  const pending = live.pending && { start: "Lancement envoyé", pause: "Pause envoyée", resume: "Reprise envoyée", stop: "Arrêt envoyé" }[live.pending];
  const hint = liveHint(live, running);

  const act = (action: FkGameAction) => {
    game.mutate(action, {
      onSuccess: () => {
        setDialog(null);
      },
    });
  };
  const timeline = TIMELINE.filter(({ rule }) => typeof view.rules[rule] === "number").sort(
    (a, b) => Number(view.rules[a.rule]) - Number(view.rules[b.rule]),
  );

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex flex-wrap items-center gap-2">
          <Swords className="size-4 text-primary" aria-hidden />
          Partie
          <Badge variant="outline">{FK_COMBAT_LABELS[view.combat]}</Badge>
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="space-y-1" role="status" aria-label="État de la partie">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className={cn("text-lg font-semibold", !running && "text-muted-foreground")}>
              {!running ? "Partie hors ligne" : pending ?? liveText(live)}
            </p>
            <p className="text-sm text-muted-foreground">{count} / {view.expected_players} joueurs répartis · {view.teams.length} équipes</p>
          </div>
          {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
        </div>

        {missingBases && <p className="text-sm text-warning">Préparez les équipes, puis repérez et validez les centres dans Carte et bases avant le lancement.</p>}
        {view.requested_map && <p className="text-sm text-warning">Carte en attente. Importez le ZIP et confirmez le terrain dans Carte et bases avant de préparer la partie.</p>}
        {notStarted && (!ready || !view.game_master || dirty) && (
          <p className="rounded-lg border border-primary/20 bg-primary/5 p-3 text-sm">
            {dirty ? "Enregistrez les modifications avant de préparer ou lancer la partie."
              : !ready ? "Choisissez une répartition puis ajoutez au moins un joueur par équipe."
              : "Choisissez un maître du jeu pour poser les bases et recevoir les liens en jeu."}
          </p>
        )}
        {timeline.length > 0 && (
          <ol className="flex flex-wrap gap-2 text-xs" aria-label="Calendrier de la partie">
            {timeline.map(({ rule, label }) => (
              <li key={rule} className={cn("rounded-md border px-2 py-1.5", running && !pending && live.day === Number(view.rules[rule]) && "border-primary/50 bg-primary/10 text-primary")}>
                Jour {String(view.rules[rule])} : {label}
              </li>
            ))}
          </ol>
        )}

        {view.launching && (
          <p role="status" className="text-sm">
            Sauvegarde « Avant la partie » en cours. L’ordre de lancement sera envoyé après vérification.
          </p>
        )}
        {view.launch_error && (
          <p role="alert" className="text-sm text-destructive">
            Partie non lancée : {codeMessage(view.launch_error, "la sauvegarde « Avant la partie » a échoué.")}
          </p>
        )}

        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            variant="outline"
            disabled={!canSetup}
            onClick={() => {
              prepare.mutate(undefined);
            }}
          >
            <Wand2 />
            {prepare.isPending ? "Préparation…" : "Préparer"}
          </Button>
          <Button
            type="button"
            disabled={!canSetup || !ready || Boolean(missingBases)}
            onClick={() => {
              setDialog("start");
            }}
          >
            <Play />
            Lancer
          </Button>
          <Button type="button" variant="outline" disabled={busy || Boolean(pending) || live.phase !== "started"} onClick={() => { act("pause"); }}>
            <Pause />
            Pause
          </Button>
          <Button type="button" variant="outline" disabled={busy || Boolean(pending) || live.phase !== "paused"} onClick={() => { act("resume"); }}>
            <Play />
            Reprendre
          </Button>
          <Button
            type="button"
            variant="outline"
            disabled={busy || (live.pending !== "start" && (Boolean(live.pending) || !gameUnderway(live)))}
            onClick={() => {
              setDialog("stop");
            }}
          >
            <Square />
            Arrêter la partie
          </Button>
          <Button
            type="button"
            variant="outline"
            disabled={blocked || server.status !== "stopped" || !view.has_pregame_backup}
            onClick={() => {
              setDialog("replay");
            }}
          >
            <RotateCcw />
            Rejouer sur la même carte
          </Button>
        </div>
        {!running && (
          <p className="text-xs text-muted-foreground">
            Démarrez le serveur pour préparer et lancer la partie. « Rejouer » se fait serveur arrêté.
          </p>
        )}

        {prepare.data && (
          <p className="text-sm text-muted-foreground">
            Les coches confirment l’envoi des commandes. Vérifiez la réponse du plugin dans la console.
          </p>
        )}
        {prepare.data && (
          <ul className="space-y-1 text-sm" aria-label="Préparation">
            {prepare.data.map((step) => (
              <li key={step.label} className="flex items-start gap-2">
                {step.ok ? (
                  <Check className="mt-0.5 size-4 text-success" aria-label="Envoyé" />
                ) : (
                  <X className="mt-0.5 size-4 text-destructive" aria-label="Échec" />
                )}
                <span>
                  {step.label}
                  {step.detail && <span className="block text-xs text-muted-foreground">{step.detail}</span>}
                </span>
              </li>
            ))}
          </ul>
        )}
        {prepare.isError && <ErrorState title="Préparation impossible" error={prepare.error} />}
        {game.isError && dialog === null && <ErrorState title="Action refusée" error={game.error} />}
      </CardContent>

      {dialog === "start" && (
        <ConfirmDialog
          title="Lancer la partie ?"
          confirmLabel="Lancer"
          pending={game.isPending}
          failure={game.isError ? { title: "Partie non lancée", error: game.error } : null}
          onCancel={() => {
            setDialog(null);
          }}
          onConfirm={() => {
            act("start");
          }}
        >
          {prepare.data?.some((step) => !step.ok)
            ? "Certaines étapes de préparation ont échoué. Vérifiez-les avant de continuer. "
            : !prepare.data && "Si vous ne l’avez pas encore fait, utilisez « Préparer » avant de lancer. "}
          Vérifiez dans le jeu que les équipes et les bases sont en place. {count !== view.expected_players && `Vous avez réparti ${String(count)} joueurs sur ${String(view.expected_players)} prévus. `}
          MineControl fait d'abord une sauvegarde « Avant la partie », pour pouvoir rejouer sur la même carte, puis
          lance le compte à rebours.
        </ConfirmDialog>
      )}
      {dialog === "stop" && (
        <ConfirmDialog
          title="Arrêter la partie ?"
          confirmLabel="Arrêter la partie"
          pending={game.isPending}
          failure={game.isError ? { title: "Partie non arrêtée", error: game.error } : null}
          onCancel={() => {
            setDialog(null);
          }}
          onConfirm={() => {
            act("stop");
          }}
        >
          La partie se termine pour tout le monde. Le serveur, lui, reste en marche.
        </ConfirmDialog>
      )}
      {dialog === "replay" && (
        <ConfirmByName
          title="Rejouer sur la même carte ?"
          name={server.name}
          confirmLabel="Rejouer"
          pending={replay.isPending}
          failure={replay.isError ? { title: "Carte non restaurée", error: replay.error } : null}
          onCancel={() => {
            setDialog(null);
          }}
          onConfirm={(typed) => {
            replay.mutate(typed, {
              onSuccess: () => {
                setDialog(null);
              },
            });
          }}
        >
          Tous les mondes du serveur sont concernés, y compris les cartes ajoutées depuis. Le dossier du serveur revient à la sauvegarde « Avant la partie ». L'état actuel est sauvegardé d'abord.
        </ConfirmByName>
      )}
    </Card>
  );
}

function liveHint(live: FkView["live"], running: boolean): string {
  const when = live.read_at ? new Date(live.read_at).toLocaleString("fr-FR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) : "";
  if (!running) {
    if (!live.last_phase) return "Aucune partie en direct.";
    const status = {
      waiting: "avant la partie", starting: "pendant le démarrage", unknown: "état inconnu",
      started: "pendant la partie", paused: "pendant une pause",
    }[live.last_phase];
    const day = live.day === null ? "" : ` · jour ${String(live.day)}`;
    return `Dernière sauvegarde du plugin le ${when} · ${status}${day}`;
  }
  if (live.pending) return "En attente de confirmation du plugin. Les annonces en jeu peuvent précéder sa sauvegarde.";
  if (live.day_source === "console") return `Jour annoncé dans la console le ${when}.`;
  if (live.read_at) return `Jour enregistré par le plugin le ${when}. La sauvegarde peut avoir cinq minutes de retard.`;
  if (live.phase === "unknown") return "Aucun état confirmé. Vérifiez le jeu avant de lancer une partie.";
  return "";
}
