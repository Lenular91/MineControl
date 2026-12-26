import { ChevronDown, History, Megaphone, Save, Swords, Trash2, Trophy, type LucideIcon } from "lucide-react";
import { useId, useState, type ReactNode } from "react";

import {
  useFkAnnounceReport,
  useFkDeleteReport,
  useFkKeepReport,
  useFkReports,
  useFkWinner,
  type FkReport,
  type FkReports as Reports,
  type FkTeamScore,
  type FkView,
  type ServerItem,
} from "@/api/queries";
import { ConfirmDialog } from "@/components/feedback/ConfirmDialog";
import { EmptyState } from "@/components/states/EmptyState";
import { ErrorState } from "@/components/states/ErrorState";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { formatDateTime, formatHourMinute } from "@/lib/format";

import { gameUnderway, liveText } from "./fkLabels";
import { bestKillers, isKept, outcome, ranked, roomsUnknown, tally } from "./fkReport";

/** The scores of the running game, and of the finished ones (ADR 0068). */
export function FkReports({ server, view }: { server: ServerItem; view: FkView }) {
  const reports = useFkReports(server);
  if (reports.isPending) {
    return (
      <div aria-busy="true" aria-label="Chargement des bilans">
        <Skeleton className="h-64" />
      </div>
    );
  }
  if (!reports.data) {
    return <ErrorState title="Impossible de charger les bilans" error={reports.error} onRetry={() => void reports.refetch()} />;
  }
  const { current, reports: [latest, ...earlier] } = reports.data;
  const playing = current !== null || (server.running && gameUnderway(view.live));
  return (
    <div className="space-y-3">
      {reports.isError && (
        <ErrorState title="Actualisation impossible" error={reports.error} onRetry={() => void reports.refetch()} />
      )}
      {playing && <CurrentGame server={server} view={view} reports={reports.data} />}
      {latest && (
        <Section title="Dernière partie" icon={Trophy}>
          <Report key={latest.id} server={server} report={latest} />
        </Section>
      )}
      {earlier.length > 0 && (
        <Section title="Parties précédentes" icon={History}>
          <ul className="divide-y">
            {earlier.map((report) => (
              <li key={report.id} className="py-3 first:pt-0 last:pb-0">
                <details className="group">
                  <summary className="flex cursor-pointer list-none flex-wrap items-center gap-x-3 gap-y-1 text-sm [&::-webkit-details-marker]:hidden">
                    <time dateTime={report.ended_at} className="tabular-nums">{formatDateTime(new Date(report.ended_at))}</time>
                    <span className="text-muted-foreground">{outcome(report)}</span>
                    <ChevronDown className="ml-auto size-4 text-muted-foreground group-open:rotate-180" aria-hidden />
                  </summary>
                  <div className="pt-4"><Report server={server} report={report} /></div>
                </details>
              </li>
            ))}
          </ul>
        </Section>
      )}
      {!playing && !latest && (
        <EmptyState icon={Trophy} title="Aucun bilan pour l’instant">
          Quand une partie s’arrête, ses scores arrivent ici : kills, morts et salles des coffres capturées.
        </EmptyState>
      )}
    </div>
  );
}

function Section({ title, icon: Icon, badge, children }: {
  title: string;
  icon: LucideIcon;
  badge?: string | null;
  children: ReactNode;
}) {
  const id = useId();
  return (
    <section aria-labelledby={id}>
      <Card>
        <CardHeader>
          <CardTitle className="flex flex-wrap items-center gap-2">
            <Icon className="size-4 text-primary" aria-hidden />
            <span id={id}>{title}</span>
            {badge && <Badge variant="outline">{badge}</Badge>}
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">{children}</CardContent>
      </Card>
    </section>
  );
}

const PLAYING = "Partie en cours";

