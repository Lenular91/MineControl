import type { ReactNode } from "react";

import { useSaveVitalsSettings, useVitalsDetails, type Vitals, type VitalsDetails } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { formatTime } from "@/lib/format";

import { MISSING, formatMs, formatNumber, worldName } from "./vitals";

const COUNT = new Intl.NumberFormat("fr-FR");
const UNKNOWN = "Inconnu";
const WIDE = "@min-[44rem]/diagnostic:col-span-2";

function Section({ title, className, children }: { title: string; className?: string; children: ReactNode }) {
  return (
    <Card className={`gap-4 py-5 ${className ?? ""}`}>
      <CardHeader className="px-5"><CardTitle><h3>{title}</h3></CardTitle></CardHeader>
      <CardContent className="space-y-3 px-5 text-sm">{children}</CardContent>
    </Card>
  );
}

function Figures({ rows, wide = false }: { rows: [string, string][]; wide?: boolean }) {
  return (
    <dl className={wide ? "grid gap-x-10 gap-y-1.5 @min-[44rem]/diagnostic:grid-cols-2" : "space-y-1.5"}>
      {rows.map(([label, value]) => (
        <div key={label} className="flex justify-between gap-3">
          <dt className="text-muted-foreground">{label}</dt>
          <dd className="text-right font-medium tabular-nums">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

const Unavailable = ({ why }: { why: keyof typeof MISSING }) => (
  <p className="text-muted-foreground">Non disponible. {MISSING[why]}</p>
);

/** Java stops the game for a moment each time it cleans its memory. */
function CleaningCard({ vitals }: { vitals: Vitals }) {
  const gc = vitals.gc;
  if (!gc) return <Section title="Nettoyage de la mémoire" className={WIDE}><Unavailable why={vitals.gc_missing ?? "waiting"} /></Section>;
  const ms = (value: number | null) => (value === null ? "Aucune pause" : formatMs(value));
  return (
    <Section title="Nettoyage de la mémoire" className={WIDE}>
      <Figures
        wide
        rows={[
          [`Pauses en ${String(gc.minutes)} minutes`, COUNT.format(gc.recent_pauses)],
          ["Durée moyenne", ms(gc.recent_average_ms)],
          ["La plus longue", ms(gc.recent_longest_ms)],
          ["Depuis le démarrage", `${COUNT.format(gc.pauses)} pauses, ${formatMs(gc.total_ms)}`],
          ["Part du temps", gc.share_percent === null ? UNKNOWN : `${formatNumber(gc.share_percent)} %`],
          ["Nettoyages complets", COUNT.format(gc.full)],
        ]}
      />
      {gc.last_at !== null && <p className="text-xs text-muted-foreground">Dernière pause à {formatTime(new Date(gc.last_at))}.</p>}
    </Section>
  );
}

function WorldsCard({ details }: { details: VitalsDetails }) {
  return (
    <Section title="Mondes chargés" className={WIDE}>
      {details.worlds_missing !== null ? (
        <Unavailable why={details.worlds_missing} />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr className="text-left text-xs text-muted-foreground">
                <th className="pb-2 font-medium">Monde</th>
                <th className="pb-2 pl-3 text-right font-medium">Chunks chargés</th>
                <th className="pb-2 pl-3 text-right font-medium">Dont actifs</th>
                <th className="pb-2 pl-3 text-right font-medium">Entités</th>
              </tr>
            </thead>
            <tbody>
              {details.worlds.map((world) => (
                <tr key={world.world} className="border-t tabular-nums">
                  <th scope="row" className="py-2 text-left font-normal wrap-anywhere">{worldName(world.world)}</th>
                  <td className="py-2 pl-3 text-right">{COUNT.format(world.loaded_chunks)}</td>
                  <td className="py-2 pl-3 text-right">{world.ticking_chunks === null ? UNKNOWN : COUNT.format(world.ticking_chunks)}</td>
                  <td className="py-2 pl-3 text-right">{world.entities === null ? UNKNOWN : COUNT.format(world.entities)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="text-xs text-muted-foreground">
        Un chunk est un morceau de monde de 16 blocs sur 16. Les entités sont les joueurs, les créatures, les objets au
        sol et les décors animés des chunks chargés.
      </p>
    </Section>
  );
}

function ArenasCard({ details }: { details: VitalsDetails }) {
  const arenas = details.arenas;
  if (!arenas) return <Section title="Arènes"><Unavailable why={details.arenas_missing ?? "waiting"} /></Section>;
  const none = arenas.awake.length + arenas.waking.length === 0;
  return (
    <Section title="Arènes">
      <Figures
        rows={[
          ["Actives", COUNT.format(arenas.awake.length)],
          ["En cours de chargement", COUNT.format(arenas.waking.length)],
          ["Endormies", arenas.asleep === null ? UNKNOWN : COUNT.format(arenas.asleep)],
        ]}
      />
      {none ? (
        <p className="text-muted-foreground">Une arène se charge quand un joueur y entre, puis se rendort.</p>
      ) : (
        <ul className="space-y-1" aria-label="Arènes chargées">
          {arenas.waking.map((name) => <li key={name}>{name} <span className="text-muted-foreground">(chargement)</span></li>)}
          {arenas.awake.map((name) => <li key={name}>{name}</li>)}
        </ul>
      )}
    </Section>
  );
}

const SHOWN_WAKES = 8;

function WakesCard({ wakes }: { wakes: NonNullable<VitalsDetails["wakes"]> }) {
  const longest = Math.max(...wakes.map((wake) => wake.ms));
  return (
    <Section title="Temps de réveil des cartes">
      {wakes.length === 0 ? (
        <p className="text-muted-foreground">Aucune carte ne s’est réveillée depuis le démarrage.</p>
      ) : (
        <>
          <ol className="space-y-2" aria-label="Derniers réveils">
            {wakes.slice(0, SHOWN_WAKES).map((wake, index) => (
              <li key={`${wake.arena}-${String(wakes.length - index)}`} className="space-y-1">
                <p className="flex justify-between gap-3">
                  <span className="min-w-0 truncate" title={wake.arena}>{wake.arena}</span>
                  <span className="font-medium tabular-nums">{formatMs(wake.ms)}</span>
                </p>
                <div className="h-1 rounded-full bg-muted" aria-hidden>
                  <div className="h-full rounded-full bg-chart-1" style={{ width: `${String((wake.ms / Math.max(longest, 1)) * 100)}%` }} />
                </div>
              </li>
            ))}
          </ol>
          <p className="text-xs text-muted-foreground">Du premier joueur qui entre jusqu’à la carte prête.</p>
        </>
      )}
    </Section>
  );
}

function Details({ vitals, minigames }: { vitals: Vitals; minigames: boolean }) {
  const query = useVitalsDetails(vitals.server_id);
  return (
    <div className="grid items-start gap-4 @min-[44rem]/diagnostic:grid-cols-2">
      {query.isPending ? (
        <Skeleton className="h-48 @min-[44rem]/diagnostic:col-span-2" aria-busy="true" aria-label="Chargement des mondes" />
      ) : query.data ? (
        <>
          <WorldsCard details={query.data} />
          {minigames && <ArenasCard details={query.data} />}
          {minigames && query.data.wakes !== null && <WakesCard wakes={query.data.wakes} />}
        </>
      ) : (
        <ErrorState title="Impossible de lire les mondes" error={query.error} onRetry={() => void query.refetch()} />
      )}
      <CleaningCard vitals={vitals} />
    </div>
  );
}

/** What few people need, and what costs a little more to ask: only on demand. */
export function AdvancedVitals({ vitals, minigames }: { vitals: Vitals; minigames: boolean }) {
  const save = useSaveVitalsSettings(vitals.server_id);
  const { level } = vitals.settings;
  if (level === "off") return null;
  return (
    <section className="space-y-3" aria-label="Mesures avancées">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0 flex-1 basis-64">
          <h2 className="font-semibold">Mesures avancées</h2>
          <p className="text-sm text-muted-foreground">
            {minigames ? "Les mondes, les arènes et le nettoyage de la mémoire." : "Les mondes et le nettoyage de la mémoire."}
            {level === "essential" && " Elles interrogent le serveur un peu plus, tant que cette page est ouverte."}
          </p>
        </div>
        <Button
          type="button"
          size="sm"
          variant={level === "essential" ? "outline" : "ghost"}
          disabled={save.isPending}
          onClick={() => { save.mutate({ ...vitals.settings, level: level === "essential" ? "advanced" : "essential" }); }}
        >
          {level === "essential" ? "Afficher" : "Masquer"}
        </Button>
      </div>
      {save.isError && <ErrorState title="Réglage non enregistré" error={save.error} />}
      {level === "advanced" && <Details vitals={vitals} minigames={minigames} />}
    </section>
  );
}
