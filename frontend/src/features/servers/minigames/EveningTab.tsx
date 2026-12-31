import { ArrowDownToLine, Flag, Megaphone, Play, RotateCcw, TriangleAlert, Trophy, Undo2, Users } from "lucide-react";
import { useState } from "react";

import {
  useAnnounceRanking,
  useEvening,
  useMinigamesUpdates,
  useNewEvening,
  useRecallPlayers,
  useSendToGame,
  useUpdateMinigames,
  type Evening,
  type EveningGame,
  type ServerItem,
  type UpdateStep,
} from "@/api/queries";
import { ConfirmDialog } from "@/components/feedback/ConfirmDialog";
import { ErrorState } from "@/components/states/ErrorState";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { formatDateTime, formatHourMinute } from "@/lib/format";
import { cn } from "@/lib/utils";

import { byCategory } from "./categories";
import { PHASE_LABELS, inLobby, points, raceTime, roundRunning, sendBlocked } from "./evening";
import { TitlesCard } from "./TitlesCard";

/** The evening on a minigames server: next game, players and scores (ADR 0054). */
export function EveningTab({ server }: { server: ServerItem }) {
  const evening = useEvening(server);
  if (evening.isPending) {
    return (
      <div className="space-y-4" aria-busy="true" aria-label="Chargement de la soirée">
        <Skeleton className="h-52" />
        <Skeleton className="h-64" />
      </div>
    );
  }
  if (!evening.data) {
    return (
      <ErrorState title="Impossible de charger la soirée" error={evening.error} onRetry={() => void evening.refetch()} />
    );
  }
  const view = evening.data;
  return (
    <div className="@container/evening min-w-0 space-y-4 wrap-anywhere">
      {evening.isError && (
        <ErrorState title="Actualisation impossible" error={evening.error} onRetry={() => void evening.refetch()} />
      )}
      {view.update_available && <UpdateCard server={server} />}
      {view.points_paused && <PointsPausedNotice />}
      <GamesCard server={server} view={view} />
      <div className="grid items-start gap-4 @min-[44rem]/evening:grid-cols-2">
        <RankingCard server={server} view={view} />
        <RoundsCard view={view} />
      </div>
      {view.records !== null && <RecordsCard view={view} records={view.records} />}
      <TitlesCard server={server} view={view} />
    </div>
  );
}

function PointsPausedNotice() {
  return (
    <section role="status" aria-label="Points suspendus" className="flex items-start gap-3 rounded-xl border border-warning/40 bg-warning/5 p-4 text-sm">
      <TriangleAlert className="mt-0.5 size-4 shrink-0 text-warning" aria-hidden />
      <div className="min-w-0 space-y-1">
        <p className="font-semibold">Les parties ne donnent pas de points pour l’instant</p>
        <p className="text-muted-foreground">
          MineControl n’arrive pas à lire les arènes de ce serveur, et ne veut pas donner les points au mauvais jeu. Il
          réessaie tout seul. Si le message reste, redémarrez le serveur ou mettez les mini-jeux à jour.
        </p>
      </div>
    </section>
  );
}

const UPDATE_STEPS: Record<UpdateStep, string> = {
  backup: "Sauvegarde du serveur…",
  prepare: "Préparation des nouveaux fichiers…",
  check: "Vérification des fichiers…",
  replace: "Remplacement des fichiers…",
};

