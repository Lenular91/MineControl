import { ChevronDown, ChevronUp, Download, ExternalLink, Search } from "lucide-react";
import { useId, useState } from "react";

import { errorMessage } from "@/api/client";
import {
  usePluginSearch,
  usePluginVersions,
  type CatalogEntry,
  type CatalogProject,
  type PluginVersion,
  type PluginSearchParams,
  type PluginSource,
} from "@/api/queries";
import { EmptyState } from "@/components/states/EmptyState";
import { ErrorState } from "@/components/states/ErrorState";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { CHANNEL_LABELS, SOURCE_LABELS, formatDownloads, projectKey } from "@/features/servers/plugins/pluginLabels";
import { formatBytes, formatDate } from "@/lib/format";

const SOURCES: (PluginSource | null)[] = [null, "modrinth", "hangar"];
const VERSIONS_SHOWN = 8;

function VersionRow({
  version,
  installed,
  pending,
  onInstall,
}: {
  version: PluginVersion;
  installed: boolean;
  pending: boolean;
  onInstall: () => void;
}) {
  return (
    <li className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2 text-sm">
      <span className="font-medium">{version.name}</span>
      <Badge variant={version.channel === "release" ? "outline" : "secondary"}>{CHANNEL_LABELS[version.channel]}</Badge>
      <span className="text-muted-foreground tabular-nums">{formatDate(new Date(version.published))}</span>
      {version.file && <span className="text-muted-foreground tabular-nums">{formatBytes(version.file.size)}</span>}
      {version.dependencies.length > 0 && (
        <span className="text-muted-foreground">Demande : {version.dependencies.map((item) => item.name).join(", ")}</span>
      )}
      <span className="ml-auto">
        {version.file ? (
          <Button
            type="button"
            size="sm"
            disabled={pending || installed}
            aria-label={`Installer la version ${version.name}`}
            onClick={onInstall}
          >
            <Download />
            Installer
          </Button>
        ) : (
          <span className="flex items-center gap-2 text-xs text-muted-foreground">
            Hébergée ailleurs, non vérifiable
            {version.external_url && (
              <a
                href={version.external_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 text-primary underline-offset-4 hover:underline"
              >
                Ouvrir <ExternalLink className="size-3" aria-hidden />
              </a>
            )}
          </span>
        )}
      </span>
    </li>
  );
}

function VersionsPanel({
  serverId,
  project,
  installed,
  pending,
  onInstall,
}: {
  serverId: string;
  project: CatalogProject;
  installed: boolean;
  pending: boolean;
  onInstall: (version: PluginVersion) => void;
}) {
  const versions = usePluginVersions(serverId, project);
  if (versions.isPending) {
    return <Skeleton className="h-16 w-full" aria-label="Chargement des versions" />;
  }
  if (!versions.data) {
    return <p className="text-sm text-destructive">{errorMessage(versions.error)}</p>;
  }
  const items = versions.data.items;
  if (items.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">
        Aucune version pour Paper {versions.data.minecraft_version} dans {SOURCE_LABELS[project.source]}.
      </p>
    );
  }
  return (
    <div className="space-y-1">
      {installed && <p className="text-sm text-muted-foreground">Déjà installé : mettez-le à jour depuis l'onglet Installés.</p>}
      <ul className="divide-y" aria-label={`Versions de ${project.name}`}>
        {items.slice(0, VERSIONS_SHOWN).map((version) => (
          <VersionRow
            key={version.version_id}
            version={version}
            installed={installed}
            pending={pending}
            onInstall={() => {
              onInstall(version);
            }}
          />
        ))}
      </ul>
      {items.length > VERSIONS_SHOWN && (
        <p className="text-xs text-muted-foreground">
          {String(items.length - VERSIONS_SHOWN)} versions plus anciennes ne sont pas affichées.
        </p>
      )}
    </div>
  );
}

function ProjectRow({
  serverId,
  entry,
  open,
  installed,
  pending,
  onToggle,
  onInstall,
}: {
  serverId: string;
  entry: CatalogEntry;
  open: boolean;
  installed: boolean;
  pending: boolean;
  onToggle: () => void;
  onInstall: (version: PluginVersion) => void;
}) {
  const project = entry.projects[0];
  if (!project) return null;
  return (
    <li className="space-y-2 p-3" aria-label={entry.name}>
      <div className="flex items-start gap-3">
        <div
          className="flex size-9 shrink-0 items-center justify-center rounded-md bg-accent font-semibold text-primary"
          aria-hidden
        >
          {project.name.charAt(0).toUpperCase()}
        </div>
        <div className="min-w-0 flex-1 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-medium">{entry.name}</span>
            {entry.projects.map((item) => (
              <Badge key={item.source} variant="outline">
                {SOURCE_LABELS[item.source]}
              </Badge>
            ))}
            {installed && <Badge variant="secondary">Installé</Badge>}
          </div>
          <p className="text-xs text-muted-foreground">
            {entry.author && `par ${entry.author} · `}
            {formatDownloads(entry.downloads)} téléchargements
            {entry.updated && ` · mis à jour le ${formatDate(new Date(entry.updated))}`}
          </p>
          {entry.description && <p className="line-clamp-2 text-sm text-muted-foreground">{entry.description}</p>}
        </div>
        <div className="flex shrink-0 gap-1">
          <Button asChild variant="ghost" size="sm">
            <a href={project.page_url} target="_blank" rel="noopener noreferrer" aria-label={`Page de ${project.name}`}>
              <ExternalLink />
            </a>
          </Button>
          <Button type="button" variant="outline" size="sm" aria-expanded={open} onClick={onToggle}>
            Versions
            {open ? <ChevronUp /> : <ChevronDown />}
          </Button>
        </div>
      </div>
      {open && (
        <div className="ml-12">
          <VersionsPanel
            serverId={serverId}
            project={project}
            installed={installed}
            pending={pending}
            onInstall={onInstall}
          />
        </div>
      )}
    </li>
  );
}

interface PluginCatalogProps {
  serverId: string;
  installed: Set<string>;
  pending: boolean;
  onInstall: (project: CatalogProject, version: PluginVersion) => void;
}

/** Search Modrinth and Hangar for plugins of this server's Paper version, and install one. */
export function PluginCatalog({ serverId, installed, pending, onInstall }: PluginCatalogProps) {
  const inputId = useId();
  const [text, setText] = useState("");
  const [search, setSearch] = useState<PluginSearchParams>({ query: "", source: null, offset: 0 });
  const [opened, setOpened] = useState<string | null>(null);
  const results = usePluginSearch(serverId, search);

  const run = (next: PluginSearchParams) => {
    setSearch(next);
    setOpened(null);
  };

  let body;
  if (results.isPending) {
    body = (
      <div className="space-y-2" aria-busy="true" aria-label="Recherche en cours">
        <Skeleton className="h-16 w-full" />
        <Skeleton className="h-16 w-full" />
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
        {sources
          .filter((source) => source.error_code)
          .map((source) => (
            <p key={source.source} className="text-sm text-warning" role="status">
              {source.error_code === "source_invalid"
                ? `${SOURCE_LABELS[source.source]} a envoyé une réponse inattendue : ses résultats manquent.`
                : `${SOURCE_LABELS[source.source]} ne répond pas pour l'instant : ses résultats manquent. Réessayez plus tard.`}
            </p>
          ))}
        {entries.length === 0 ? (
          <EmptyState icon={Search} title="Aucun plugin trouvé">
            Pour Paper {results.data.minecraft_version}. Essayez d'autres mots, en anglais de préférence.
          </EmptyState>
        ) : (
          <ul className="divide-y rounded-md border" aria-label="Résultats">
            {entries.map((entry) => {
              const keys = entry.projects.map((item) => projectKey(item.source, item.project_id));
              const key = keys.join("+");
              const main = entry.projects[0];
              return (
                <ProjectRow
                  key={key}
                  serverId={serverId}
                  entry={entry}
                  open={opened === key}
                  installed={keys.some((item) => installed.has(item))}
                  pending={pending}
                  onToggle={() => {
                    setOpened(opened === key ? null : key);
                  }}
                  onInstall={(version) => {
                    if (main) onInstall(main, version);
                  }}
                />
              );
            })}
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
        <div className="min-w-48 flex-1 space-y-1">
          <Label htmlFor={inputId} className="sr-only">
            Rechercher un plugin
          </Label>
          <Input
            id={inputId}
            value={text}
            maxLength={100}
            placeholder="Rechercher un plugin (ex. : hide and seek, permissions…)"
            onChange={(event) => {
              setText(event.target.value);
            }}
          />
        </div>
        <Button type="submit" disabled={results.isFetching}>
          <Search />
          Rechercher
        </Button>
        <div className="flex gap-1" role="group" aria-label="Source">
          {SOURCES.map((source) => (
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
      </form>
      {search.query === "" && results.data && (
        <p className="text-xs text-muted-foreground">Les plus téléchargés pour Paper {results.data.minecraft_version}.</p>
      )}
      {body}
    </div>
  );
}
