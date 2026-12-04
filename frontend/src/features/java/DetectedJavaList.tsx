import type { DetectedJava } from "@/api/queries";
import { Badge } from "@/components/ui/badge";
import { DETECTION_SOURCE_LABELS } from "@/lib/labels";

/** Java found elsewhere on the machine: shown for information, never used by servers. */
export function DetectedJavaList({ detected }: { detected: readonly DetectedJava[] }) {
  if (detected.length === 0) {
    return <p className="text-sm text-muted-foreground">Aucun autre Java trouvé sur cette machine.</p>;
  }
  return (
    <ul className="divide-y rounded-lg border" aria-label="Java détectés sur la machine">
      {detected.map((java) => (
        <li key={java.path} className="flex flex-wrap items-center justify-between gap-2 p-3">
          <div className="min-w-0">
            <p className="text-sm font-medium">
              Java {java.major}{" "}
              <span className="text-muted-foreground">
                · {java.version}
                {java.vendor ? ` · ${java.vendor}` : ""}
              </span>
            </p>
            <p className="truncate font-mono text-xs text-muted-foreground" title={java.path}>
              {java.path}
            </p>
          </div>
          <div className="flex flex-wrap gap-1">
            {java.sources.map((source) => (
              <Badge key={source} variant="outline">
                {DETECTION_SOURCE_LABELS[source]}
              </Badge>
            ))}
          </div>
        </li>
      ))}
    </ul>
  );
}