function CurrentGame({ server, view, reports }: { server: ServerItem; view: FkView; reports: Reports }) {
  const keep = useFkKeepReport(server.id);
  const { current } = reports;
  const { autosave } = view.live;
  const state = liveText(view.live);
  const badge = state === PLAYING ? null : state; // the day, or a pause
  if (!current) {
    return (
      <Section title={PLAYING} icon={Swords} badge={badge}>
        <p className="text-sm text-muted-foreground">
          Aucun score pour l’instant. Ils arrivent à la première mort d’un joueur
          {autosave && ", ou à la première sauvegarde du plugin, cinq minutes au plus après le lancement"}.
          Une partie arrêtée avant n’a pas de bilan.
        </p>
      </Section>
    );
  }
  if (server.status !== "stopped" || current.saved_at === null) {
    return (
      <Section title={PLAYING} icon={Swords} badge={badge}>
        <TeamScores teams={current.teams} />
        <p className="text-xs text-muted-foreground">{scoresSource(current.saved_at, autosave)}</p>
      </Section>
    );
  }
  return (
    <Section title="Partie interrompue" icon={Swords} badge={current.day === null ? null : `Jour ${String(current.day)}`}>
      <p className="text-sm text-muted-foreground">
        Le serveur s’est arrêté pendant cette partie, sauvegardée le {formatDateTime(new Date(current.saved_at))}. Elle
        reprendra au prochain démarrage. Si elle est finie, gardez son bilan.
      </p>
      <TeamScores teams={current.teams} />
      {isKept(reports) ? (
        <p role="status" className="text-sm text-primary">Ce bilan est gardé.</p>
      ) : (
        <Button type="button" disabled={keep.isPending} onClick={() => { keep.mutate(undefined); }}>
          <Save aria-hidden />
          Garder ce bilan
        </Button>
      )}
      {keep.isError && <ErrorState title="Bilan non gardé" error={keep.error} />}
    </Section>
  );
}

/** Where the running game's scores come from, and what they cannot tell yet. */
function scoresSource(saved: string | null, autosave: boolean): string {
  if (saved !== null) {
    return `Scores de la sauvegarde du plugin de ${formatHourMinute(new Date(saved))}, plus les morts vues depuis dans la console. `
      + "Une salle des coffres capturée n’apparaît qu’à la sauvegarde suivante, cinq minutes au plus.";
  }
  return "Kills et morts comptés depuis le lancement, dans la console. " + (autosave
    ? "Une salle des coffres capturée n’apparaît qu’à la première sauvegarde du plugin, cinq minutes au plus après le lancement."
    : "Les salles des coffres capturées restent inconnues : le plugin ne sauvegarde plus depuis l’arrêt de la partie précédente.");
}

