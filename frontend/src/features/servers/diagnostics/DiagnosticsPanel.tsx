import { OctagonAlert, Stethoscope, TriangleAlert, X } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import { errorMessage } from "@/api/client";
import { useServerDiagnostics, type DiagnosticFinding, type ServerDiagnostics, type ServerItem } from "@/api/queries";
import { Button } from "@/components/ui/button";
import { EXPLANATIONS, type FixLink } from "@/features/servers/diagnostics/diagnosticLabels";
import { tabSearch } from "@/features/servers/serverTabs";
import { formatDateTime } from "@/lib/format";
import { TONE_SURFACE, TONE_TEXT } from "@/lib/tones";
import { cn } from "@/lib/utils";

const DISMISSED_KEY = "minecontrol.diagnostics.dismissed";

/** Runs whose diagnosis the user closed, by server: shown again for the next run. */
function readDismissed(): Record<string, string> {
  try {
    const value: unknown = JSON.parse(localStorage.getItem(DISMISSED_KEY) ?? "{}");
    return typeof value === "object" && value !== null ? (value as Record<string, string>) : {};
  } catch {
    return {};
  }
}

function dismiss(serverId: string, startedAt: string): void {
  try {
    localStorage.setItem(DISMISSED_KEY, JSON.stringify({ ...readDismissed(), [serverId]: startedAt }));
  } catch {
    // storage unavailable: closed for this page only
  }
}

function FixAction({ link }: { link: FixLink }) {
  const to = link.kind === "tab" ? { search: tabSearch(link.tab) } : link.to;
  return (
    <Button asChild variant="outline" size="sm">
      <Link to={to}>{link.label}</Link>
    </Button>
  );
}

function FindingItem({ finding }: { finding: DiagnosticFinding }) {
  const explanation = EXPLANATIONS[finding.code];
  const critical = finding.severity === "critical";
  const Icon = critical ? OctagonAlert : TriangleAlert;
  return (
    <li className="space-y-2 p-3" aria-label={explanation.title}>
      <div className="flex items-start gap-2">
        <Icon
          className={cn("mt-0.5 size-4 shrink-0", TONE_TEXT[critical ? "danger" : "warning"])}
          aria-hidden
        />
        <div className="min-w-0 flex-1 space-y-1">
          <p className="font-medium">{explanation.title}</p>
          <p className="text-sm text-muted-foreground">{explanation.text(finding)}</p>
          <p className="text-sm">{explanation.action}</p>
        </div>
        {explanation.link && <FixAction link={explanation.link} />}
      </div>
      <details className="ml-6 text-xs text-muted-foreground">
        <summary className="cursor-pointer select-none">
          Ligne trouvée{finding.count > 1 ? ` (${String(finding.count)} fois)` : ""}
        </summary>
        <pre className="mt-1 overflow-x-auto rounded bg-console p-2 font-mono whitespace-pre-wrap break-all">
          {finding.evidence}
        </pre>
      </details>
    </li>
  );
}

function headline(server: ServerItem, diagnosis: ServerDiagnostics): string {
  const crashed = diagnosis.run?.stop_reason === "crashed";
  const critical = diagnosis.findings.some((finding) => finding.severity === "critical");
  if (server.status !== "stopped") {
    return critical ? "Problèmes depuis le démarrage" : "Le serveur ralentit";
  }
  if (crashed) return "Le serveur s'est arrêté de façon inattendue";
  return "Problèmes lors de la dernière exécution";
}

/** Probable causes of the last run's problems, with what to do; nothing when all went well. */
export function DiagnosticsPanel({ server }: { server: ServerItem }) {
  const diagnostics = useServerDiagnostics(server);
  const [dismissed, setDismissed] = useState(() => readDismissed()[server.id] ?? null);

  if (diagnostics.isPending) return null; // nothing to say before we know
  if (!diagnostics.data) {
    return (
      <p className="flex items-center gap-2 text-sm text-muted-foreground" role="status">
        Diagnostic indisponible : {errorMessage(diagnostics.error)}
        <Button type="button" variant="ghost" size="sm" onClick={() => void diagnostics.refetch()}>
          Réessayer
        </Button>
      </p>
    );
  }
  const diagnosis = diagnostics.data;
  const run = diagnosis.run;
  const crashed = run?.stop_reason === "crashed";
  if (!run || (diagnosis.findings.length === 0 && !crashed)) return null;
  if (dismissed === run.started_at) return null;

  const critical = crashed || diagnosis.findings.some((finding) => finding.severity === "critical");
  return (
    <section
      aria-label="Diagnostic"
      className={cn(
        "rounded-xl border p-4",
        TONE_SURFACE[critical ? "danger" : "warning"],
      )}
    >
      <div className="flex items-start gap-3">
        <Stethoscope className="mt-0.5 size-5 shrink-0 text-primary" aria-hidden />
        <div className="min-w-0 flex-1 space-y-1">
          <h2 className="font-semibold">{headline(server, diagnosis)}</h2>
          <p className="text-xs text-muted-foreground">
            Exécution du {formatDateTime(new Date(run.started_at))}
            {run.exit_code !== null && run.exit_code !== 0 && ` · code de sortie ${String(run.exit_code)}`} ·{" "}
            {diagnosis.source === "log_file" ? "lu dans logs/latest.log" : "lu dans la sortie du serveur"}. Causes
            probables, d'après les messages du serveur.
          </p>
        </div>
        <Button
          type="button"
          variant="ghost"
          size="icon"
          aria-label="Masquer le diagnostic"
          onClick={() => {
            dismiss(server.id, run.started_at);
            setDismissed(run.started_at);
          }}
        >
          <X />
        </Button>
      </div>
      {diagnosis.findings.length > 0 ? (
        <ul className="mt-3 divide-y rounded-md border bg-background/60" aria-label="Causes probables">
          {diagnosis.findings.map((finding) => (
            <FindingItem key={finding.code} finding={finding} />
          ))}
        </ul>
      ) : (
        <p className="mt-3 text-sm">
          Aucune cause connue n'a été trouvée dans ses messages : regardez la fin de la console.
        </p>
      )}
      {diagnosis.crash_report && (
        <p className="mt-3 text-sm text-muted-foreground">
          Rapport de plantage : <span className="font-mono text-foreground">{diagnosis.crash_report}</span>
          {diagnosis.crash_description && ` (« ${diagnosis.crash_description} »)`}, dans l'onglet Fichiers.
        </p>
      )}
    </section>
  );
}
