import { Download, FileArchive } from "lucide-react";

import { ApiError } from "@/api/client";
import { exportFileUrl, useServerExport, useStartExport, type ExportJob } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { formatBytes } from "@/lib/format";

const PHASES: Record<string, string> = {
  backing_up: "Sauvegarde en cours…",
  packing: "Préparation du fichier…",
};

function JobProgress({ job }: { job: ExportJob }) {
  const label = PHASES[job.phase] ?? "";
  const percent = job.total_bytes > 0 ? Math.round((job.done_bytes / job.total_bytes) * 100) : 0;
  return (
    <div className="space-y-2" role="status">
      <div className="flex justify-between gap-2 text-sm">
        <span className="font-medium">{label}</span>
        {job.total_bytes > 0 && (
          <span className="text-muted-foreground tabular-nums">
            {formatBytes(job.done_bytes)} / {formatBytes(job.total_bytes)}
          </span>
        )}
      </div>
      <Progress value={percent} aria-label={label} />
    </div>
  );
}

/** Exports the server to one .minecontrol.zip, to import it on another PC (ADR 0035). */
export function ExportDialog({ serverId, onClose }: { serverId: string; onClose: () => void }) {
  const current = useServerExport(serverId);
  const start = useStartExport(serverId);
  const job = current.data ?? null;
  const active = job?.phase === "backing_up" || job?.phase === "packing";
  const failed = job?.phase === "failed" ? new ApiError(0, job.error_code ?? "export_failed", job.error_message ?? "") : null;

  return (
    <div role="group" aria-label="Exporter ce serveur" className="space-y-3 rounded-md border p-3">
      <div className="flex items-start gap-2">
        <FileArchive className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden />
        <div className="space-y-1">
          <p className="text-sm font-medium">Exporter ce serveur</p>
          <p className="text-sm text-muted-foreground">
            Le fichier contient le monde, les réglages, toutes les sauvegardes et l'historique des statistiques.
            Gardez cet export privé. Les configurations et anciennes sauvegardes peuvent contenir des mots de passe et des clés d’API.
          </p>
        </div>
      </div>

      <p className="text-sm text-muted-foreground">
        Pour partager uniquement le terrain, exportez la carte. Le ZIP contient les régions et les données de niveau
        des dimensions standard, sans les plugins, les listes de joueurs ni les sauvegardes. Les constructions,
        les panneaux et la graine peuvent rester visibles. Ce ZIP ne se réimporte pas comme serveur complet.
      </p>
      {active && <JobProgress job={job} />}
      {!start.isPending && job?.phase === "done" && (
        <p className="text-sm text-muted-foreground" role="status">
          {job.world_only ? "Carte seule" : "Transfert privé"} · {job.file_name}. Disponible pendant 24 h au maximum.
        </p>
      )}
      {failed && <ErrorState title="Export impossible" error={failed} />}
      {start.isError && <ErrorState title="Export impossible" error={start.error} />}

      <div className="flex flex-wrap justify-end gap-2 [&>*]:h-auto [&>*]:min-h-8 [&>*]:max-w-full [&>*]:whitespace-normal">
        <Button type="button" variant="ghost" size="sm" onClick={onClose}>
          Fermer
        </Button>
        {!start.isPending && job?.phase === "done" && (
          <Button asChild size="sm">
            <a href={exportFileUrl(serverId, job.world_only)} download>
              <Download />
              {job.world_only ? "Télécharger la carte" : "Télécharger le transfert privé"}
            </a>
          </Button>
        )}
        {!active && (
          <Button type="button" size="sm" variant="outline" disabled={start.isPending || current.isPending}
            onClick={() => { start.mutate(true); }}>
            Exporter la carte seule
          </Button>
        )}
        {!active && (
          <Button
            type="button"
            size="sm"
            variant={job?.phase === "done" ? "outline" : "default"}
            disabled={start.isPending || current.isPending}
            onClick={() => {
              start.mutate(false);
            }}
          >
            Exporter le serveur
          </Button>
        )}
      </div>
    </div>
  );
}
