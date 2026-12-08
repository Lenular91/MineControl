import { CalendarClock, Download, Search } from "lucide-react";
import { useId, useState } from "react";

import {
  usePluginSearch,
  type CatalogEntry,
  type CatalogProject,
  type PluginSearch,
  type PluginSearchParams,
  type PluginSort,
  type PluginSource,
  type PluginVersion,
} from "@/api/queries";
import { EmptyState } from "@/components/states/EmptyState";
import { ErrorState } from "@/components/states/ErrorState";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, NativeSelect } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import type { Addon } from "@/features/servers/plugins/addons";
import { FilterChip } from "@/features/servers/plugins/FilterChip";
import { PlayersBadge } from "@/features/servers/plugins/PlayersBadge";
import { PluginIcon } from "@/features/servers/plugins/PluginIcon";
import { VersionsDialog } from "@/features/servers/plugins/VersionsDialog";
import {
  CATEGORY_LABELS,
  SORT_LABELS,
  SOURCE_LABELS,
  formatDownloads,
  projectKey,
} from "@/features/servers/plugins/pluginLabels";
import { formatDate } from "@/lib/format";

const SORTS = Object.keys(SORT_LABELS) as PluginSort[];
const CATEGORIES_SHOWN = 3;

function entryKey(entry: CatalogEntry): string {
  return entry.projects.map((project) => projectKey(project.source, project.project_id)).join("+");
}

function PluginCard({
  entry,
  installed,
  worldgen,
  onVersions,
}: {
  entry: CatalogEntry;
  installed: boolean;
  /** Datapacks: whether it changes how the world is generated. */
  worldgen: boolean;
  onVersions: () => void;
}) {
  return (
    <li
      className="flex min-w-0 flex-col gap-3 rounded-lg border bg-background/40 p-4 transition-colors hover:border-primary/40"
      aria-label={entry.name}
    >
      <div className="flex items-start gap-3">
        <PluginIcon name={entry.name} url={entry.icon_url} />
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <h3 className="truncate font-semibold" title={entry.name}>
              {entry.name}
            </h3>
            {installed && <Badge className="shrink-0">Installé</Badge>}
          </div>
          {entry.author && <p className="truncate text-xs text-muted-foreground">par {entry.author}</p>}
          <PlayersBadge side={entry.players} className="mt-1" />
          {worldgen && (
            <Badge variant="outline" className="mt-1 border-primary/40 text-primary">
              Génération du monde
            </Badge>
          )}
        </div>
      </div>
      <p className="line-clamp-2 flex-1 text-sm text-muted-foreground">
        {entry.description || "Pas de description."}
      </p>
      {entry.categories.length > 0 && (
        <ul className="flex flex-wrap gap-1" aria-label="Catégories">
          {entry.categories.slice(0, CATEGORIES_SHOWN).map((category) => (
            <li key={category}>
              <Badge variant="secondary">{CATEGORY_LABELS[category]}</Badge>
            </li>
          ))}
          {entry.categories.length > CATEGORIES_SHOWN && (
            <li>
              <Badge variant="outline">+{String(entry.categories.length - CATEGORIES_SHOWN)}</Badge>
            </li>
          )}
        </ul>
      )}
      <div className="space-y-2 border-t pt-3">
        <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
          <span className="inline-flex items-center gap-1 tabular-nums">
            <Download className="size-3.5" aria-hidden />
            {formatDownloads(entry.downloads)} téléchargements
          </span>
          {entry.updated && (
            <span className="inline-flex items-center gap-1 tabular-nums" title="Dernière mise à jour">
              <CalendarClock className="size-3.5" aria-hidden />
              <span className="sr-only">Mis à jour le </span>
              {formatDate(new Date(entry.updated))}
            </span>
          )}
        </p>
        <div className="flex items-center gap-2">
          <span className="flex flex-wrap gap-1">
            {entry.projects.map((project) => (
              <Badge key={project.source} variant="outline">
                {SOURCE_LABELS[project.source]}
              </Badge>
            ))}
          </span>
          <Button type="button" variant="outline" size="sm" className="ml-auto" onClick={onVersions}>
            Versions
          </Button>
        </div>
      </div>
    </li>
  );
}

/** Why a source has no results: down, unreadable, or not searched for this category. */
function SourceNotes({ data }: { data: PluginSearch }) {
  const notes = data.sources.flatMap((source) => {
    const name = SOURCE_LABELS[source.source];
    if (source.skipped && data.category) {
      return [`La catégorie « ${CATEGORY_LABELS[data.category]} » n'existe pas sur ${name} : il n'y est pas cherché.`];
    }
    if (source.error_code === "source_invalid") {
      return [`${name} a envoyé une réponse inattendue : ses résultats manquent.`];
    }
    if (source.error_code) {
      return [`${name} ne répond pas pour l'instant : ses résultats manquent. Réessayez plus tard.`];
    }
    return [];
  });
  return notes.map((note) => (
    <p key={note} className="text-sm text-warning" role="status">
      {note}
    </p>
  ));
}

interface PluginCatalogProps {
  addon: Addon;
  serverId: string;
  installed: Set<string>;
  pending: boolean;
  onInstall: (project: CatalogProject, version: PluginVersion) => void;
}

/** Search the catalogue for plugins (Modrinth, Hangar) or mods (Modrinth) of this server's version,
 * and install one. */