/** A finished game: who won (the plugin never says it), the scores, and what to do with them. */
function Report({ server, report }: { server: ServerItem; report: FkReport }) {
  const winner = useFkWinner(server.id, report.id);
  const announce = useFkAnnounceReport(server.id, report.id);
  const remove = useFkDeleteReport(server.id, report.id);
  const [asked, setAsked] = useState(false);
  const question = useId();
  const running = server.status === "running";
  const chosen = winner.isPending ? winner.variables : report.winner;
  const ended = formatDateTime(new Date(report.ended_at));
  const best = bestKillers(report.teams);
  return (
    <div className="space-y-4">
      <p className="text-xs text-muted-foreground">
        Terminée le <time dateTime={report.ended_at}>{ended}</time>{report.day !== null && `, au jour ${String(report.day)}`}
      </p>
      {chosen !== null && (
        <p className="flex items-center gap-3 rounded-lg border px-4 py-3 text-lg font-semibold"
          style={banner(report.teams.find((team) => team.name === chosen)?.color)}>
          <Trophy className="size-5 shrink-0 text-primary" aria-hidden />
          Victoire de l’équipe {chosen}
        </p>
      )}
      <div className="space-y-2">
        <p id={question} className="text-sm font-medium">Qui a gagné ?</p>
        {chosen === null && (
          <p className="text-sm text-muted-foreground">
            {report.standing === null
              ? "Le plugin ne désigne pas de gagnant : choisissez l’équipe."
              : `${report.standing} est la seule équipe dont la salle n’a pas été capturée. À vous de confirmer.`}
          </p>
        )}
        <div role="group" aria-labelledby={question} className="flex flex-wrap gap-2">
          {report.teams.map((team) => (
            <Button key={team.name} type="button" size="sm" variant={chosen === team.name ? "secondary" : "outline"}
              aria-pressed={chosen === team.name}
              className="border aria-pressed:border-primary aria-pressed:bg-primary/15 aria-pressed:text-primary"
              onClick={() => {
                if (winner.isPending) return;
                announce.reset();
                winner.mutate(chosen === team.name ? null : team.name);
              }}>
              <TeamDot color={team.color} />
              {team.name}
            </Button>
          ))}
        </div>
        {winner.isError && <ErrorState title="Gagnant non enregistré" error={winner.error} />}
      </div>
      {best !== null && <p className="text-sm font-medium">{best}</p>}
      <TeamScores teams={report.teams} winner={chosen} />
      {roomsUnknown(report.teams) && (
        <p className="text-xs text-muted-foreground">
          Salles des coffres capturées inconnues : le plugin n’a pas sauvegardé cette partie.
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        <Button type="button" variant="outline" disabled={!running || announce.isPending} onClick={() => { announce.mutate(); }}>
          <Megaphone aria-hidden />
          Annoncer dans le chat
        </Button>
        <Button type="button" variant="ghost" onClick={() => { remove.reset(); setAsked(true); }}>
          <Trash2 aria-hidden />
          Supprimer
        </Button>
      </div>
      {!running && <p className="text-xs text-muted-foreground">Démarrez le serveur pour l’annoncer.</p>}
      {running && chosen === null && !announce.isSuccess && (
        <p className="text-xs text-muted-foreground">Sans gagnant choisi, l’annonce ne donne que les kills.</p>
      )}
      {announce.isSuccess && <p role="status" className="text-sm text-primary">Résultat envoyé dans le chat.</p>}
      {announce.isError && <ErrorState title="Résultat non annoncé" error={announce.error} />}
      {asked && (
        <ConfirmDialog
          title="Supprimer ce bilan ?"
          confirmLabel="Supprimer"
          pending={remove.isPending}
          failure={remove.isError ? { title: "Bilan non supprimé", error: remove.error } : null}
          onCancel={() => { setAsked(false); }}
          onConfirm={() => { remove.mutate(undefined, { onSuccess: () => { setAsked(false); } }); }}
        >
          Les scores de la partie du {ended} seront effacés de MineControl. Le serveur et sa carte ne changent pas.
        </ConfirmDialog>
      )}
    </div>
  );
}

/** One table per team: its players, then its total when it has several. */
function TeamScores({ teams, winner = null }: { teams: readonly FkTeamScore[]; winner?: string | null }) {
  return (
    <div className="grid items-start gap-3 @min-[34rem]/fk:grid-cols-2 @min-[60rem]/fk:grid-cols-3">
      {ranked(teams, winner).map((team) => {
        const total = tally(team);
        return (
          <div key={team.name} className="rounded-lg border px-4 py-3">
            <table className="w-full text-sm">
              <caption className="pb-2 text-left">
                <span className="flex flex-wrap items-center gap-2 font-semibold">
                  <TeamDot color={team.color} />
                  {team.name}
                  {team.captured && <Badge variant="outline" className="font-normal text-muted-foreground">Salle capturée</Badge>}
                </span>
              </caption>
              <thead className="text-xs text-muted-foreground">
                <tr>
                  <th scope="col" className="pb-1 text-left font-medium">Joueur</th>
                  <th scope="col" className="w-14 pb-1 text-right font-medium">Kills</th>
                  <th scope="col" className="w-14 pb-1 text-right font-medium">Morts</th>
                </tr>
              </thead>
              <tbody>
                {team.players.map((player) => (
                  <tr key={player.name} className="border-t">
                    <th scope="row" className="py-1.5 text-left font-normal">{player.name}</th>
                    <td className="py-1.5 text-right tabular-nums">{player.kills}</td>
                    <td className="py-1.5 text-right tabular-nums">{player.deaths}</td>
                  </tr>
                ))}
              </tbody>
              {team.players.length > 1 && (
                <tfoot>
                  <tr className="border-t font-semibold">
                    <th scope="row" className="pt-1.5 text-left">Équipe</th>
                    <td className="pt-1.5 text-right tabular-nums">{total.kills}</td>
                    <td className="pt-1.5 text-right tabular-nums">{total.deaths}</td>
                  </tr>
                </tfoot>
              )}
            </table>
          </div>
        );
      })}
    </div>
  );
}

function TeamDot({ color }: { color: string | null }) {
  return <span className="size-3 shrink-0 rounded-full border bg-muted" style={color ? { backgroundColor: color } : undefined} aria-hidden />;
}

/** The winner's line wears the team's colour, faintly: the text stays readable in every theme. */
function banner(color: string | null | undefined) {
  if (!color) return undefined;
  return {
    borderColor: `color-mix(in srgb, ${color} 55%, transparent)`,
    backgroundColor: `color-mix(in srgb, ${color} 14%, transparent)`,
  };
}
