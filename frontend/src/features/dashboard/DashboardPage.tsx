import { Cpu, Database, HardDrive, MemoryStick, Monitor, TriangleAlert } from "lucide-react";
import { lazy, Suspense } from "react";

import { DashboardBanner } from "./DashboardBanner";
import { usePreferences } from "@/features/preferences/preferences";
import { cn } from "@/lib/utils";
import { errorMessage } from "@/api/client";
import { useHealth, useSystem, type Health, type SystemInfo } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { ResourceCard, ResourceCardSkeleton } from "@/features/dashboard/ResourceCard";
import { ServersCard } from "@/features/dashboard/ServersCard";
import { useUsageHistory } from "@/features/dashboard/useUsageHistory";
import { RecentEvents } from "@/features/events/RecentEvents";
import { formatBytes, formatDuration, formatPercent } from "@/lib/format";

// Recharts is the largest dependency: load it with the chart only.
const UsageChart = lazy(() =>
  import("@/features/dashboard/UsageChart").then((module) => ({ default: module.UsageChart })),
);

function ResourceCards({ system }: { system: SystemInfo }) {
  const { cpu, memory, data_disk: disk } = system;
  const { prefs } = usePreferences();
  return (
    <>
      <ResourceCard
        title="Processeur"
        icon={Cpu}
        value={formatPercent(cpu.usage_percent)}
        percent={cpu.usage_percent}
        detail={`${String(cpu.logical_cores)} cœurs logiques${
          cpu.physical_cores ? ` · ${String(cpu.physical_cores)} physiques` : ""
        }`}
      />
      <ResourceCard
        title="Mémoire"
        icon={MemoryStick}
        value={formatPercent(memory.usage_percent)}
        percent={memory.usage_percent}
        detail={`${formatBytes(memory.used_bytes)} utilisés sur ${formatBytes(memory.total_bytes)}`}
      />
      {disk ? (
        <ResourceCard
          title="Stockage des données"
          icon={HardDrive}
          value={formatBytes(disk.free_bytes)}
          percent={disk.usage_percent}
          detail={
            <span className="block truncate" title={prefs.hidePath ? undefined : disk.path}>
              libres sur {formatBytes(disk.total_bytes)} {!prefs.hidePath && <>· {disk.path}</>}
            </span>
          }
        />
      ) : (
        <ResourceCard
          title="Stockage des données"
          icon={HardDrive}
          value="Indisponible"
          detail="Le disque du dossier de données ne peut pas être lu."
        />
      )}
    </>
  );
}

function BackendCard({ health, error }: { health: Health | undefined; error: unknown }) {
  if (!health) {
    return error ? (
      <ResourceCard title="Backend" icon={Database} value="Injoignable" detail={errorMessage(error)} />
    ) : (
      <ResourceCardSkeleton />
    );
  }
  const ok = health.status === "ok";
  return (
    <ResourceCard
      title="Backend"
      icon={Database}
      value={
        <Badge variant={ok ? "secondary" : "destructive"} className="text-sm">
          {ok ? "Opérationnel" : "Dégradé"}
        </Badge>
      }
      detail={
        <>
          Actif depuis {formatDuration(health.uptime_seconds)} · base{" "}
          {health.database.status === "ok"
            ? `révision ${health.database.revision ?? "?"}`
            : "en erreur"}
        </>
      }
    />
  );
}

function SystemCard({ system }: { system: SystemInfo }) {
  const rows: [string, string][] = [
    ["Système", `${system.os.name} ${system.os.release}`],
    ["Version", system.os.version],
    ["Architecture", system.os.machine],
    ["Python (backend)", system.python_version],
  ];
  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between">
        <CardTitle>Machine hôte</CardTitle>
        <Monitor className="size-4 text-primary" aria-hidden />
      </CardHeader>
      <CardContent>
        <dl className="grid gap-3 text-sm">
          {rows.map(([label, value]) => (
            <div key={label} className="flex justify-between gap-4">
              <dt className="text-muted-foreground">{label}</dt>
              <dd className="text-right font-medium">{value}</dd>
            </div>
          ))}
        </dl>
      </CardContent>
    </Card>
  );
}

