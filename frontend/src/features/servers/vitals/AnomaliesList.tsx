import { CheckCircle2 } from "lucide-react";
import { Link } from "react-router";

import type { Anomaly } from "@/api/queries";
import { Button } from "@/components/ui/button";
import { tabSearch } from "@/features/servers/serverTabs";
import { TONE_ICON, TONE_SURFACE, TONE_TEXT, type Tone } from "@/lib/tones";
import { cn } from "@/lib/utils";

import { ANOMALIES } from "./anomalies";

const TONES: Record<Anomaly["severity"], Tone> = { critical: "danger", warning: "warning", info: "info" };

export function AnomaliesList({ anomalies }: { anomalies: Anomaly[] }) {
  if (anomalies.length === 0) {
    return (
      <p className="flex items-center gap-2 px-1 text-sm text-muted-foreground">
        <CheckCircle2 className="size-4 shrink-0 text-success" aria-hidden />
        Aucune anomalie détectée.
      </p>
    );
  }
  return (
    <ul className="space-y-3" aria-label="Anomalies détectées">
      {anomalies.map((anomaly) => {
        const { title, text, action, link } = ANOMALIES[anomaly.code];
        const tone = TONES[anomaly.severity];
        const Icon = TONE_ICON[tone];
        return (
          <li key={anomaly.code} className={cn("flex flex-wrap items-start gap-3 rounded-xl border p-4 text-sm", TONE_SURFACE[tone])}>
            <Icon className={cn("mt-0.5 size-4 shrink-0", TONE_TEXT[tone])} aria-hidden />
            <div className="min-w-0 flex-1 basis-60 space-y-1">
              <p className="font-semibold text-foreground">{title}</p>
              <p className="text-muted-foreground">{text(anomaly)}</p>
              <p className="text-foreground">{action}</p>
            </div>
            {link && (
              <Button asChild variant="outline" size="sm" className="text-foreground">
                <Link to={{ search: tabSearch(link.tab) }}>{link.label}</Link>
              </Button>
            )}
          </li>
        );
      })}
    </ul>
  );
}
