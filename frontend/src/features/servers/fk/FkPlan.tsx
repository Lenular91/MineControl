import { RotateCcw } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import { ApiError } from "@/api/client";
import { useFkUseSites, type FkView, type TerrainQuery } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import type { detectPlan } from "./fkDetection";
import { FkMap } from "./FkMap";
import type { TeamsDraft } from "./FallenKingdomTab";
import { COLOR_LABELS } from "./fkLabels";

function circle(draft: TeamsDraft, distance: number, center?: { x: number; z: number }) {
  return draft.teams.map((team, i) => {
    const angle = (2 * Math.PI * i) / draft.teams.length;
    return {
      ...team,
      x: (center?.x ?? 0) + Math.round(distance * Math.cos(angle)),
      z: (center?.z ?? 0) + Math.round(distance * Math.sin(angle)),
      manual: center !== undefined,
    };
  });
}

function GroupPlan({ side, draft }: { side: number; draft: TeamsDraft }) {
  const [x, setX] = useState("0");
  const [z, setZ] = useState("0");
  const teams = draft.teams;
  // At least ten blocks between the enclosing circles of adjacent square bases.
  const radius = Math.max(...teams.map((team) => team.radius));
  const minimum = Math.ceil((Math.SQRT2 * radius + 6) / Math.sin(Math.PI / teams.length));
  const available = side / 2 - Math.max(Math.abs(Number(x)), Math.abs(Number(z))) - radius - 1;
  const distance = Math.min(available, Math.max(minimum, Math.round(0.15 * side)));
  const valid = [x, z].every((v) => /^-?\d{1,4}$/.test(v)) && distance >= minimum;
  return (
    <details className="space-y-2 text-sm">
      <summary className="cursor-pointer text-primary">Rapprocher les bases du groupe</summary>
      <p className="text-xs text-muted-foreground">
        Indiquez le point de rendez-vous en jeu. La bordure reste centrée en 0, 0.
      </p>
      <div className="grid grid-cols-2 gap-2">
        <label>X du groupe
          <Input type="number" step={1} value={x} onChange={(e) => { setX(e.target.value); }} />
        </label>
        <label>Z du groupe
          <Input type="number" step={1} value={z} onChange={(e) => { setZ(e.target.value); }} />
        </label>
      </div>
      {valid ? (
        <p className="text-xs text-muted-foreground">Chaque base sera à environ {distance} blocs du groupe.</p>
      ) : (
        <p role="alert" className="text-xs text-warning">Vérifiez les coordonnées et prévoyez assez de place jusqu’à la bordure pour toutes les bases.</p>
      )}
      <Button type="button" size="sm" variant="outline" disabled={!valid} onClick={() => {
        draft.setTeams(circle(draft, distance, { x: Number(x), z: Number(z) }));
      }}>Placer autour du groupe</Button>
    </details>
  );
}

interface PlanProps {
  plan: ReturnType<typeof detectPlan>;
  view: FkView;
  draft: TeamsDraft;
  terrain: TerrainQuery;
  serverId: string;
  stopped: boolean;
  locked: boolean;
  manual: boolean;
  setManual: (value: boolean) => void;
}

