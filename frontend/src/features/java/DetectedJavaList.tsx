import { Check } from "lucide-react";

import { useSystemJava, type DetectedJava } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { DETECTION_SOURCE_LABELS } from "@/lib/labels";

/** Java found elsewhere on the machine. Servers may only use the ones of the Linux packages. */
export function DetectedJavaList({ detected }: { detected: readonly DetectedJava[] }) {
  const use = useSystemJava();
  if (detected.length === 0) {
    return <p className="text-sm text-muted-foreground">Aucun autre Java trouvé sur cette machine.</p>;
  }
  return (
    <div className="space-y-3">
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
            <div className="flex flex-wrap items-center gap-2">
              {java.sources.map((source) => (
                <Badge key={source} variant="outline">
                  {DETECTION_SOURCE_LABELS[source]}
                </Badge>
              ))}
              {java.usable && (
                <Button
                  size="sm"
                  disabled={use.isPending}
                  aria-label={`Utiliser Java ${String(java.major)}`}
                  onClick={() => { use.mutate(java.major); }}
                >
                  <Check />
                  Utiliser
                </Button>
              )}
            </div>
          </li>
        ))}
      </ul>
      {use.isError && <ErrorState title="Impossible d'utiliser ce Java" error={use.error} />}
    </div>
  );
}