function UpdateCard({ server }: { server: ServerItem }) {
  const update = useUpdateMinigames(server.id);
  const updates = useMinigamesUpdates(server.id, { following: update.isPending });
  const [asked, setAsked] = useState(false);
  const [backup, setBackup] = useState(false);
  const step = update.isPending ? updates.data?.step : null;
  const stopped = server.status === "stopped";
  return (
    <section aria-label="Mise à jour des mini-jeux" className="flex flex-wrap items-center gap-3 rounded-xl border border-primary/40 bg-primary/5 p-4">
      <div className="min-w-0 flex-1 basis-60 space-y-1 text-sm">
        <p className="font-semibold">Mise à jour des mini-jeux disponible</p>
        <p className="text-muted-foreground">
          {stopped ? "Le monde, les scores, les profils et les records sont gardés." : "Arrêtez d’abord le serveur pour l’installer."}
        </p>
      </div>
      <Button type="button" disabled={!stopped || update.isPending} onClick={() => { update.reset(); setAsked(true); }}>
        <ArrowDownToLine aria-hidden />
        {update.isPending ? "Mise à jour…" : "Mettre à jour"}
      </Button>
      {asked && (
        <ConfirmDialog
          title="Mettre à jour les mini-jeux ?"
          confirmLabel={update.isPending ? "Mise à jour…" : "Mettre à jour"}
          pending={update.isPending}
          fields={
            update.isPending ? (
              <p role="status" className="text-sm font-medium">{step ? UPDATE_STEPS[step] : "Mise à jour…"}</p>
            ) : (
              <label className="flex cursor-pointer items-start gap-3 text-sm">
                <input type="checkbox" className="mt-0.5 size-4 shrink-0" checked={backup} onChange={(event) => { setBackup(event.target.checked); }} />
                <span>
                  Faire une sauvegarde du serveur avant
                  <span className="block text-xs text-muted-foreground">Plus long si le monde est grand. Elle apparaît dans l’onglet Sauvegardes.</span>
                </span>
              </label>
            )
          }
          failure={update.isError ? { title: "Mini-jeux non mis à jour", error: update.error } : null}
          onCancel={() => { setAsked(false); }}
          onConfirm={() => { update.mutate({ backup }, { onSuccess: () => { setAsked(false); } }); }}
        >
          Les réglages des plugins de mini-jeux reviennent à ceux de MineControl. Si vous les avez modifiés à la main,
          les anciens fichiers restent dans le dossier « minigames-previous » du serveur, jusqu’à la mise à jour suivante.
          Vous pourrez revenir à la version précédente depuis l’onglet Diagnostic. Un nouveau plugin peut être
          téléchargé : il faut une connexion Internet.
        </ConfirmDialog>
      )}
    </section>
  );
}

function GamesCard({ server, view }: { server: ServerItem; view: Evening }) {
  const send = useSendToGame(server.id);
  const recall = useRecallPlayers(server.id);
  const [confirm, setConfirm] = useState(false);
  const running = server.status === "running";
  const blocked = sendBlocked(view, running);
  const busy = send.isPending || recall.isPending;
  const away = view.games.some((game) => game.players.length + game.watching.length > 0);
  const canRecall = running && away && view.games.every((game) => game.ready);
  const lobby = inLobby(view);

  const callBack = () => {
    send.reset();
    recall.mutate(undefined, { onSuccess: () => { setConfirm(false); } });
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex flex-wrap items-center gap-2">
          <Play className="size-4 text-primary" aria-hidden />
          Prochain jeu
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <p className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground" role="status">
          <Users className="size-4" aria-hidden />
          {!running
            ? "Serveur éteint"
            : view.online === null
              ? "Joueurs inconnus : le serveur tournait déjà quand MineControl a démarré. Redémarrez-le pour suivre la soirée."
              : `${String(view.online.length)} en ligne${lobby.length > 0 ? ` · au hub : ${lobby.join(", ")}` : ""}`}
        </p>
        <p className="text-sm text-muted-foreground">« Envoyer » emmène tous les joueurs connectés dans le jeu.</p>
        {byCategory(view.games).map((category, index) => (
          <section key={category.name} className="space-y-2" aria-labelledby={`evening-games-${String(index)}`}>
            <h3 id={`evening-games-${String(index)}`} className="text-sm font-medium text-muted-foreground">{category.name}</h3>
            <ul className="grid gap-3 @min-[34rem]/evening:grid-cols-2">
              {category.games.map((game) => (
                <GameTile
                  key={game.id}
                  game={game}
                  disabled={blocked !== null || busy}
                  sending={send.isPending && send.variables === game.id}
                  onSend={() => { recall.reset(); send.mutate(game.id); }}
                />
              ))}
            </ul>
          </section>
        ))}
        {blocked !== null && <p className="text-sm text-muted-foreground">{blocked}</p>}
        {send.isError && <ErrorState title="Joueurs non envoyés" error={send.error} />}
        {recall.isError && !confirm && <ErrorState title="Joueurs non rappelés" error={recall.error} />}
        <Button
          type="button"
          variant="outline"
          disabled={!canRecall || busy}
          onClick={() => {
            recall.reset();
            if (roundRunning(view)) setConfirm(true);
            else callBack();
          }}
        >
          <Undo2 aria-hidden />
          Rappeler tout le monde au hub
        </Button>
      </CardContent>
      {confirm && (
        <ConfirmDialog
          title="Arrêter la manche en cours ?"
          confirmLabel="Rappeler au hub"
          pending={recall.isPending}
          failure={recall.isError ? { title: "Joueurs non rappelés", error: recall.error } : null}
          onCancel={() => { setConfirm(false); }}
          onConfirm={callBack}
        >
          Tout le monde revient au hub et la manche ne compte pas dans les scores.
        </ConfirmDialog>
      )}
    </Card>
  );
}

