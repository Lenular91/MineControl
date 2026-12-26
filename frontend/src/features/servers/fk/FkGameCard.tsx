import { Check, Pause, Play, RotateCcw, Square, Swords, Wand2, X } from "lucide-react";
import { useState } from "react";

import { codeMessage } from "@/api/client";
import {
  useFkGame,
  useFkPrepare,
  useFkReplay,
  useFkReports,
  type FkGameAction,
  type FkView,
  type ServerItem,
} from "@/api/queries";
import { ConfirmDialog } from "@/components/feedback/ConfirmDialog";
import { ErrorState } from "@/components/states/ErrorState";
import { Notice } from "@/components/states/Notice";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ConfirmByName } from "@/features/servers/ConfirmByName";
import { FkPreloadNote, FkPreloadProgress } from "@/features/servers/fk/FkPreload";
import { REPORTS_SECTION, TIMELINE, gameUnderway, liveText } from "@/features/servers/fk/fkLabels";
import { FK_COMBAT_LABELS } from "@/lib/labels";
import { cn } from "@/lib/utils";

type Dialog = "start" | "stop" | "replay" | null;

/** The game: its state (plugin save file and console), « Préparer » and the game's controls. */
interface Props {
  server: ServerItem;
  view: FkView;
  dirty: boolean;
  blocked: boolean;
  section: number;
  rulesDirty: boolean;
  navigate: (index: number) => void;
}

