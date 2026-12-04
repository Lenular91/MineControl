import { Cpu, Database, HardDrive, MemoryStick, Monitor, TriangleAlert } from "lucide-react";
import { lazy, Suspense } from "react";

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
import { formatBytes, formatDuration, formatPercent, formatTime } from "@/lib/format";

// Recharts is the largest dependency: load it with the chart only.
const UsageChart = lazy(() =>
  import("@/features/dashboard/UsageChart").then((module) => ({ default: module.UsageChart })),
);

function ResourceCards({ system }: { system: SystemInfo }) {
  const { cpu, memory, data_disk: disk } = system;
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
            <span className="block truncate" title={disk.path}>
              libres sur {formatBytes(disk.total_bytes)} · {disk.path}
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
  const history = useUsageHistory(system.data);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Tableau de bord</h1>
          <p className="text-sm text-muted-foreground">Vos serveurs et les ressources de la machine qui les héberge.</p>
        </div>
        {system.data && (
          <p className="text-xs text-muted-foreground" aria-live="polite">
            Mis à jour à {formatTime(new Date(system.data.collected_at))}
          </p>
        )}
      </div>

      {system.isError && system.data && (
        <Alert>
          <TriangleAlert className="text-warning" />
          <AlertTitle>Données non actualisées</AlertTitle>
          <AlertDescription>{errorMessage(system.error)} Nouvelle tentative automatique…</AlertDescription>
        </Alert>
      )}

      {system.isPending ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4" aria-busy="true" aria-label="Chargement">
          <ResourceCardSkeleton />
          <ResourceCardSkeleton />
          <ResourceCardSkeleton />
          <ResourceCardSkeleton />
        </div>
      ) : system.data ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <ResourceCards system={system.data} />
            <BackendCard health={health.data} error={health.error} />
          </div>
          <div className="grid gap-4 xl:grid-cols-3">
            <div className="min-w-0 xl:col-span-2">
              <Suspense fallback={<Skeleton className="h-80 w-full" aria-hidden />}>
                <UsageChart history={history} />
              </Suspense>
            </div>
            <SystemCard system={system.data} />
          </div>
        </>
      ) : (
        <ErrorState
          title="Impossible de charger les ressources système"
          error={system.error}
          onRetry={() => void system.refetch()}
        />
      )}

      {system.isPending && <Skeleton className="h-72 w-full" aria-hidden />}

      <div className="grid gap-4 xl:grid-cols-3">
        <ServersCard />
        <div className="min-w-0 xl:col-span-2">
          <RecentEvents />
        </div>
      </div>
    </div>
  );
}
