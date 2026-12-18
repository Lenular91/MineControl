import { useHealth } from "@/api/queries";
import { cn } from "@/lib/utils";

type Tone = "ok" | "warning" | "error" | "pending";

const DOT: Record<Tone, string> = {
  ok: "bg-success shadow-[0_0_8px_var(--success)]",
  warning: "bg-warning",
  error: "bg-destructive",
  pending: "bg-muted-foreground animate-pulse",
};

/** Live connection state with the backend, from /api/v1/health. */
export function BackendStatus({ className, compact = false }: { className?: string; compact?: boolean }) {
  const { data, isPending, isError } = useHealth();

  let tone: Tone = "pending";
  let label = "Connexion au backend…";
  if (isError) {
    tone = "error";
    label = "Backend injoignable";
  } else if (data?.status === "degraded") {
    tone = "warning";
    label = "Backend dégradé";
  } else if (!isPending) {
    tone = "ok";
    label = "Backend connecté";
  }

  return (
    <div title={compact ? label : undefined} className={cn("flex items-center gap-2 text-xs text-muted-foreground", compact && "justify-center", className)}>
      <span className={cn("size-2 shrink-0 rounded-full", DOT[tone])} aria-hidden />
      <span role="status" className={compact ? "sr-only" : undefined}>{label}</span>
      {!compact && data && !isError && <span className="ml-auto font-mono">v{data.version}</span>}
    </div>
  );
}
