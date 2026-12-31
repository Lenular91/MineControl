import type { Vitals } from "@/api/queries";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { formatBytes, formatTime } from "@/lib/format";
import { cn } from "@/lib/utils";

import { MISSING } from "./vitals";

/** What the game holds in Java, not the whole process: that one is at the top of the page. */
export function HeapCard({ vitals }: { vitals: Vitals }) {
  const heap = vitals.heap;
  const rows = heap && [
    { label: "Utilisée", bytes: heap.used_bytes, swatch: "bg-chart-2" },
    { label: "Réservée", bytes: heap.committed_bytes, swatch: "bg-chart-2/40" },
    { label: "Maximale", bytes: heap.maximum_bytes, swatch: "bg-muted" },
  ];
  const width = (bytes: number) => `${String(Math.min(100, (bytes / (heap?.maximum_bytes ?? 1)) * 100))}%`;
  return (
    <Card className="gap-4 py-5">
      <CardHeader className="px-5"><CardTitle><h3>Mémoire de Java</h3></CardTitle></CardHeader>
      <CardContent className="space-y-4 px-5 text-sm">
        {!heap || !rows ? (
          <p className="text-muted-foreground">Non disponible. {MISSING[vitals.heap_missing ?? "waiting"]}</p>
        ) : (
          <>
            <div className="relative h-3 overflow-hidden rounded-full bg-muted" aria-hidden>
              <div className="absolute inset-y-0 left-0 bg-chart-2/40" style={{ width: width(heap.committed_bytes) }} />
              <div className="absolute inset-y-0 left-0 rounded-r-full bg-chart-2" style={{ width: width(heap.used_bytes) }} />
            </div>
            <dl className="space-y-1.5">
              {rows.map(({ label, bytes, swatch }) => (
                <div key={label} className="flex items-center gap-2">
                  <span className={cn("size-2.5 shrink-0 rounded-sm border", swatch)} aria-hidden />
                  <dt className="flex-1 text-muted-foreground">{label}</dt>
                  <dd className="font-medium tabular-nums">{formatBytes(bytes)}</dd>
                </div>
              ))}
            </dl>
            <p className="text-xs text-muted-foreground">
              {heap.after_cleaning
                ? `Connue au dernier nettoyage de la mémoire, à ${formatTime(new Date(heap.measured_at))}.`
                : "Le processus entier prend un peu plus : voir « Mémoire » en haut de la page."}
            </p>
          </>
        )}
      </CardContent>
    </Card>
  );
}
