import type { FkView, TerrainQuery } from "@/api/queries";
import { maps } from "../create/fkFormat";
import type { TeamsDraft } from "./FallenKingdomTab";

export function detectPlan(view: FkView, draft: TeamsDraft, terrain: TerrainQuery, manual: boolean, locked: boolean) {
  const scan = !terrain.isError && terrain.data?.world === view.world ? terrain.data : undefined;
  const capacity = view.arena?.capacity ?? maps.find(m => m.id === view.requested_map)?.bases;
  const count = scan?.sites.length ?? 0;
  const mismatch = capacity != null && count !== capacity;
  const area = view.arena;
  const saved = Boolean(area && scan?.assigned.length && draft.teams.every((t,i) => {
    const site = scan.assigned[i];
    return t.manual && t.x === site?.x && t.z === site.z && t.radius === site.radius && !t.block;
  }));
  const canSuggest = Boolean(scan?.assigned.length && !mismatch && !saved && !draft.dirty && !locked);
  const preview = !manual && canSuggest;
  return { scan, count, saved, mismatch, capacity, canSuggest, preview };
}