function GameTile({ game, disabled, sending, onSend }: {
  game: EveningGame;
  disabled: boolean;
  sending: boolean;
  onSend: () => void;
}) {
  const live = game.phase !== "waiting";
  const alone = game.phase === "waiting" && game.players.length > 0 && game.players.length < game.min_players;
  return (
    <li className={cn("flex items-center gap-3 rounded-lg border px-4 py-3", live && "border-primary/50 bg-primary/5")} aria-label={game.name}>
      <div className="min-w-0 flex-1 space-y-1 text-sm">
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
          <h4 className="text-base font-semibold">{game.name}</h4>
          {(live || game.players.length > 0) && <Badge variant={live ? "default" : "outline"}>{PHASE_LABELS[game.phase]}</Badge>}
        </div>
        <p>{game.players.length > 0 ? game.players.join(", ") : <span className="text-muted-foreground">Personne en jeu</span>}</p>
        {game.watching.length > 0 && <p className="text-muted-foreground">Regardent : {game.watching.join(", ")}</p>}
        {alone && <p className="text-muted-foreground">Il faut {game.min_players} joueurs pour commencer.</p>}
      </div>
      <Button type="button" size="sm" disabled={disabled} onClick={onSend} aria-label={`Envoyer tout le monde à ${game.name}`}>
        <Play aria-hidden />
        {sending ? "Envoi…" : "Envoyer"}
      </Button>
    </li>
  );
}

function RankingCard({ server, view }: { server: ServerItem; view: Evening }) {
  const announce = useAnnounceRanking(server.id);
  const restart = useNewEvening(server.id);
  const [asked, setAsked] = useState(false);
  const empty = view.standings.length === 0;
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Trophy className="size-4 text-primary" aria-hidden />
          Classement
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <p className="text-xs text-muted-foreground">
          Victoire 3 points, deuxième 2, troisième 1, dernier 0. Égalité : 1 point par survivant.
        </p>
        <Tabs defaultValue="evening" className="gap-4">
          <TabsList className="w-full" aria-label="Classement affiché">
            <TabsTrigger value="evening">Soirée</TabsTrigger>
            <TabsTrigger value="all">Général</TabsTrigger>
          </TabsList>
          <TabsContent value="evening" className="space-y-4">
            <StandingsTable rows={view.standings} />
            {announce.isError && <ErrorState title="Classement non affiché" error={announce.error} />}
            <div className="flex flex-wrap gap-2">
              <Button type="button" variant="outline" disabled={empty || server.status !== "running" || announce.isPending} onClick={() => { announce.mutate(); }}>
                <Megaphone aria-hidden />
                Afficher dans le chat
              </Button>
              <Button type="button" variant="ghost" disabled={empty || restart.isPending} onClick={() => { restart.reset(); setAsked(true); }}>
                <RotateCcw aria-hidden />
                Nouvelle soirée
              </Button>
            </div>
          </TabsContent>
          <TabsContent value="all" className="space-y-4">
            <StandingsTable rows={view.all_time_standings} />
            <p className="text-xs text-muted-foreground">
              Toutes les manches depuis la première ({view.all_time_round_count}). Une nouvelle soirée n’y change rien.
            </p>
          </TabsContent>
        </Tabs>
      </CardContent>
      {asked && (
        <ConfirmDialog
          title="Commencer une nouvelle soirée ?"
          confirmLabel="Remettre à zéro"
          pending={restart.isPending}
          failure={restart.isError ? { title: "Soirée non commencée", error: restart.error } : null}
          onCancel={() => { setAsked(false); }}
          onConfirm={() => { restart.mutate(undefined, { onSuccess: () => { setAsked(false); } }); }}
        >
          Le classement de la soirée repart de zéro. Le classement général garde tous les points.
        </ConfirmDialog>
      )}
    </Card>
  );
}

