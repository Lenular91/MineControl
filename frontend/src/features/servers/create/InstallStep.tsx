import { CheckCircle2, Loader2, RefreshCw, SkipForward, TriangleAlert } from "lucide-react";
import { Link } from "react-router";

import { codeMessage } from "@/api/client";
import {
  isFinished,
  useCatalogVersion,
  useReinstallServer,
  useServerInstall,
  useSkipWorld,
  type ServerInstall,
  type ServerItem,
} from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { JavaStatus } from "@/features/servers/create/JavaStatus";
import { javaFor } from "@/features/servers/create/form";
import { formatBytes } from "@/lib/format";
import { INSTALL_PHASE_LABELS } from "@/lib/labels";

/** Download progress of a server's files. */
export function Progressing({ job }: { job: ServerInstall }) {
  const percent = job.total_bytes > 0 ? Math.round((job.downloaded_bytes / job.total_bytes) * 100) : 0;
  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between gap-2 text-sm">
        <span className="font-medium">{INSTALL_PHASE_LABELS[job.phase]}…</span>
        <span className="text-muted-foreground tabular-nums">
          {job.total_bytes > 0
            ? `${formatBytes(job.downloaded_bytes)} / ${formatBytes(job.total_bytes)}`
            : "Préparation"}
        </span>
      </div>
      <Progress value={percent} aria-label="Installation des fichiers du serveur" />
      <p className="text-xs text-muted-foreground">
        Vous pouvez quitter cette page : l'installation continue en arrière-plan.
      </p>
    </div>
  );
}

/** The new server runs for about a minute to generate the world around its spawn (ADR 0039). */
function PreparingWorld({ job }: { job: ServerInstall }) {
  const skip = useSkipWorld();
  return (
    <div className="space-y-3">
      <p className="flex items-center gap-2 text-sm font-medium" role="status">
        <Loader2 className="size-4 animate-spin text-primary" aria-hidden />
        {INSTALL_PHASE_LABELS.preparing_world}…
      </p>
      <p className="text-xs text-muted-foreground">
        Le serveur génère le monde autour du spawn pendant environ une minute, puis s'arrête. Le reste sera
        généré plus tard, quand personne ne joue.
      </p>
      <Button
        size="sm"
        variant="outline"
        disabled={skip.isPending || skip.isSuccess}
        onClick={() => {
          skip.mutate(job.server_id);
        }}
      >
        <SkipForward />
        Passer
      </Button>
      {skip.isError && <ErrorState title="Impossible de passer la préparation" error={skip.error} />}
    </div>
  );
}

function Failed({ job }: { job: ServerInstall }) {
  const reinstall = useReinstallServer();
  return (
    <div className="space-y-3">
      <p role="alert" className="flex items-start gap-2 text-sm text-destructive">
        <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
        <span>
          {job.phase === "cancelled"
            ? "L'installation a été interrompue."
            : `Échec de l'installation : ${codeMessage(job.error_code ?? "install_failed", job.error_message ?? "erreur inconnue.")}`}
        </span>
      </p>
      <Button
        size="sm"
        variant="outline"
        disabled={reinstall.isPending}
        onClick={() => {
          reinstall.mutate(job.server_id);
        }}
      >
        <RefreshCw />
        Réessayer
      </Button>
      {reinstall.isError && <ErrorState title="Nouvelle tentative impossible" error={reinstall.error} />}
    </div>
  );
}

/** Java of the new server, offered for installation if missing. */
function ServerJava({ server }: { server: ServerItem }) {
  const detail = useCatalogVersion(server.minecraft_version);
  const java = detail.data ? javaFor(detail.data, server.software) : null;
  if (!java) return null; // the server is already created: nothing to block here
  return <JavaStatus java={java} />;
}

/** After the creation: the server's files are installed in the background. */
export function InstallStep({ server }: { server: ServerItem }) {
  const install = useServerInstall(server.id);
  const job = install.data;
  const done = job?.phase === "done";

  return (
    <div className="space-y-6">
      {job === undefined ? (
        install.isError ? (
          <ErrorState title="Impossible de suivre l'installation" error={install.error} onRetry={() => void install.refetch()} />
        ) : (
          <Skeleton className="h-12" aria-label="Chargement" />
        )
      ) : done ? (
        <p className="flex items-center gap-2 text-sm font-medium" role="status">
          <CheckCircle2 className="size-4 text-success" aria-hidden />
          Le serveur « {server.name} » est installé.
        </p>
      ) : isFinished(job) ? (
        <Failed job={job} />
      ) : job.phase === "preparing_world" ? (
        <PreparingWorld job={job} />
      ) : (
        <Progressing job={job} />
      )}

      <ServerJava server={server} />

      {server.eula_accepted_at === null && (
        <p className="text-sm text-muted-foreground">
          L'EULA de Minecraft n'est pas acceptée : le serveur ne pourra pas démarrer avant que vous l'acceptiez.
        </p>
      )}

      {done && server.minigames && (
        <p className="text-sm text-muted-foreground">
          Au premier démarrage, le hub et les arènes se construisent tout seuls : attendez une vingtaine de secondes
          avant de vous connecter.
        </p>
      )}

      <div className="flex flex-wrap gap-2">
        {done && server.fallen_kingdom && <Button asChild>
          <Link to={`/servers/${server.id}?onglet=fk`}>Préparer le Fallen Kingdom</Link>
        </Button>}
        <Button asChild>
          <Link to="/servers">Voir mes serveurs</Link>
        </Button>
        <Button asChild variant="outline">
          <Link to="/servers/new">Créer un autre serveur</Link>
        </Button>
      </div>
    </div>
  );
}
