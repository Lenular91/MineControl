import { useServers, type ServerItem } from "@/api/queries";
import { useSvgId } from "@/components/brand/svgId";
import { useReducedMotion } from "@/features/preferences/preferences";

/** The lanterns the rope can hold without touching each other. */
const MAX = 8;

/** The rope, in the pixels of the scene: from the top of the picture to the first cherry tree. */
const ROPE = [[-6, 10], [92, 44], [196, 54]] as const;

function onRope(t: number) {
  const [a, b, c] = ROPE;
  const at = (axis: 0 | 1) => (1 - t) ** 2 * a[axis] + 2 * t * (1 - t) * b[axis] + t ** 2 * c[axis];
  return [Math.round(at(0)), Math.round(at(1))] as const;
}

/** How bright a lantern is: its server's real state, never an animation for show. */
const LIGHT: Record<ServerItem["status"], number> = {
  running: 1,
  starting: 0.45,
  stopping: 0.45,
  orphaned: 0.45,
  stopped: 0,
};

/** x, y, delay and duration (s), color: they fall behind the trees of the island. */
const PETALS = [
  [262, 30, 0, 11, "#ffd9e6"], [330, 40, 0.8, 12, "#ffb9d1"], [410, 26, 1.5, 13, "#ffd9e6"], [225, 58, 2.1, 10, "#f897ba"],
  [372, 62, 2.8, 12, "#ffd9e6"], [300, 24, 3.6, 14, "#ffb9d1"], [452, 48, 4.2, 13, "#f897ba"], [246, 44, 5, 11, "#ffd9e6"],
  [348, 30, 5.8, 13, "#ffd9e6"], [204, 66, 6.4, 10, "#ffb9d1"], [430, 70, 7.1, 12, "#ffd9e6"], [286, 52, 7.9, 12, "#ffb9d1"],
] as const;

function Lantern({ x, y, light, halo }: { x: number; y: number; light: number; halo: string }) {
  return (
    <g transform={`translate(${String(x)} ${String(y)})`}>
      <path d="M0 0h1v3h-1z" fill="#6b4a7c" />
      <path d="M-4 5h9v1h1v8h-1v1h-9v-1h-1v-8h1z" fill="#4c3060" />
      <path d="M-5 8h11v1h-11zM-5 11h11v1h-11z" fill="#3a234c" />
      <g className="transition-opacity duration-700" opacity={light} data-light={light}>
        <circle cx=".5" cy="10" r="19" fill={`url(#${halo})`} />
        <path d="M-4 5h9v1h1v8h-1v1h-9v-1h-1v-8h1z" fill="#ff9cbc" />
        <path d="M-3 6h7v8h-7z" fill="#ffc7c9" />
        <path d="M-2 7h5v6h-5z" fill="#fff1cf" />
        <path d="M-5 8h11v1h-11zM-5 11h11v1h-11z" fill="#d8527f" opacity=".38" />
      </g>
      <path d="M-3 3h7v2h-7zM-3 15h7v2h-7z" fill="#7a5386" />
    </g>
  );
}

/**
 * Over the Hanami scene of the dashboard: one paper lantern per server, lit
 * while it runs, and one gust of petals when the page opens. Decorative: the
 * card below gives each server's state in words.
 */
export function HanamiLights({ className }: { className?: string }) {
  const { data } = useServers();
  const still = useReducedMotion();
  const id = useSvgId();
  const servers = data?.items ?? [];
  // Past the length of the rope, the lit ones first.
  const shown = servers.length > MAX
    ? [...servers].sort((a, b) => LIGHT[b.status] - LIGHT[a.status]).slice(0, MAX)
    : servers;
  return (
    <svg viewBox="0 0 480 144" preserveAspectRatio="xMidYMid slice" className={className} aria-hidden focusable="false">
      <defs>
        <radialGradient id={`${id}-halo`}>
          <stop offset="0" stopColor="#ffd08a" stopOpacity=".75" />
          <stop offset=".45" stopColor="#ff9f7a" stopOpacity=".22" />
          <stop offset="1" stopColor="#ff9f7a" stopOpacity="0" />
        </radialGradient>
      </defs>
      {shown.length > 0 && (
        <g className="hidden @min-[56rem]/banner:block" data-lanterns={shown.length}>
          <path d={`M${ROPE[0].join(" ")}Q${ROPE[1].join(" ")} ${ROPE[2].join(" ")}`} fill="none" stroke="#6b4a7c" />
          {shown.map((server, index) => {
            const [x, y] = onRope(0.2 + ((index + 1) / (shown.length + 1)) * 0.7);
            return <Lantern key={server.id} x={x} y={y} light={LIGHT[server.status]} halo={`${id}-halo`} />;
          })}
        </g>
      )}
      {!still && PETALS.map(([x, y, delay, duration, color]) => (
        <path key={x} d={`M${String(x)} ${String(y)}h3v1h-1v1h-2z`} fill={color} className="mc-petal"
          style={{ animationDelay: `${String(delay)}s`, animationDuration: `${String(duration)}s` }} />
      ))}
    </svg>
  );
}
