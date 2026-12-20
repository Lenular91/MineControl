import { ExternalLink, Map, Shuffle, Users } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input, NativeSelect } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import type { FkChoice } from "./form";
import { lineup, maps, namesOf, rosterIssue, shuffledSeats, supportsOldschool, teamNames } from "./fkFormat";

export function FkLineup({ fk, version, change }: { fk: FkChoice; version: string; change: (choice: FkChoice) => void }) {
  const names = namesOf(fk);
  const groups = lineup(fk);
  const issue = rosterIssue(fk);
  const update = (patch: Partial<FkChoice>) => { change({ ...fk, ...patch }); };
  const eligible = maps.filter((item) => item.bases >= fk.count && (item.id !== "oldschool" || supportsOldschool(version)));
  const count = Number.isInteger(fk.expectedPlayers) ? Math.min(10, Math.max(fk.expectedPlayers, 2)) : 2;
  return (
    <section className="min-w-0 space-y-4 rounded-xl border bg-muted/10 p-4 text-sm sm:col-span-2" aria-label="Format du Fallen Kingdom">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <label className="space-y-2 font-medium">
          <span className="flex items-center gap-2"><Users className="size-4 text-primary" />Nombre d’équipes</span>
          <NativeSelect className="w-full" value={String(fk.count)} onChange={(e) => {
            const n = Number(e.target.value);
            update({ count: n, seats: [], map: eligible.some((m) => m.id === fk.map && m.bases >= n) ? fk.map : "" });
          }}>
            {teamNames.slice(1, count).map((_, i) => <option key={i} value={i + 2}>{i + 2} équipes</option>)}
          </NativeSelect>
        </label>
        {fk.expectedPlayers >= fk.count && fk.expectedPlayers <= 40 && (
          <span className="rounded-lg bg-primary/10 px-3 py-2 font-medium text-primary">
            {groups.map((_, i) => Math.floor(fk.expectedPlayers / fk.count) + Number(i < fk.expectedPlayers % fk.count)).join(" v ")}
          </span>
        )}
      </div>
      <div className="space-y-2 border-t pt-4">
        <h3 className="flex items-center gap-2 font-medium"><Map className="size-4 text-primary" />Cartes pour {fk.count} équipes</h3>
        <div className="grid gap-2 sm:grid-cols-2">
          {eligible.map((map) => (
            <div className={cn("min-w-0 rounded-lg border p-3", fk.map === map.id && "border-primary/60 bg-primary/10")} key={map.id}>
              <label className="flex cursor-pointer items-start gap-2">
                <input type="radio" name="map" checked={fk.map === map.id} className="mt-1 accent-primary" onChange={() => { update({ map: map.id }); }} />
                <span className="space-y-1">
                  <span className="block font-medium">{map.name}</span>
                  <span className="block text-xs text-muted-foreground">{map.theme} · {map.bases} bases</span>
                  <span className={cn("block text-xs", map.bases === fk.count ? "text-primary" : "text-muted-foreground")}>
                    {map.bases === fk.count ? "Format exact" : `${String(fk.count)} emplacements à choisir`}
                  </span>
                </span>
              </label>
              <a href={map.url} target="_blank" rel="noopener noreferrer" className="mt-2 inline-flex items-center gap-1 pl-5 text-xs text-primary hover:underline">
                Fiche de {map.author} <ExternalLink className="size-3" />
              </a>
            </div>
          ))}
        </div>
        <label className="flex cursor-pointer items-center gap-2 rounded-lg border p-3">
          <input type="radio" name="map" checked={!fk.map} className="accent-primary" onChange={() => { update({ map: "" }); }} />
          Monde généré ou autre carte locale
        </label>
        <p className="text-xs text-muted-foreground">
          {fk.count === 2 && !supportsOldschool(version) && "Pour Oldschool d’Endorah, choisissez la version 26.3 de Minecraft. "}
          Les cartes sont triées par nombre de bases. Téléchargez le ZIP chez l’auteur puis importez-le dans « Carte et bases ».
          Vérifiez la version et les emplacements sur le terrain.
        </p>
      </div>
      <label className="block space-y-1.5 border-t pt-4 font-medium">Maître du jeu (facultatif)
        <span className="block text-xs font-normal text-muted-foreground">Une place supplémentaire lui est réservée. « Préparer » lui donnera les droits d’opérateur.</span>
        <Input placeholder="Pseudo hors équipe" maxLength={16} value={fk.host} onChange={(e) => { update({ host: e.target.value.trim() }); }} />
      </label>
      <label className="block space-y-1.5 font-medium">Pseudos des joueurs
        <textarea className="block w-full resize-y rounded-md border bg-background p-3 font-normal" rows={2}
          placeholder="Alice, Bob, Camille… ou complétez après la création" maxLength={900}
          value={fk.roster} onChange={(e) => { update({ roster: e.target.value, seats: [] }); }} />
      </label>
      {issue && <p role="alert" className="text-warning">{issue}</p>}
      {!!names.length && !issue && (
        <>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs text-muted-foreground">{names.length} / {fk.expectedPlayers} joueurs répartis</span>
            <Button type="button" size="sm" variant="outline" onClick={() => { update({ seats: shuffledSeats(names.length, fk.count) }); }}>
              <Shuffle />Tirage au sort
            </Button>
          </div>
          <div className="grid gap-2 sm:grid-cols-2">
            {names.map((name, i) => (
              <label key={name} className="flex min-w-0 flex-wrap items-center justify-between gap-2 rounded-lg border px-3 py-2">
                {name}
                <NativeSelect aria-label={`Équipe de ${name}`} className="w-28" value={String(fk.seats[i] ?? i % fk.count)}
                  onChange={(e) => {
                    const seats = names.map((_, n) => fk.seats[n] ?? n % fk.count);
                    seats[i] = Number(e.target.value);
                    update({ seats });
                  }}>
                  {groups.map((_, n) => <option key={n} value={n}>{teamNames[n]}</option>)}
                </NativeSelect>
              </label>
            ))}
          </div>
          <p className="text-xs text-muted-foreground">{groups.map((team, i) => `${teamNames[i] ?? ""} · ${String(team.length)}`).join("   /   ")}</p>
        </>
      )}
    </section>
  );
}