export function FkPlan({ serverId, view, draft, terrain, stopped, locked, manual, setManual, plan }: PlanProps) {
  const [selected, setCurrent] = useState(0);
  const current = selected < draft.teams.length ? selected : 0;
  const [focus, setFocus] = useState<{ x: number; z: number; radius: number } | null>(null);
  const apply = useFkUseSites(serverId);
  const [rescanned, setRescanned] = useState(false);
  // The backend keeps only the latest analysis: when the world or the teams
  // changed since, read the terrain again instead of showing a dead end.
  const use = (token: string) => {
    setRescanned(false);
    apply.mutate(token, {
      onError: (error) => {
        if (!(error instanceof ApiError) || error.code !== "fk_scan_changed") return;
        apply.reset();
        setRescanned(true);
        void terrain.refetch();
      },
    });
  };
  const { scan, count, saved, mismatch, capacity, canSuggest, preview } = plan;
  const side = view.border_side;
  const area = view.arena;
  const cx = area?.x ?? 0;
  const cz = area?.z ?? 0;
  const editing = !locked && (!scan || manual || draft.dirty || !count) && !terrain.isFetching;
  const teams = draft.teams.map((team,i) => {
    const site = preview && scan?.assigned[i];
    return site ? { ...team, ...site } : team;
  });
  const active = teams[current];
  const suggested = preview && stopped && !area ? scan?.proposed : null;
  const outside = !suggested && !!scan?.assigned.some(s => Math.max(Math.abs(s.x-cx),Math.abs(s.z-cz)) + s.radius >= side/2);
  const hold = !stopped && (Boolean(view.requested_map) || outside);
  const move = (x: number, z: number) => {
    if (!active || !editing) return;
    const limit = Math.max(0, Math.ceil(side / 2 - active.radius) - 1);
    const bound = (v: number) => Math.round(Math.max(-limit, Math.min(v, limit)));
    draft.setTeams(teams.map((team, i) => i === current ? { ...team, x: cx + bound(x - cx), z: cz + bound(z - cz), manual: true } : team));
  };
  return (
    <div className="grid items-start gap-4 @min-[38rem]/fk:grid-cols-[minmax(0,1.7fr)_minmax(15rem,1fr)]">
      <FkMap world={{ serverId, running: !stopped }} terrain={terrain} view={suggested ? { ...view, arena: suggested, border_side: suggested.side } : view}
        teams={teams} focus={focus} selected={current} label={active && editing ? `Plan des bases, déplacer ${active.name}` : "Plan des bases"}
        choose={!editing || !active ? undefined : move} />
      <div className="min-w-0 space-y-3">
        {scan && <div className="space-y-1">
          <h4 className="font-semibold">{saved ? "Centres enregistrés" : preview ? `${String(count)} bases détectées` : count ? "Mon plan" : "Aucune base reconnue"}</h4>
          <p className="text-sm text-muted-foreground">
            {saved ? "Les centres et les rayons correspondent au terrain."
              : !count ? "Aucune série de plateformes carrées identiques. Ajustez les repères sur le terrain."
              : !teams.length ? "Créez vos équipes pour attribuer les bases."
              : mismatch ? `La carte prévue compte ${String(capacity)} bases. Vérifiez le monde choisi.`
              : count < teams.length ? "Il manque des bases pour cette répartition. Changez de carte ou réduisez le nombre d’équipes."
              : draft.dirty ? "Enregistrez vos changements avant d’utiliser la détection."
              : preview ? "Vérifiez les repères. La validation remplace les positions et les rayons des équipes, sans ajouter de murs."
              : "Positions des équipes sur le monde actif."}
          </p>
        </div>}
        {scan && count > 0 && count !== teams.length && <p className="text-xs text-muted-foreground">Les cercles pointillés indiquent les autres emplacements détectés.</p>}
        {teams.length > 0 && <div className="grid gap-1.5">
          {teams.map((team, i) => (
            <button type="button" key={i} aria-pressed={i === current} onClick={() => {
              setCurrent(i);
              if (scan) setFocus({ x: team.x, z: team.z, radius: team.radius });
            }}
              className={cn("flex flex-wrap items-center gap-2 rounded-lg border p-2 text-left text-sm", current === i && "border-primary/50 bg-primary/10")}>
              <span className="grid size-7 place-items-center rounded-full border-2 bg-background text-xs font-bold" style={{ borderColor: COLOR_LABELS[team.color]?.swatch }}>{i+1}</span>
              <span className="min-w-0 flex-1 font-medium wrap-anywhere">{team.name}
                <span className="block text-xs font-normal text-muted-foreground tabular-nums">X {team.x} · Z {team.z}</span>
              </span>
              <span className="text-xs text-muted-foreground">Rayon {team.radius}</span>
            </button>
          ))}
        </div>}
        {active && editing && <div className="space-y-2 rounded-lg border p-3 text-sm">
          {scan && count > 0 && <label className="grid gap-1">Base de {active.name}
            <select aria-label={`Base de ${active.name}`} className="w-full rounded-md border bg-background p-2" value={scan.sites.findIndex(s => s.x === active.x && s.z === active.z)}
              onChange={event => {
                const site = scan.sites[Number(event.target.value)];
                if (!site) return;
                draft.setTeams(teams.map((team,i) => {
                  const target = i === current ? site : team.x === site.x && team.z === site.z ? active : null;
                  return target ? {...team,x:target.x,z:target.z,radius:target.radius,manual:true,block:null} : team;
                }));
                setFocus(site);
              }}>
              <option value="-1" disabled>Centre personnalisé</option>
              {scan.sites.map((s,i) => <option key={i} value={i}>
                {i+1} · X {s.x} Z {s.z} {teams.find(t => t.x === s.x && t.z === s.z)?.name}
              </option>)}
            </select>
            <span className="text-xs text-muted-foreground">Choisir une base occupée échange les deux emplacements.</span>
          </label>}
          <label className="flex flex-wrap items-center gap-2">Rayon de {active.name}
            <input aria-label={`Rayon de ${active.name}`} type="number" min={4} max={200} className="w-20 rounded-md border bg-background px-2 py-1"
              value={active.radius || ""} onChange={event => {
                const radius = Number(event.target.value);
                draft.setTeams(teams.map((team,i) => i === current ? {...team, radius} : team));
              }}/>
            <span className="text-xs text-muted-foreground">Carré de {active.radius*2+1} × {active.radius*2+1}</span>
          </label>
        </div>}
        {preview && scan && <div className="space-y-2">
          <p className="text-xs text-muted-foreground">{suggested ? `Bordure proposée · ${String(suggested.side)} blocs, centre ${String(suggested.x)}, ${String(suggested.z)}`
            : `Bordure conservée · ${String(side)} blocs`}</p>
          {(hold || outside) && <p className="text-xs text-warning">{hold ? "Arrêtez le serveur pour adapter la bordure." : "Agrandissez la bordure pour inclure ces centres."}</p>}
          <Button type="button" className="w-full" disabled={hold || outside || terrain.isFetching || apply.isPending}
            onClick={() => { use(scan.token); }}>Utiliser les {teams.length} bases</Button>
          {rescanned && <p role="status" className="text-xs text-muted-foreground">
            {terrain.isFetching ? "Le monde ou les équipes ont changé : nouvelle analyse en cours…"
              : "Le monde ou les équipes avaient changé : l’analyse a été relancée. Vérifiez les repères puis cliquez de nouveau."}
          </p>}
          {apply.error && <ErrorState title="Plan non enregistré" error={apply.error} />}
        </div>}
        {!locked && !!count && !draft.dirty && teams.length >= 2 && <Button type="button" variant="outline" size="sm" onClick={() => { setManual(!manual); }}>
          {manual ? canSuggest ? "Voir la détection" : "Fin des réglages" : preview ? "Garder mon plan" : "Ajuster les centres"}</Button>}
        <p className="text-xs text-muted-foreground">{scan && teams.length > 0 && "Sélectionnez une équipe pour zoomer sur sa base. "}Glissez pour explorer. Utilisez la molette ou pincez pour zoomer.
          {active && editing && ` Cliquez sur le terrain ou utilisez les flèches pour déplacer ${active.name}.`}</p>
        {!area && editing && teams.length >= 2 && <>
          <Button type="button" size="sm" variant="outline" onClick={() => {
            draft.setTeams(circle(draft, 0.3 * side));
          }}><RotateCcw aria-hidden />Répartir en cercle</Button>
          <GroupPlan side={side} draft={draft} />
        </>}
      </div>
    </div>
  );
}
