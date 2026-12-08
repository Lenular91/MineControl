import { CheckCircle2, Download } from "lucide-react";

import {
  isFinished,
  useJava,
  useStartJavaInstall,
  type JavaRequirement,
} from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { InstallFailure, InstallProgress } from "@/features/java/InstallProgress";

interface JavaStatusProps {
  java: JavaRequirement;
  /** NeoForge, Forge: their installer runs on this Java, so the creation waits for it. */
  installerOf?: string | undefined;
}

/**
 * The Java a server will run on: installed, or offered for installation.
 * Java is usually only needed to start the server, so the creation does not wait for it.
 */
export function JavaStatus({ java, installerOf }: JavaStatusProps) {
  const overview = useJava();
  const start = useStartJavaInstall();
  const major = java.recommended;

  if (major === null) {
    return (
      <p role="alert" className="text-sm text-destructive">
        Aucune version LTS de Java n'est assez récente pour cette version (Java {java.required} requis).
      </p>
    );
  }
  if (java.runtime_id !== null) {
    return (
      <p className="flex items-center gap-2 text-sm">
        <CheckCircle2 className="size-4 text-success" aria-hidden />
        Java {major} est installé.
      </p>
    );
  }

  // installs are newest first; the mutation's own job shows before the overview refreshes
  const lastJob = overview.data?.installs.find((job) => job.major === major) ?? start.data;
  const running = lastJob !== undefined && !isFinished(lastJob);

  return (
    <div className="space-y-3 rounded-md border border-dashed p-3" role="region" aria-label={`Java ${String(major)}`}>
      <p className="text-sm">
        Ce serveur utilisera <strong>Java {major}</strong>, qui n'est pas encore installé.{" "}
        {installerOf
          ? `L'installateur de ${installerOf} en a besoin : installez-le avant de créer le serveur.`
          : "Il ne sera nécessaire qu'au démarrage du serveur."}
      </p>
      {running ? (
        <InstallProgress key={lastJob.id} job={lastJob} />
      ) : (
        <Button
          type="button"
          size="sm"
          variant="secondary"
          disabled={start.isPending}
          onClick={() => {
            start.mutate(major);
          }}
        >
          <Download />
          Installer Java {major}
        </Button>
      )}
      {!running && lastJob?.phase === "failed" && <InstallFailure job={lastJob} />}
      {start.isError && <ErrorState title="Installation de Java impossible" error={start.error} />}
    </div>
  );
}
