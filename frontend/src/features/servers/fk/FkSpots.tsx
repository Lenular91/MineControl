import { MapPin, PenLine } from "lucide-react";
import { useFkSpots, useFkSpotTp, type FkChest, type ServerItem } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { isHanami } from "./fkHanami";

interface Props { server: ServerItem; world: string; chests: FkChest[]; canSend: boolean; choose: (place: string) => void }

/** Places prepared for lock chests on the shipped map: go there, then name the chest. */
export function FkSpots({ server, world, chests, canSend, choose }: Props) {
  const spots = useFkSpots(server.id, world, isHanami(world));
  const tp = useFkSpotTp(server.id);
  const taken = new Set(chests.map(chest => `${String(chest.x)} ${String(chest.y)} ${String(chest.z)}`));
  if (spots.isError) return <ErrorState title="Emplacements indisponibles" error={spots.error} />;
  if (!spots.data?.length) return null;
  return <details className="rounded-lg border p-3">
    <summary className="cursor-pointer font-medium">{spots.data.length} emplacements prévus sur cette carte</summary>
    <p className="mt-2 text-xs text-muted-foreground">Un coffre vide vous attend à chaque emplacement. Téléportez-vous devant, choisissez son nom, puis envoyez le lien.</p>
    {tp.error && <ErrorState title="Téléportation impossible" error={tp.error} />}
    <ul aria-label="Emplacements prévus" className="mt-2 max-h-80 divide-y overflow-y-auto">
      {spots.data.map((spot, index) => {
        const place = `${String(spot.x)} ${String(spot.y)} ${String(spot.z)}`;
        return <li key={place} className="flex flex-wrap items-center gap-2 py-2 pr-2">
          <span className="min-w-32 flex-1">{spot.name} <span className="block font-mono text-xs text-muted-foreground">{place}</span></span>
          {taken.has(place) && <Badge variant="outline">Déclaré</Badge>}
          <Button type="button" size="sm" variant="outline" aria-label={`Se téléporter : ${spot.name}`} disabled={!canSend || tp.isPending}
            onClick={() => { tp.mutate(index); }}><MapPin />Y aller</Button>
          <Button type="button" size="sm" variant="outline" aria-label={`Utiliser le nom : ${spot.name}`}
            onClick={() => { choose(spot.name); }}><PenLine />Nommer</Button>
        </li>;
      })}
    </ul>
  </details>;
}
