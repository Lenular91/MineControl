import { Crosshair, LoaderCircle, Minus, Plus, Save, ScanLine, ScanSearch } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { errorMessage } from "@/api/client";
import { useFkSaveWorld, type FkView, type TerrainQuery } from "@/api/queries";
import { Button } from "@/components/ui/button";
import { COLOR_LABELS } from "./fkLabels";

interface Point { x: number; z: number }
type Camera = Point & { zoom: number };
interface Props {
  terrain: TerrainQuery;
  view: FkView;
  teams: FkView["teams"];
  label: string;
  selected?: number;
  focus?: (Point & { radius: number }) | null;
  choose: ((x: number, z: number) => void) | undefined;
  /** Points shown on top of the bases; a click near one picks it instead of choosing a block. */
  markers?: Marker[];
  pick?: (key: string) => void;
  players?: PlayerPin[];
  inspect?: (name: string) => void;
  /** A running server can write its world on request, before the map is read again. */
  world?: { serverId: string; running: boolean };
}
export interface Marker { key: string; x: number; z: number; label: string }
export interface PlayerPin extends Point { name: string; color: string; active: boolean }

const center = { x: 0.5, z: 0.5 };
const home = { ...center, zoom: 1 };

function relative(event: MouseEvent | React.PointerEvent, element: HTMLElement) {
  const box = element.getBoundingClientRect();
  return { x: (event.clientX - box.left) / box.width, z: (event.clientY - box.top) / box.height };
}

// Keep the block under the pointer stationary, also when zooming near an edge.
function scale(cam: Camera, amount: number, anchor = center): Camera {
  const zoom = Math.max(1, Math.min(64, cam.zoom * amount));
  const offset = 1 / cam.zoom - 1 / zoom;
  return { zoom, x: cam.x + (anchor.x - 0.5) * offset, z: cam.z + (anchor.z - 0.5) * offset };
}

function between(points: Map<number, Point>) {
  const [a, b] = Array.from(points.values());
  if (!a || !b) return null;
  return { x: (a.x+b.x)/2, z: (a.z+b.z)/2, distance: Math.hypot(a.x-b.x, a.z-b.z) };
}

function SaveWorld({ serverId }: { serverId: string }) {
  const save = useFkSaveWorld(serverId);
  return <>
    <Button type="button" size="sm" variant="ghost" disabled={save.isPending} onClick={() => { save.mutate(); }}
      title="Le serveur écrit les chunks chargés. Peut faire saccader le jeu un instant.">
      {save.isPending ? <LoaderCircle className="animate-spin" /> : <Save />} Enregistrer le monde
    </Button>
    {save.isSuccess && <span role="status" className="self-center text-xs text-success">Monde enregistré : relisez la carte.</span>}
    {save.error && <span role="alert" className="basis-full text-xs text-destructive">{errorMessage(save.error)}</span>}
  </>;
}

export function FkMap(props: Props) {
  const { terrain, view } = props;
  const scan = terrain.data?.world === view.world && !terrain.isError ? terrain.data : undefined;
  return (
    <div className="min-w-0 space-y-2">
      <Viewport key={scan?.token ?? view.world} {...props} />
      <div className="flex flex-wrap items-center justify-between gap-1 text-xs text-muted-foreground">
        <span className="min-w-0 flex-1" role="status">
          {terrain.isFetching ? "Lecture des régions du monde…"
            : scan ? `Terrain sauvegardé · ${String(scan.size)} × ${String(scan.size)} blocs` : "Plan sans terrain"}
        </span>
        <span className="flex flex-wrap gap-1">
          {props.world?.running && <SaveWorld serverId={props.world.serverId} />}
          <Button type="button" size="sm" variant="ghost" disabled={terrain.isFetching}
            onClick={() => { void terrain.refetch(); }}>
            {terrain.isFetching ? <LoaderCircle className="animate-spin" /> : <ScanSearch />} Relire la carte
          </Button>
        </span>
      </div>
      {terrain.isError && <p className="text-xs text-muted-foreground">{errorMessage(terrain.error)}</p>}
      {scan && (scan.skipped > 0 || scan.clipped) && <p className="text-xs text-warning">
        Aperçu partiel. {scan.clipped && "Le monde dépasse la zone analysée. "}{scan.skipped > 0 && "Certaines régions sont illisibles."}
      </p>}
    </div>
  );
}

