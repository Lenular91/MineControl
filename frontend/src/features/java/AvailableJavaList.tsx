import { CheckCircle2, Download } from "lucide-react";

import { isFinished, useStartJavaInstall, type AvailableJava, type InstallJob } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { InstallFailure, InstallProgress } from "@/features/java/InstallProgress";
import { formatBytes } from "@/lib/format";

interface AvailableJavaCardProps {
  java: AvailableJava;
  lastJob: InstallJob | undefined;
}

function AvailableJavaCard({ java, lastJob }: AvailableJavaCardProps) {
  const start = useStartJavaInstall();
  const running = lastJob !== undefined && !isFinished(lastJob);
  const failed = !java.installed && lastJob?.phase === "failed";
  const published = java.version !== null;

  return (
    <Card role="region" aria-label={`Java ${String(java.major)}`} className="gap-4">
      <CardHeader className="flex flex-row items-center justify-between gap-2">
        <CardTitle>Java {java.major}</CardTitle>
        {java.installed && (
          <Badge variant="secondary">
            <CheckCircle2 className="text-success" aria-hidden />
            Installé
          </Badge>
        )}
      </CardHeader>
      <CardContent className="space-y-3">
        <p className="text-sm text-muted-foreground">
          {published
            ? `Temurin ${java.version ?? ""}${java.size !== null ? ` · ${formatBytes(java.size)}` : ""}`
            : "Non publié pour cette machine."}
        </p>
        {running ? (
          <InstallProgress key={lastJob.id} job={lastJob} />
        ) : (
          published &&
          !java.installed && (
            <Button size="sm" disabled={start.isPending} onClick={() => { start.mutate(java.major); }}>
              <Download />
              Installer
            </Button>
          )
        )}
        {failed && !running && <InstallFailure job={lastJob} />}
        {start.isError && <ErrorState title="Installation impossible" error={start.error} />}
      </CardContent>
    </Card>
  );
}

interface AvailableJavaListProps {
  available: readonly AvailableJava[];
  installs: readonly InstallJob[];
}

/** Temurin LTS versions MineControl can install, with live installation progress. */
export function AvailableJavaList({ available, installs }: AvailableJavaListProps) {
  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
      {available.map((java) => (
        <AvailableJavaCard
          key={java.major}
          java={java}
          // installs are newest first
          lastJob={installs.find((job) => job.major === java.major)}
        />
      ))}
    </div>
  );
}
