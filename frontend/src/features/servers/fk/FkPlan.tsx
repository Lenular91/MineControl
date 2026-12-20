import { RotateCcw } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import type { FkView } from "@/api/queries";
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

export function FkPlan({ side, draft, area }: { side: number; draft: TeamsDraft; area: FkView["arena"] }) {
  const cx = area?.x ?? 0;
  const cz = area?.z ?? 0;
  const [current, setCurrent] = useState(0);
  const teams = draft.teams;
  const active = teams[current];
  if (!active) return null;
  const move = (x: number, z: number) => {
    const limit = Math.max(0, side / 2 - active.radius - 1);
    const bound = (v: number) => Math.round(Math.max(-limit, Math.min(v, limit)));
    draft.setTeams(teams.map((team, i) => i === current ? { ...team, x: cx + bound(x - cx), z: cz + bound(z - cz), manual: true } : team));
  };
  return (
    <div className="grid items-center gap-4 @min-[32rem]/fk:grid-cols-2">
      <button type="button" className="relative mx-auto block aspect-square w-full max-w-80 cursor-crosshair overflow-hidden rounded-xl border border-primary/40 bg-background focus-visible:ring-2 focus-visible:ring-ring"
        aria-label={`Plan des bases, déplacer ${active.name}`}
        onKeyDown={(event) => {
          if (!["ArrowLeft","ArrowRight","ArrowUp","ArrowDown"].includes(event.key)) return;
          event.preventDefault();
          const step = event.shiftKey ? 10 : 1;
          move(active.x + (event.key === "ArrowRight" ? step : event.key === "ArrowLeft" ? -step : 0),
            active.z + (event.key === "ArrowDown" ? step : event.key === "ArrowUp" ? -step : 0));
        }}
        onClick={(event) => {
          if (!event.detail) return;
          const box = event.currentTarget.getBoundingClientRect();
          move(cx + ((event.clientX - box.left) / box.width - 0.5) * side, cz + ((event.clientY - box.top) / box.height - 0.5) * side);
        }}>
        <svg aria-hidden className="size-full text-primary" viewBox="0 0 300 300">
          {Array.from({ length: 19 }, (_, i) => (i + 1) * 15).map((v) =>
            <path key={v} d={`M0 ${String(v)}H300 M${String(v)} 0V300`} stroke="currentColor" opacity={v === 150 ? 0.45 : 0.1} />)}
          {!area && !teams.some((team) => team.manual) && (
            <circle cx="150" cy="150" r="90" fill="none" stroke="currentColor" strokeDasharray="4 5" opacity=".5" />
          )}
          <circle cx="150" cy="150" r="3" fill="currentColor" />
          <text x="150" y="15" fontSize="11" fill="currentColor" textAnchor="middle">N</text>
          {teams.map((team, i) => {
            const color = COLOR_LABELS[team.color]?.swatch ?? "currentColor";
            const scale = 300 / side;
            const size = Math.max(0,team.radius * scale);
            return (
              <g key={i} transform={`translate(${String(150+(team.x-cx)*scale)},${String(150+(team.z-cz)*scale)})`}>
                <rect x={-size} y={-size} width={size*2} height={size*2} stroke={color} fill={color} fillOpacity=".25" />
                <circle r={current === i ? 12 : 9} fill="var(--background)" stroke={color} strokeWidth="3" />
                <text y="4" textAnchor="middle" fill="var(--foreground)" fontSize="11" fontWeight="bold">{i + 1}</text>
              </g>
            );
          })}
        </svg>
      </button>
      <div className="min-w-0 space-y-3">
        <p className="text-sm font-medium">Plan de {side} × {side} blocs</p>
        <p className="text-xs text-muted-foreground">Sélectionnez une équipe, puis cliquez sur le plan ou utilisez les flèches. Le centre correspond à X 0, Z 0. Le relief reste à vérifier en jeu.</p>
        <div className="grid gap-1">
          {teams.map((team, i) => (
            <button type="button" key={i} aria-pressed={i === current} onClick={() => { setCurrent(i); }}
              className={cn("flex flex-wrap items-center gap-2 rounded-md border px-2 py-1.5 text-left text-sm", current === i && "border-primary/40 bg-primary/10")}>
              <span className="size-2.5 rounded-full ring-1 ring-border" style={{ backgroundColor: COLOR_LABELS[team.color]?.swatch }} />
              <span className="min-w-0 wrap-anywhere">{i + 1}. {team.name}</span>
              <span className="ml-auto text-xs text-muted-foreground tabular-nums">{team.x}, {team.z}</span>
            </button>
          ))}
        </div>
        {!area && <Button type="button" size="sm" variant="outline" onClick={() => {
          draft.setTeams(circle(draft, 0.3 * side));
        }}><RotateCcw aria-hidden />Répartir en cercle</Button>}
        {!area && teams.length > 1 && <GroupPlan side={side} draft={draft} />}
      </div>
    </div>
  );
}
