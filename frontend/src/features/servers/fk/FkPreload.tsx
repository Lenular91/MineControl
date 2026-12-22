import { LoaderCircle, TriangleAlert } from "lucide-react";

import { useFkGenerateBases, useFkPreloadPlan, useFkSkipPreload, type FkView } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";

const count = (value: number) => value.toLocaleString("fr-FR");

/** Before a launch: what will be loaded around the bases, and the terrain still to create. */
export function FkPreloadNote({ serverId, disabled }: { serverId: string; disabled: boolean }) {
  const plan = useFkPreloadPlan(serverId);
  const generate = useFkGenerateBases(serverId);
  if (!plan.data) return null;
  if (plan.data.mode === "none") {
    return (
      <p className="text-xs text-muted-foreground">
        Les bases ne peuvent pas être préparées à l’avance sur les versions 1.11 à 1.13.
      </p>
    );
  }
  const { mode, bases, chunks, missing } = plan.data;
  return (
    <div className="space-y-2 text-sm">
      <p className="text-xs text-muted-foreground">
        {mode === "load"
          ? `Au lancement, ${count(chunks)} chunks sont chargés autour des ${String(bases)} bases avant la téléportation, puis libérés une minute après.`
          : missing > 0
            ? "Sur cette version, le terrain manquant autour des bases est généré avant la téléportation."
            : "Le terrain autour des bases est déjà généré : le serveur n’a plus qu’à le lire au départ."}
      </p>
      {missing > 0 && (
        <div className="flex flex-wrap items-center gap-2 rounded-lg border border-warning/30 bg-warning/5 p-3">
          <TriangleAlert className="size-4 shrink-0 text-warning" aria-hidden />
          <p className="min-w-0 flex-1 basis-52">
            {count(missing)} chunks autour des bases ne sont pas encore générés. Générez-les avant l’arrivée des joueurs : le lancement sera plus rapide.
          </p>
          <Button type="button" size="sm" variant="outline" disabled={disabled || generate.isPending} onClick={() => { generate.mutate(undefined); }}>
            Générer maintenant
          </Button>
        </div>
      )}
      {generate.isError && <ErrorState title="Génération impossible" error={generate.error} />}
    </div>
  );
}

/** While the bases are being loaded: the progress, and a way not to wait. */
export function FkPreloadProgress({ serverId, preload }: { serverId: string; preload: NonNullable<FkView["preload"]> }) {
  const skip = useFkSkipPreload(serverId);
  return (
    <div className="flex flex-wrap items-center gap-3 text-sm">
      <p role="status" className="flex items-center gap-2">
        <LoaderCircle className="size-4 animate-spin text-primary motion-reduce:animate-none" aria-hidden />
        {preload.launch ? "Bases prêtes" : "Bases générées"} : {preload.ready}/{preload.bases}
      </p>
      <Button type="button" size="sm" variant="outline" disabled={skip.isPending} onClick={() => { skip.mutate(undefined); }}>
        {preload.launch ? "Lancer sans attendre" : "Arrêter la génération"}
      </Button>
      {skip.isError && <ErrorState title="Action refusée" error={skip.error} />}
    </div>
  );
}
