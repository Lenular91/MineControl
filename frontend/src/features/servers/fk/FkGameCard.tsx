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
export function FkGameCard({ server, view }: { server: ServerItem; view: FkView }) {
  const prepare = useFkPrepare(server.id);
  const game = useFkGame(server.id);
  const replay = useFkReplay(server.id);
  const [dialog, setDialog] = useState<Dialog>(null);
  const running = server.status === "running";
  const live = view.live;
  const notStarted = !gameUnderway(live);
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
          <p className={cn("text-lg font-semibold", notStarted && "text-muted-foreground")}>{liveText(live)}</p>
          {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
        </div>

        {timeline.length > 0 && (
          <ol className="flex flex-wrap gap-2 text-xs" aria-label="Calendrier de la partie">
            {timeline.map(({ rule, label }) => (
              <li key={rule} className="rounded-md border px-2 py-1">
                Jour {String(view.rules[rule])} : {label}
              </li>
            ))}
          </ol>
        )}

        {view.launching && (
          <p role="status" className="text-sm">
            Sauvegarde « Avant la partie » en cours, la partie démarre juste après…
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
            disabled={!running || !notStarted || prepare.isPending}
            onClick={() => {
              prepare.mutate(undefined);
            }}
          >
            <Wand2 />
            {prepare.isPending ? "Préparation…" : "Préparer"}
          </Button>
          <Button
            type="button"
            disabled={!running || !notStarted || view.launching}
            onClick={() => {
              setDialog("start");
            }}
          >
            <Play />
            Lancer
          </Button>
          <Button type="button" variant="outline" disabled={!running || game.isPending} onClick={() => { act("pause"); }}>
            <Pause />
            Pause
          </Button>
          <Button type="button" variant="outline" disabled={!running || game.isPending} onClick={() => { act("resume"); }}>
            <Play />
            Reprendre
          </Button>
          <Button
            type="button"
            variant="outline"
            disabled={!running}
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
            disabled={running || !view.has_pregame_backup}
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
          Le dossier du serveur revient à la sauvegarde « Avant la partie ». L'état actuel est sauvegardé d'abord.
        </ConfirmByName>
      )}
    </Card>
  );
}

/** Where the state comes from, so a late day is not a surprise. */
function liveHint(live: FkView["live"], running: boolean): string {
  if (live.read_at !== null) {
    const time = new Date(live.read_at).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
    return `Jour enregistré par le plugin à ${time}, il l'enregistre toutes les 5 minutes.`;
  }
  if (live.phase === "started" && live.day === null) {
    return "État estimé d’après la console et le délai de lancement. En attente de la sauvegarde du plugin.";
  }
  if (live.phase === "unknown") {
    return running ? "Le plugin n'a pas encore enregistré de partie." : "Le serveur est arrêté.";
  }
  return running ? "" : "Le serveur est arrêté.";
}