export function FkGameCard({ server, view, dirty, blocked, section, rulesDirty, navigate }: Props) {
  const prepare = useFkPrepare(server.id);
  const game = useFkGame(server.id);
  const replay = useFkReplay(server.id);
  const [dialog, setDialog] = useState<Dialog>(null);
  const scores = useFkReports(server, dialog === "stop").data;
  const running = server.status === "running";
  const live = view.live;
  const notStarted = !gameUnderway(live) && !live.pending;
  const busy = blocked || game.isPending || prepare.isPending || !running || view.launching;
  const missingBases = view.arena && view.teams.some((team) => !team.manual);
  const visiting = view.tour?.state === "visiting";
  const canSetup = !visiting && !busy && notStarted && !dirty && !view.requested_map;
  const count = view.teams.reduce((n, team) => n + (team.players?.length ?? 0), 0);
  const teamsReady = view.target_teams ? view.teams.length === view.target_teams : view.teams.length >= 2;
  const ready = teamsReady && (!view.target_teams || count <= view.expected_players) && view.teams.every((team) => team.players?.length);
  const pending = live.pending && { start: "Lancement envoyé", pause: "Pause envoyée", resume: "Reprise envoyée", stop: "Arrêt envoyé" }[live.pending];
  const hint = liveHint(live, running);
  const next = dirty
    ? { index: rulesDirty ? 2 : [5,6].includes(section) ? section : 0, text: "Enregistrez vos modifications pour continuer." }
    : visiting ? { index: 5, text: "Parcours en cours. Cliquez sur les liens dans le chat, main vide." }
    : !view.target_teams && !view.teams.length && !view.requested_map ? {index: 1, text: "Indiquez le nombre de joueurs et d’équipes, puis choisissez votre carte."}
    : !teamsReady ? { index: 0, text: "Créez vos équipes, choisissez leurs couleurs et désignez le maître du jeu." }
    : !view.game_master ? { index: 0, text: "Indiquez le pseudo du maître du jeu pour recevoir les liens de pose." }
    : view.requested_map || missingBases || section === 0 ? { index: 5, text: "Vérifiez les centres et les rayons sur la carte avant de poser les bases." }
    : !ready ? { index: 6, text: "Autorisez les joueurs et affectez au moins un joueur à chaque équipe, dans la limite prévue." }
    : !running ? { index: 2, text: "Vérifiez les règles puis démarrez le serveur pour préparer la partie." }
    : view.setup_pending ? {index: 2, text: "Cliquez sur « Préparer » pour envoyer les derniers changements. Vérifiez la réponse du plugin en jeu."}
    : view.tour?.state === "finished" ? { index: 5, text: "Vérifiez les réponses du plugin dans le chat avant le lancement." }
    : { index: 5, text: "Vérifiez vos règles, cliquez sur « Préparer » puis parcourez les bases en jeu." };

  const act = (action: FkGameAction) => {
    const report = action === "stop" && Boolean(scores?.current);
    game.mutate(action, {
      onSuccess: () => {
        setDialog(null);
        if (report) navigate(REPORTS_SECTION);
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
            <p className="text-sm text-muted-foreground">{count} / {view.expected_players} joueurs répartis · {view.teams.length} équipe{view.teams.length === 1 ? "" : "s"}</p>
          </div>
          {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
        </div>

        {running && notStarted && !view.launching && !live.autosave && (
          <Notice tone="warning">
            <p className="font-medium">Redémarrez le serveur avant la prochaine partie.</p>
            <p className="text-muted-foreground">
              Depuis l’arrêt de la dernière, le plugin ne sauvegarde plus : le jour et les salles capturées resteraient
              inconnus, et un plantage ramènerait l’ancienne partie.
            </p>
          </Notice>
        )}
        {notStarted && !view.launching && (
          <div className="flex flex-wrap items-center gap-2 rounded-lg border border-primary/20 bg-primary/5 p-3 text-sm">
            <div className="min-w-0 flex-1 basis-52">
              <p className="mb-1 text-xs font-semibold tracking-wide text-primary">Prochaine étape</p>
              <p>{next.text}</p>
            </div>
            {section !== next.index && <Button size="sm" variant="outline" type="button" onClick={() => { navigate(next.index); }}>
              {["Voir les équipes", "Voir la carte", "Voir les règles", "", "", "Voir les bases", "Voir les joueurs"][next.index]} →
            </Button>}
          </div>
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

        {running && ready && !missingBases && !view.requested_map && notStarted && !view.launching && (
          <FkPreloadNote serverId={server.id} disabled={!canSetup} />
        )}
        {view.preload && <FkPreloadProgress serverId={server.id} preload={view.preload} />}
        {view.launching && !view.preload && (
          <p role="status" className="text-sm">
            Sauvegarde « Avant la partie » en cours. L’ordre de lancement sera envoyé après vérification.
          </p>
        )}
        {view.launch_error && (
          <p role="alert" className="text-sm text-destructive">
            {view.launch_error !== "fk_generation_failed" && "Partie non lancée : "}{codeMessage(view.launch_error, "la sauvegarde « Avant la partie » a échoué.")}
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
            disabled={!canSetup || !ready || view.setup_pending || Boolean(missingBases)}
            onClick={() => {
              setDialog("start");
            }}
          >
            <Play />
            Lancer
          </Button>
          <Button type="button" variant="outline" disabled={busy || (live.pending === "start" ? false : Boolean(pending) || live.phase !== "started")} onClick={() => { act("pause"); }}>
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
        {!running && !notStarted && (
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
          <ul className="grid gap-1 text-sm @min-[38rem]/fk:grid-cols-2" aria-label="Préparation">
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
          {!live.autosave && "Le plugin ne sauvegarde plus depuis l’arrêt de la dernière partie : redémarrez d’abord le serveur si vous le pouvez. "}
          Vérifiez dans le jeu que les équipes et les bases sont en place. {count !== view.expected_players && `Vous avez réparti ${String(count)} joueurs sur ${String(view.expected_players)} prévus. `}
          Vérifiez dans le chat que le plugin a accepté les équipes et les bases. MineControl fait d'abord une sauvegarde « Avant la partie », pour pouvoir rejouer sur la même carte, charge
          les alentours des bases, puis lance le compte à rebours.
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
          La partie se termine pour tout le monde. Le serveur, lui, reste en marche.{" "}
          {scores && (scores.current
            ? "Ses scores seront gardés dans Bilan."
            : "Aucun score pour l’instant : elle n’aura pas de bilan.")}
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
  if (live.phase === "started" || live.phase === "paused") {
    return live.autosave
      ? "Le jour s’affichera à la première sauvegarde du plugin, cinq minutes au plus après le lancement."
      : "Jour inconnu : le plugin ne sauvegarde plus depuis l’arrêt de la partie précédente.";
  }
  return "";
}