function Viewport({ terrain, view, teams, label, selected, choose, focus, markers = [], pick, players = [], inspect }: Props) {
  const scan = terrain.data?.world === view.world && !terrain.isError ? terrain.data : undefined;
  const [cam, setCam] = useState(home);
  const [cursor, setCursor] = useState<Point | null>(null);
  const map = useRef<HTMLButtonElement>(null);
  const fingers = useRef(new Map<number, Point>());
  const start = useRef<Point | null>(null);
  const target = selected === undefined ? undefined : teams[selected];
  const side = scan?.size ?? view.border_side;
  const cx = view.arena?.x ?? 0, cz = view.arena?.z ?? 0;
  const left = scan ? scan.x - 0.5 : cx - side / 2;
  const top = scan ? scan.z - 0.5 : cz - side / 2;
  const [previousFocus, setPreviousFocus] = useState(focus);
  if (previousFocus !== focus) {
    setPreviousFocus(focus);
    if (focus) setCam({
      zoom: Math.min(64, Math.max(1, side / Math.max(48, 4*focus.radius))),
      x: (focus.x - left)/side, z: (focus.z - top)/side,
    });
  }
  const unit = 512 * cam.zoom / side;
  const X = (x: number) => 256 + (x - left - side * cam.x) * unit;
  const Z = (z: number) => 256 + (z - top - side * cam.z) * unit;
  function block(point: Point) {
    return {
      x: Math.round(left + (cam.x + (point.x - 0.5) / cam.zoom) * side),
      z: Math.round(top + (cam.z + (point.z - 0.5) / cam.zoom) * side),
    };
  }
  useEffect(() => {
    const element = map.current;
    if (!element) return;
    function wheel(event: WheelEvent) {
      if (!element || event.ctrlKey || !event.deltaY) return;
      event.preventDefault();
      const anchor = relative(event, element);
      setCam(c => scale(c, event.deltaY < 0 ? 1.35 : 1/1.35, anchor));
    }
    element.addEventListener("wheel", wheel, { passive: false });
    return () => { element.removeEventListener("wheel", wheel); };
  }, []);

  const zoom = (amount: number) => { setCam(c => scale(c, amount)); };
  const border = view.border_side;
  return (
    <div className="relative isolate">
      <button ref={map} type="button" aria-label={label}
        className="relative block aspect-square w-full touch-none cursor-grab overflow-hidden rounded-xl border bg-background select-none focus-visible:ring-2 focus-visible:ring-ring active:cursor-grabbing"
        onKeyDown={(e) => {
          if (e.key === "+" || e.key === "=") zoom(2);
          else if (e.key === "-") zoom(0.5);
          else if (e.key === "0") setCam(home);
          else if (e.key.startsWith("Arrow")) {
            const dx = Number(e.key === "ArrowRight") - Number(e.key === "ArrowLeft");
            const dz = Number(e.key === "ArrowDown") - Number(e.key === "ArrowUp");
            const step = e.shiftKey ? 10 : 1;
            if (choose && target) choose(target.x + dx*step, target.z + dz*step);
            else setCam(c => ({ ...c, x: c.x + dx/(8*c.zoom), z: c.z + dz/(8*c.zoom) }));
          } else return;
          e.preventDefault();
        }}
        onPointerDown={(e) => {
          if (e.button !== 0) return;
          e.currentTarget.setPointerCapture(e.pointerId);
          const point = relative(e, e.currentTarget);
          fingers.current.set(e.pointerId, point);
          start.current = fingers.current.size === 1 ? point : null;
        }}
        onPointerMove={(e) => {
          const point = relative(e, e.currentTarget);
          const prev = fingers.current.get(e.pointerId);
          if (!prev) { setCursor(block(point)); return; }
          const origin = start.current;
          if (origin && Math.hypot(point.x-origin.x, point.z-origin.z) * e.currentTarget.clientWidth < 5) return;
          start.current = null;
          setCursor(null);
          const before = between(fingers.current);
          fingers.current.set(e.pointerId, point);
          const after = between(fingers.current);
          if (before && after && before.distance > 0) {
            setCam(c => scale(c, after.distance/before.distance, before));
          } else {
            setCam(c => ({ ...c, x: c.x + (prev.x-point.x)/c.zoom, z: c.z + (prev.z-point.z)/c.zoom }));
          }
        }}
        onPointerLeave={() => { setCursor(null); }}
        onLostPointerCapture={(e) => { fingers.current.delete(e.pointerId); start.current = null; }}
        onPointerUp={(e) => {
          if (!fingers.current.delete(e.pointerId) || !start.current) return;
          const point = relative(e, e.currentTarget);
          const origin = start.current;
          start.current = null;
          if (Math.hypot(point.x-origin.x, point.z-origin.z)*e.currentTarget.clientWidth >= 5) return;
          if (inspect) {
            const near = players.map(p => ({ p, d: Math.hypot(X(p.x) - point.x*512, Z(p.z) - point.z*512) }))
              .filter(({ d }) => d <= 12).sort((a, b) => a.d - b.d)[0];
            if (near) { inspect(near.p.name); return; }
          }
          if (pick) {
            const near = markers.map(m => ({ m, d: Math.hypot(X(m.x) - point.x*512, Z(m.z) - point.z*512) }))
              .filter(({ d }) => d <= 16).sort((a, b) => a.d - b.d)[0];
            if (near) { pick(near.m.key); return; }
          }
          const {x,z} = block(point);
          setCursor({x,z});
          if (!e.currentTarget.matches(":disabled")) choose?.(x,z);
        }}>
        <svg aria-hidden className="pointer-events-none absolute inset-0 size-full text-primary" viewBox="0 0 512 512">
          {scan ? <image href={`data:image/png;base64,${scan.png}`} x={X(left)} y={Z(top)}
            width={side*unit} height={side*unit} style={{ imageRendering: "pixelated" }} />
            : <circle cx={X(cx)} cy={Z(cz)} r={side*unit*0.3} fill="none" stroke="currentColor" opacity=".4" strokeDasharray="4 6" />}
          <rect x={X(cx-border/2)} y={Z(cz-border/2)} width={border*unit} height={border*unit}
            stroke={scan ? "white" : "currentColor"} strokeWidth="2" strokeDasharray="8 6" fill="none" opacity=".75" />
          <path d={`M${String(X(cx)-6)} ${String(Z(cz))}h12 m-6 -6v12`} stroke="white" strokeWidth="2" />
          {scan?.sites.map(site => teams.some(team => team.x === site.x && team.z === site.z) ? null :
            <circle key={`${String(site.x)},${String(site.z)}`} cx={X(site.x)} cy={Z(site.z)} r={Math.max(7, site.radius*unit)}
              stroke="white" fill="#141527" fillOpacity=".35" strokeWidth="2" strokeDasharray="4 3" />)}
          {teams.map((team,i) => {
            const color = COLOR_LABELS[team.color]?.swatch ?? "white";
            const radius = Math.max(0,team.radius + 0.5)*unit;
            const size = i === selected ? 15 : 12;
            const pin = radius > 21 ? -radius - 17 : 0;
            return <g key={i} transform={`translate(${String(X(team.x))},${String(Z(team.z))})`}>
              <rect x={-radius} y={-radius} width={2*radius} height={2*radius} fill={color} fillOpacity=".12" stroke={color} strokeWidth="2" />
              <circle r="2" fill="white" stroke="black" />
              <circle cy={pin} r={size+2} fill="#11121d" />
              <circle cy={pin} r={size-1} fill="#11121d" stroke={color} strokeWidth="3" />
              <text y={pin+5} textAnchor="middle" fill="white" fontSize="14" fontWeight="bold">{i+1}</text>
            </g>;
          })}
          {markers.map(marker => <g key={marker.key} transform={`translate(${String(X(marker.x))},${String(Z(marker.z))})`}>
            <rect x="-7" y="-7" width="14" height="14" rx="2" fill="#a86b32" stroke="#2b1a0c" strokeWidth="2" />
            <path d="M-7 -1h14" stroke="#2b1a0c" strokeWidth="1.5" />
            <rect x="-1.5" y="-3" width="3" height="4" fill="#e8e3d0" />
            <text y="20" textAnchor="middle" fill="white" stroke="#11121d" strokeWidth="3" paintOrder="stroke" fontSize="11" fontWeight="600">{marker.label}</text>
          </g>)}
          {players.map(p => (
            <g key={p.name} data-fk-player={p.name} transform={`translate(${String(X(p.x))},${String(Z(p.z))})`}>
              {p.active && <circle r="13" fill="none" stroke="white" strokeWidth="2" />}
              <circle r="9" fill="#12131d" stroke="white" strokeWidth="1.5" />
              <circle r="6.5" fill={p.color} />
              <text y="-17" textAnchor="middle" fill="white" stroke="#11121d" strokeWidth="4"
                paintOrder="stroke" fontSize={p.active ? 16 : 13} fontWeight="bold">{p.name}</text>
            </g>
          ))}
        </svg>
        {terrain.isFetching && !scan && <span className="pointer-events-none absolute inset-0 grid place-items-center bg-background/80 p-6 text-sm">
          <span className="flex flex-col items-center gap-2"><LoaderCircle className="animate-spin text-primary" />Recherche des bases…</span>
        </span>}
        <span className="pointer-events-none absolute top-2 left-2 rounded-md bg-background/90 px-2 py-1 text-xs font-medium">↑ N</span>
        <span className="pointer-events-none absolute bottom-2 left-2 rounded-md bg-background/90 px-2 py-1 font-mono text-xs">
          {Number(cam.zoom.toFixed(1))}× {cursor && <>· X {cursor.x} Z {cursor.z}</>}
        </span>
      </button>
      <div className="absolute top-2 right-2 grid rounded-lg border bg-background/95 p-0.5 shadow">
        <Button type="button" size="icon-sm" variant="ghost" aria-label="Zoom avant" title="Zoom avant" onClick={() => { zoom(2); }} disabled={cam.zoom >= 64}><Plus /></Button>
        <Button type="button" size="icon-sm" variant="ghost" aria-label="Zoom arrière" title="Zoom arrière" onClick={() => { zoom(0.5); }} disabled={cam.zoom <= 1}><Minus /></Button>
        {target && <Button type="button" size="icon-sm" variant="ghost" aria-label="Centrer sur la sélection" title="Centrer sur la sélection"
          onClick={() => { setCam({ zoom: Math.min(64, Math.max(2, side/110)), x: (target.x-left)/side, z: (target.z-top)/side }); }}><Crosshair /></Button>}
        <Button type="button" size="icon-sm" variant="ghost" aria-label="Vue d’ensemble" title="Vue d’ensemble" onClick={() => { setCam(home); }}><ScanLine /></Button>
      </div>
    </div>
  );
}
