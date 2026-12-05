import { CheckCircle2, Lightbulb } from "lucide-react";
import type { ReactNode } from "react";

import { errorMessage } from "@/api/client";
import {
  useApplyRecommendation,
  useServerRecommendations,
  type Recommendation,
  type ServerItem,
} from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { formatMegabytes } from "@/lib/format";
import { JVM_PROFILE_LABELS } from "@/lib/labels";

type Code = Recommendation["code"];
type Reason = Recommendation["reason"];

const TITLES: Record<Code, string> = {
  jvm_optimized: "Options Java optimisées",
  memory_more: "Plus de mémoire",
  memory_less: "Moins de mémoire",
  view_distance: "Distance d'affichage plus courte",
  simulation_distance: "Distance de simulation plus courte",
};

const REASONS: Record<Reason, string> = {
  standard_options:
    "Ce serveur démarre avec les options Java standard : les options optimisées raccourcissent les pauses du ramasse-miettes.",
  out_of_memory: "Java a manqué de mémoire lors de la dernière exécution.",
  below_minimum: "Moins de 2 Go, c'est juste pour un serveur Minecraft actuel.",
  above_machine:
    "Plus des trois quarts de la mémoire de la machine : le système et les autres programmes en manqueraient.",
  lagging: "Le serveur ralentit : voir moins loin allège le travail de chaque tick.",
  simulation_above_view:
    "Elle dépasse la distance d'affichage : le serveur fait vivre des chunks que personne ne voit.",
};

const FIELDS: Record<string, string> = {
  memory_max_mb: "Mémoire maximale",
  memory_min_mb: "Mémoire minimale",
  jvm_profile: "Options Java",
  "view-distance": "view-distance",
  "simulation-distance": "simulation-distance",
};

function shown(key: string, value: number | string | undefined): string {
  if (value === undefined) return "—";
  if (key.startsWith("memory_")) return formatMegabytes(Number(value));
  if (key === "jvm_profile" && (value === "optimized" || value === "standard")) return JVM_PROFILE_LABELS[value];
  return `${String(value)} chunks`;
}

/** Why the button is off, or null when the recommendation can be applied now. */
function blocked(recommendation: Recommendation, server: ServerItem): string | null {
  if (recommendation.target === "server" && server.status !== "stopped") {
    return "Arrêtez le serveur pour l'appliquer.";
  }
  if (recommendation.target === "properties" && server.status === "starting") {
    return "Attendez que le serveur ait démarré.";
  }
  return null;
}

function RecommendationItem({ recommendation, server }: { recommendation: Recommendation; server: ServerItem }) {
  const apply = useApplyRecommendation(server.id);
  const reason = blocked(recommendation, server);
  const later = recommendation.target === "properties" && server.status !== "stopped";
  return (
    <li className="space-y-2 p-3" aria-label={TITLES[recommendation.code]}>
      <div className="flex flex-wrap items-start gap-3">
        <div className="min-w-0 flex-1 space-y-1">
          <p className="font-medium">{TITLES[recommendation.code]}</p>
          <p className="text-sm text-muted-foreground">{REASONS[recommendation.reason]}</p>
          <ul className="text-sm">
            {Object.entries(recommendation.changes).map(([key, value]) => (
              <li key={key}>
                <span className="text-muted-foreground">{FIELDS[key] ?? key} : </span>
                <span className="tabular-nums">
                  {shown(key, recommendation.current[key])} → <strong>{shown(key, value)}</strong>
                </span>
              </li>
            ))}
          </ul>
        </div>
        <Button
          type="button"
          size="sm"
          disabled={reason !== null || apply.isPending}
          onClick={() => {
            apply.mutate(recommendation);
          }}
        >
          {apply.isPending ? "Application…" : "Appliquer"}
        </Button>
      </div>
      {apply.error ? (
        <p className="text-sm text-destructive" role="alert">
          {errorMessage(apply.error)}
        </p>
      ) : (
        (reason ?? later) && (
          <p className="text-xs text-muted-foreground">{reason ?? "Pris en compte au prochain démarrage."}</p>
        )
      )}
    </li>
  );
}

/** Settings worth changing, each applied only when the user clicks (ADR 0021). */
export function ServerRecommendations({ server }: { server: ServerItem }) {
  const recommendations = useServerRecommendations(server);
  let content: ReactNode;
  if (recommendations.isPending) {
    content = <Skeleton className="h-16 w-full" aria-label="Chargement" />;
  } else if (!recommendations.data) {
    content = (
      <ErrorState
        title="Impossible de calculer les recommandations"
        error={recommendations.error}
        onRetry={() => void recommendations.refetch()}
      />
    );
  } else if (recommendations.data.items.length === 0) {
    content = (
      <p className="flex items-center gap-2 text-sm text-muted-foreground" role="status">
        <CheckCircle2 className="size-4 text-primary" aria-hidden />
        Rien à changer d'après ce que MineControl sait de ce serveur.
      </p>
    );
  } else {
    content = (
      <ul className="divide-y rounded-md border" aria-label="Recommandations">
        {recommendations.data.items.map((item) => (
          <RecommendationItem key={item.code} recommendation={item} server={server} />
        ))}
      </ul>
    );
  }
  return (
    <Card className="min-w-0">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Lightbulb className="size-4 text-primary" aria-hidden />
          Recommandations
        </CardTitle>
        <CardDescription>
          D'après la configuration, la machine, la dernière exécution et le dernier TPS mesuré. Rien n'est changé sans
          votre clic.
        </CardDescription>
      </CardHeader>
      <CardContent>{content}</CardContent>
    </Card>
  );
}
