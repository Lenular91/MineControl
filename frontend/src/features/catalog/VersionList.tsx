import { useState } from "react";

import type { CatalogVersion } from "@/api/queries";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { VersionBadges } from "@/features/catalog/VersionBadges";
import { formatDate } from "@/lib/format";
import { CHANNEL_LABELS } from "@/lib/labels";
import { cn } from "@/lib/utils";

const PAGE_SIZE = 50;

interface VersionListProps {
  versions: readonly CatalogVersion[];
  selectedId: string | null;
  onSelect: (versionId: string) => void;
}

export function VersionList({ versions, selectedId, onSelect }: VersionListProps) {
  const [shown, setShown] = useState(PAGE_SIZE);
  const visible = versions.slice(0, shown);

  return (
    <div className="space-y-3">
      <ul aria-label="Versions" className="divide-y rounded-xl border">
        {visible.map((version) => {
          const selected = version.id === selectedId;
          return (
            <li key={version.id}>
              <button
                type="button"
                aria-current={selected ? "true" : undefined}
                onClick={() => { onSelect(version.id); }}
                className={cn(
                  "flex w-full items-center gap-3 px-4 py-2.5 text-left text-sm transition-colors hover:bg-accent/60",
                  "focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none",
                  selected && "bg-accent",
                )}
              >
                <span className="min-w-0 flex-1 truncate font-medium">{version.id}</span>
                {version.channel === "snapshot" && (
                  <Badge variant="outline" className="hidden sm:inline-flex">
                    {CHANNEL_LABELS.snapshot}
                  </Badge>
                )}
                <VersionBadges version={version} />
                <time className="hidden w-24 shrink-0 text-right text-xs text-muted-foreground sm:block" dateTime={version.released_at}>
                  {formatDate(new Date(version.released_at))}
                </time>
              </button>
            </li>
          );
        })}
      </ul>
      <p className="text-xs text-muted-foreground" aria-live="polite">
        {visible.length} sur {versions.length} version{versions.length > 1 ? "s" : ""}
      </p>
      {shown < versions.length && (
        <Button variant="outline" size="sm" onClick={() => { setShown(shown + PAGE_SIZE); }}>
          Afficher plus
        </Button>
      )}
    </div>
  );
}
