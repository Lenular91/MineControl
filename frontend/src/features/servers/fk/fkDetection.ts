import type { FkView, TerrainQuery } from "@/api/queries";
import { maps } from "../create/fkFormat";
import type { TeamsDraft } from "./FallenKingdomTab";

export function detectPlan(view: FkView, draft: TeamsDraft, terrain: TerrainQuery, manual: boolean, locked: boolean) {
  const scan = !terrain.isError && terrain.data?.world === view.world ? terrain.data : undefined;
  const capacity = view.arena?.capacity ?? maps.find(m => m.id === view.requested_map)?.bases;
  const count = scan?.sites.length ?? 0;
  const mismatch = capacity != null && count !== capacity;
  const area = view.arena;
  // Each team on a detected base of its own: which one is the user's choice.
  const free = [...(scan?.sites ?? [])];
  const saved = Boolean(area && scan?.assigned.length && draft.teams.every(t => {
    const at = free.findIndex(site => t.manual && t.x === site.x && t.z === site.z && t.radius === site.radius && !t.block);
    return at >= 0 && free.splice(at, 1).length;
  }));
  const canSuggest = Boolean(scan?.assigned.length && !mismatch && !saved && !draft.dirty && !locked);
  const preview = !manual && canSuggest;
  return { scan, count, saved, mismatch, capacity, canSuggest, preview };
}