export function DashboardPage() {
  const system = useSystem();
  const health = useHealth();
  const { prefs } = usePreferences();
  const history = useUsageHistory(prefs.chart ? system.data : undefined);
  const showSystem = prefs.resources || prefs.chart || prefs.host;
  const servers = (
    <div className={cn("grid gap-4", prefs.events && "xl:grid-cols-2")}>
      <ServersCard />
      {prefs.events && <RecentEvents />}
    </div>
  );
  const machine = showSystem && (
    system.isPending ? (
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4" aria-busy="true" aria-label="Chargement">
        {prefs.resources && Array.from({ length: 4 }, (_, i) => <ResourceCardSkeleton key={i} />)}
        {(prefs.chart || prefs.host) && <Skeleton className="col-span-full h-72" aria-hidden />}
      </div>
    ) : system.data ? (
      <>
        {prefs.resources && (
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <ResourceCards system={system.data} />
            <BackendCard health={health.data} error={health.error} />
          </div>
        )}
        {(prefs.chart || prefs.host) && (
          <div className={cn("grid gap-4", prefs.chart && prefs.host && "xl:grid-cols-3")}>
            {prefs.chart && (
              <div className={cn("min-w-0", prefs.host && "xl:col-span-2")}>
                <Suspense fallback={<Skeleton className="h-80 w-full" aria-hidden />}>
                  <UsageChart history={history} />
                </Suspense>
              </div>
            )}
            {prefs.host && <SystemCard system={system.data} />}
          </div>
        )}
      </>
    ) : (
      <ErrorState
        title="Impossible de charger les ressources système"
        error={system.error}
        onRetry={() => void system.refetch()}
      />
    )
  );

  return (
    <div className="space-y-5">
      <DashboardBanner collectedAt={system.data?.collected_at} />

      {health.data?.source_profile && (
        <Alert role="status">
          <Monitor aria-hidden />
          <AlertTitle>Profil de test</AlertTitle>
          <AlertDescription>
            Vos serveurs habituels restent dans le dossier de la version installée.
          </AlertDescription>
        </Alert>
      )}

      {health.data?.recovery_folders === null && (
        <Alert>
          <TriangleAlert className="text-warning" />
          <AlertTitle className="line-clamp-none">Vérification des dossiers de récupération impossible</AlertTitle>
          <AlertDescription>Vérifiez les droits de lecture du dossier servers de ce profil.</AlertDescription>
        </Alert>
      )}
      {health.data?.recovery_folders != null && health.data.recovery_folders > 0 && (
        <Alert>
          <TriangleAlert className="text-warning" />
          <AlertTitle className="line-clamp-none">Récupération manuelle à vérifier ({health.data.recovery_folders})</AlertTitle>
          <AlertDescription>
            <p>
              Après une interruption, MineControl a conservé des fichiers dans les dossiers{" "}
              <code>servers/.recovery-…</code> de ce profil. Ils occupent encore de l’espace disque.
              Arrêtez les serveurs concernés et copiez ces dossiers sur un autre disque avant de vérifier les mondes.
              MineControl ne les supprime jamais automatiquement.
            </p>
          </AlertDescription>
        </Alert>
      )}

      {system.isError && system.data && (
        <Alert>
          <TriangleAlert className="text-warning" />
          <AlertTitle>Données non actualisées</AlertTitle>
          <AlertDescription>{errorMessage(system.error)} Nouvelle tentative automatique…</AlertDescription>
        </Alert>
      )}

      {prefs.first === "system" && machine}
      {servers}
      {prefs.first === "servers" && machine}
    </div>
  );
}
