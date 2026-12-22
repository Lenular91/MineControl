import { Clock3, SlidersHorizontal } from "lucide-react";
import { Link } from "react-router";

import { Button } from "@/components/ui/button";
import { usePreferences } from "@/features/preferences/preferences";
import { HanamiLights } from "./HanamiLights";
import { formatTime } from "@/lib/format";
import { cn } from "@/lib/utils";

export function DashboardBanner({ collectedAt, preview = false }: {
  collectedAt?: string | undefined;
  preview?: boolean;
}) {
  const { prefs: { banner, theme } } = usePreferences();
  const Title = preview ? "h2" : "h1";
  return (
    <div className={cn(
      "@container/banner relative isolate flex items-center justify-between gap-3",
      banner && "min-h-32 overflow-hidden rounded-xl border bg-card p-5 sm:min-h-40 sm:px-8",
    )}>
      {banner && (
        <>
          <img alt="" src={`/themes/${theme}.png`}
            className="absolute inset-y-0 right-0 -z-20 h-full w-[75%] max-w-[48rem] object-cover [image-rendering:pixelated]" />
          <div className="absolute inset-y-0 right-0 -z-10 w-[75%] max-w-[48rem] bg-linear-to-r from-card via-card/75 to-transparent sm:via-transparent" />
          {theme === "sakura" && (
            <HanamiLights className="pointer-events-none absolute inset-y-0 right-0 -z-10 h-full w-[75%] max-w-[48rem]" />
          )}
        </>
      )}
      <div className="min-w-0 space-y-2">
        <Title className="font-title text-2xl leading-tight font-bold sm:text-3xl">{preview ? "Aperçu de l’accueil" : "Tableau de bord"}</Title>
        {collectedAt && (
          <p className="flex items-center gap-1.5 text-xs text-muted-foreground sm:text-sm">
            <Clock3 aria-hidden className="size-3.5" />
            Mis à jour à {formatTime(new Date(collectedAt))}
          </p>
        )}
      </div>
      {!preview && (
        <Button asChild size="sm" variant="outline"
          className={banner ? "self-start bg-background/80 backdrop-blur-md dark:bg-background/80 dark:hover:bg-background" : ""}>
          <Link to="/settings?section=dashboard" title="Personnaliser le tableau de bord" aria-label="Personnaliser le tableau de bord">
            <SlidersHorizontal /><span className="hidden sm:inline">Personnaliser</span>
          </Link>
        </Button>
      )}
    </div>
  );
}