export function PluginCatalog({ addon, serverId, installed, pending, onInstall }: PluginCatalogProps) {
  const inputId = useId();
  const sortId = useId();
  const [text, setText] = useState("");
  const [search, setSearch] = useState<PluginSearchParams>({
    query: "",
    source: null,
    offset: 0,
    category: null,
    sort: null,
  });
  const [opened, setOpened] = useState<CatalogEntry | null>(null);
  const results = usePluginSearch(serverId, search, addon.kind);
  const sources: (PluginSource | null)[] = addon.sources.length > 1 ? [null, ...addon.sources] : [];

  const run = (next: PluginSearchParams) => {
    setSearch(next);
    setOpened(null);
  };
  const isInstalled = (entry: CatalogEntry) =>
    entry.projects.some((project) => installed.has(projectKey(project.source, project.project_id)));

  let body;
  if (results.isPending) {
    body = (
      <div className="grid gap-3 sm:grid-cols-2" aria-busy="true" aria-label="Recherche en cours">
        {Array.from({ length: 4 }, (_, index) => (
          <Skeleton key={index} className="h-44 w-full" />
        ))}
      </div>
    );
  } else if (!results.data) {
    body = (
      <ErrorState title="La recherche a échoué" error={results.error} onRetry={() => void results.refetch()} />
    );
  } else {
    const { sources, items: entries, page_size: pageSize } = results.data;
    const more = sources.some((source) => source.total > search.offset + pageSize);
    body = (
      <div className="space-y-3">
        <SourceNotes data={results.data} />
        {entries.length === 0 ? (
          <EmptyState icon={Search} title={`Aucun ${addon.noun} trouvé`}>
            Pour {addon.softwareLabel} {results.data.minecraft_version}. Essayez d'autres mots, en anglais de préférence, ou une autre
            catégorie.
          </EmptyState>
        ) : (
          <ul className="grid gap-3 sm:grid-cols-2" aria-label="Résultats">
            {entries.map((entry) => (
              <PluginCard
                key={entryKey(entry)}
                entry={entry}
                installed={isInstalled(entry)}
                worldgen={addon.kind === "datapacks" && entry.worldgen}
                onVersions={() => {
                  setOpened(entry);
                }}
              />
            ))}
          </ul>
        )}
        {(search.offset > 0 || more) && (
          <div className="flex items-center justify-end gap-2">
            <Button
              type="button"
              variant="ghost"
              size="sm"
              disabled={search.offset === 0}
              onClick={() => {
                run({ ...search, offset: Math.max(0, search.offset - pageSize) });
              }}
            >
              Précédents
            </Button>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              disabled={!more}
              onClick={() => {
                run({ ...search, offset: search.offset + pageSize });
              }}
            >
              Suivants
            </Button>
          </div>
        )}
      </div>
    );
  }

  const sort = search.sort ?? (search.query ? "relevance" : "downloads");
  return (
    <div className="space-y-4">
      <form
        className="flex flex-wrap items-end gap-2"
        role="search"
        onSubmit={(event) => {
          event.preventDefault();
          run({ ...search, query: text.trim(), offset: 0 });
        }}
      >
        <div className="min-w-48 flex-1">
          <Label htmlFor={inputId} className="sr-only">
            Rechercher un {addon.noun}
          </Label>
          <Input
            id={inputId}
            value={text}
            maxLength={100}
            placeholder={addon.searchExample}
            onChange={(event) => {
              setText(event.target.value);
            }}
          />
        </div>
        <Button type="submit" disabled={results.isFetching}>
          <Search />
          Rechercher
        </Button>
      </form>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <div className="flex items-center gap-2">
          <Label htmlFor={sortId} className="text-sm whitespace-nowrap text-muted-foreground">
            Trier par
          </Label>
          <NativeSelect
            id={sortId}
            className="w-auto"
            value={sort}
            onChange={(event) => {
              run({ ...search, sort: event.target.value as PluginSort, offset: 0 });
            }}
          >
            {SORTS.map((item) => (
              <option key={item} value={item}>
                {SORT_LABELS[item]}
              </option>
            ))}
          </NativeSelect>
        </div>
        {sources.length > 0 && (
          <div className="flex gap-1" role="group" aria-label="Source">
            {sources.map((source) => (
              <Button
                key={source ?? "all"}
                type="button"
                size="sm"
                variant={search.source === source ? "secondary" : "ghost"}
                aria-pressed={search.source === source}
                onClick={() => {
                  run({ ...search, source, offset: 0 });
                }}
              >
                {source ? SOURCE_LABELS[source] : "Toutes"}
              </Button>
            ))}
          </div>
        )}
      </div>
      <div className="flex flex-wrap gap-1.5" role="group" aria-label="Catégorie">
        {[null, ...addon.categories].map((category) => (
          <FilterChip
            key={category ?? "all"}
            active={search.category === category}
            onClick={() => {
              run({ ...search, category, offset: 0 });
            }}
          >
            {category ? CATEGORY_LABELS[category] : "Toutes les catégories"}
          </FilterChip>
        ))}
      </div>
      {results.data && (
        <p className="text-xs text-muted-foreground">
          Compatibles avec {addon.softwareLabel} {results.data.minecraft_version}.
        </p>
      )}
      {body}
      {opened && (
        <VersionsDialog
          addon={addon}
          serverId={serverId}
          entry={opened}
          installed={isInstalled(opened)}
          pending={pending}
          onInstall={(project, version) => {
            setOpened(null);
            onInstall(project, version);
          }}
          onClose={() => {
            setOpened(null);
          }}
        />
      )}
    </div>
  );
}
