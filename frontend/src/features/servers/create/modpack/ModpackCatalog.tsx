import { CalendarClock, Download, Search } from "lucide-react";
import { useId, useState } from "react";

import {
  useDownloadModpack,
  useModpackSearch,
  type ModpackLoader,
  type ModpackPreview,
  type ModpackProject,
  type ModpackSearchParams,
  type PluginSort,
} from "@/api/queries";
import { EmptyState } from "@/components/states/EmptyState";
import { ErrorState } from "@/components/states/ErrorState";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, NativeSelect } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { ModpackVersionsDialog } from "@/features/servers/create/modpack/ModpackVersionsDialog";
import { PluginIcon } from "@/features/servers/plugins/PluginIcon";
import { SORT_LABELS, formatDownloads } from "@/features/servers/plugins/pluginLabels";
import { formatDate } from "@/lib/format";
import { SOFTWARE_LABELS } from "@/lib/labels";

const SORTS = Object.keys(SORT_LABELS) as PluginSort[];
const LOADERS: readonly ModpackLoader[] = ["fabric", "neoforge", "forge"];
const PAGE_SIZE = 20; // the backend's page
const VERSIONS_SHOWN = 3;

/** The Minecraft versions a pack covers, newest last; the oldest are summed up. */
function gameVersions(versions: readonly string[]): string {
  if (versions.length === 0) return "?";
  const shown = versions.slice(-VERSIONS_SHOWN).join(", ");
  return versions.length > VERSIONS_SHOWN ? `… ${shown}` : shown;
}

function ModpackCard({ project, onVersions }: { project: ModpackProject; onVersions: () => void }) {
  return (
    <li
      className="flex min-w-0 flex-col gap-3 rounded-lg border bg-background/40 p-4 transition-colors hover:border-primary/40"
      aria-label={project.name}
    >
      <div className="flex items-start gap-3">
        <PluginIcon name={project.name} url={project.icon_url} />
        <div className="min-w-0 flex-1">
          <h3 className="truncate font-semibold" title={project.name}>
            {project.name}
          </h3>
          {project.author && <p className="truncate text-xs text-muted-foreground">par {project.author}</p>}
          <div className="mt-1 flex flex-wrap gap-1">
            <Badge variant="secondary">Minecraft {gameVersions(project.game_versions)}</Badge>
            {project.loaders.map((loader) => (
              <Badge key={loader} variant="outline">
                {SOFTWARE_LABELS[loader]}
              </Badge>
            ))}
          </div>
        </div>
      </div>
      <p className="line-clamp-2 flex-1 text-sm text-muted-foreground">{project.description || "Pas de description."}</p>
      <div className="flex items-center gap-3 border-t pt-3">
        <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
          <span className="inline-flex items-center gap-1 tabular-nums">
            <Download className="size-3.5" aria-hidden />
            {formatDownloads(project.downloads)}
          </span>
          {project.updated && (
            <span className="inline-flex items-center gap-1 tabular-nums" title="Dernière mise à jour">
              <CalendarClock className="size-3.5" aria-hidden />
              <span className="sr-only">Mis à jour le </span>
              {formatDate(new Date(project.updated))}
            </span>
          )}
        </p>
        <Button type="button" variant="outline" size="sm" className="ml-auto" onClick={onVersions}>
          Versions
        </Button>
      </div>
    </li>
  );
}

/** Modrinth's modpacks for servers (Fabric, NeoForge, Forge); choosing a version downloads and reads it. */
export function ModpackCatalog({ onChosen }: { onChosen: (preview: ModpackPreview) => void }) {
  const inputId = useId();
  const sortId = useId();
  const loaderId = useId();
  const [text, setText] = useState("");
  const [search, setSearch] = useState<ModpackSearchParams>({ query: "", offset: 0, sort: null, loader: null });
  const [opened, setOpened] = useState<ModpackProject | null>(null);
  const results = useModpackSearch(search);
  const download = useDownloadModpack();

  const run = (next: ModpackSearchParams) => {
    setSearch(next);
    setOpened(null);
  };

  let body;
  if (results.isPending) {
    body = (
      <div className="grid gap-3 sm:grid-cols-2" aria-busy="true" aria-label="Recherche en cours">
        {Array.from({ length: 4 }, (_, index) => (
          <Skeleton key={index} className="h-40 w-full" />
        ))}
      </div>
    );
  } else if (!results.data) {
    body = <ErrorState title="La recherche a échoué" error={results.error} onRetry={() => void results.refetch()} />;
  } else if (results.data.items.length === 0) {
    body = (
      <EmptyState icon={Search} title="Aucun modpack trouvé">
        Essayez d'autres mots, en anglais de préférence.
      </EmptyState>
    );
  } else {
    const more = results.data.total > search.offset + PAGE_SIZE;
    body = (
      <div className="space-y-3">
        <ul className="grid gap-3 sm:grid-cols-2" aria-label="Résultats">
          {results.data.items.map((project) => (
            <ModpackCard
              key={project.project_id}
              project={project}
              onVersions={() => {
                download.reset();
                setOpened(project);
              }}
            />
          ))}
        </ul>
        {(search.offset > 0 || more) && (
          <div className="flex items-center justify-end gap-2">
            <Button
              type="button"
              variant="ghost"
              size="sm"
              disabled={search.offset === 0}
              onClick={() => {
                run({ ...search, offset: Math.max(0, search.offset - PAGE_SIZE) });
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
                run({ ...search, offset: search.offset + PAGE_SIZE });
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
            Rechercher un modpack
          </Label>
          <Input
            id={inputId}
            value={text}
            maxLength={100}
            placeholder="Ex. : optimized, create, skyblock…"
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
        <div className="flex items-center gap-2">
          <Label htmlFor={loaderId} className="text-sm whitespace-nowrap text-muted-foreground">
            Loader
          </Label>
          <NativeSelect
            id={loaderId}
            className="w-auto"
            value={search.loader ?? ""}
            onChange={(event) => {
              const value = event.target.value;
              run({ ...search, loader: value ? (value as ModpackLoader) : null, offset: 0 });
            }}
          >
            <option value="">Tous</option>
            {LOADERS.map((loader) => (
              <option key={loader} value={loader}>
                {SOFTWARE_LABELS[loader]}
              </option>
            ))}
          </NativeSelect>
        </div>
        <p className="text-xs text-muted-foreground">
          Modpacks Fabric, NeoForge et Forge de Modrinth qui tournent sur un serveur.
        </p>
      </div>
      {body}
      {opened && (
        <ModpackVersionsDialog
          project={opened}
          pendingVersion={download.isPending ? (download.variables.versionId) : null}
          error={download.isError ? download.error : null}
          onChoose={(version) => {
            download.mutate(
              { projectId: version.project_id, versionId: version.version_id },
              {
                onSuccess: (preview) => {
                  setOpened(null);
                  onChosen(preview);
                },
              },
            );
          }}
          onClose={() => {
            setOpened(null);
          }}
        />
      )}
    </div>
  );
}