function StandingsTable({ rows }: { rows: Evening["standings"] }) {
  if (rows.length === 0) {
    return <p className="text-sm text-muted-foreground">Le classement apparaît après la première manche.</p>;
  }
  return (
    <table className="w-full text-sm">
      <thead className="text-left text-xs text-muted-foreground">
        <tr>
          <th scope="col" className="w-8 pb-2 font-medium"><span className="sr-only">Place</span>#</th>
          <th scope="col" className="pb-2 font-medium">Joueur</th>
          <th scope="col" className="pb-2 text-right font-medium">Victoires</th>
          <th scope="col" className="pb-2 text-right font-medium">Points</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.name} className={cn("border-t", row.place === 1 && "font-semibold text-primary")}>
            <td className="py-2 tabular-nums">{row.place}</td>
            <td className="py-2">{row.name}</td>
            <td className="py-2 text-right tabular-nums">{row.wins} / {row.played}</td>
            <td className="py-2 text-right tabular-nums">{row.points}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** The best time of each race and who holds it, as the game last told them (ADR 0095). */
function RecordsCard({ view, records }: { view: Evening; records: NonNullable<Evening["records"]> }) {
  const races = view.games
    .map((game) => ({ game, maps: records.filter((record) => record.game === game.id) }))
    .filter((race) => race.maps.length > 0);
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Flag className="size-4 text-primary" aria-hidden />
          Records des parcours
        </CardTitle>
      </CardHeader>
      <CardContent className="grid gap-x-8 gap-y-5 @min-[44rem]/evening:grid-cols-2">
        {races.map(({ game, maps }) => (
          <section key={game.id} aria-label={`Records de ${game.name}`} className="text-sm">
            <h3 className="pb-2 font-medium text-muted-foreground">{game.name}</h3>
            <ul>
              {maps.map((record) => (
                <li key={record.map} className="flex flex-wrap items-baseline gap-x-3 border-t py-2">
                  <span className="min-w-0 flex-1">{record.map}</span>
                  {record.name === null || record.seconds === null ? (
                    <span className="text-muted-foreground">À prendre</span>
                  ) : (
                    <>
                      <span className="font-medium">{record.name}</span>
                      <span className="text-primary tabular-nums">{raceTime(record.seconds)}</span>
                    </>
                  )}
                </li>
              ))}
            </ul>
          </section>
        ))}
      </CardContent>
    </Card>
  );
}

function RoundsCard({ view }: { view: Evening }) {
  const names = new Map(view.games.map((game) => [game.id, game.name]));
  return (
    <Card>
      <CardHeader>
        <CardTitle>Manches jouées{view.round_count > 0 && ` (${String(view.round_count)})`}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        {view.started_at !== null && (
          <p className="text-xs text-muted-foreground">Depuis le {formatDateTime(new Date(view.started_at))}</p>
        )}
        {view.rounds.length === 0 ? (
          <p className="text-sm text-muted-foreground">Aucune manche terminée pour l’instant.</p>
        ) : (
          <ol className="space-y-3 text-sm" aria-label="Manches jouées">
            {view.rounds.map((round) => (
              <li key={round.id} className="border-t pt-3 first:border-t-0 first:pt-0">
                <p className="flex justify-between gap-2">
                  <span className="font-medium">{names.get(round.game) ?? round.game}</span>
                  <time dateTime={round.ended_at} className="text-muted-foreground">{formatHourMinute(new Date(round.ended_at))}</time>
                </p>
                <p className="text-muted-foreground">
                  {round.results.map((result) => `${String(result.place)}. ${result.name} (${points(result.points)})`).join(" · ")}
                </p>
              </li>
            ))}
          </ol>
        )}
      </CardContent>
    </Card>
  );
}
