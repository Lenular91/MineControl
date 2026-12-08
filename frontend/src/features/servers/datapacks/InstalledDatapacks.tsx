import { Folder, Package, Power, PowerOff, Trash2, TriangleAlert } from "lucide-react";

import type { DatapackItem, PluginUpdate } from "@/api/queries";
import { ConfirmDialog } from "@/components/feedback/ConfirmDialog";
import { EmptyState } from "@/components/states/EmptyState";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { UpdateLine } from "@/features/servers/plugins/InstalledPlugins";
import { formatBytes } from "@/lib/format";

const PROBLEMS: Record<NonNullable<DatapackItem["problem"]>, string> = {
  invalid_zip: "Ce fichier n'est pas une archive .zip valide.",
  no_pack_mcmeta: "Pas de pack.mcmeta à la racine : Minecraft ne le chargera pas.",
  invalid_pack_mcmeta: "Son pack.mcmeta est illisible.",
};

const WORLDGEN_EXISTING = "Ne change que les zones jamais explorées. Redémarrez le serveur pour l'appliquer.";

interface InstalledDatapacksProps {
  datapacks: DatapackItem[];
  worldExists: boolean;
  updates: Map<string, PluginUpdate>;
  deleting: string | null;
  pending: boolean;
  failure: unknown;
  onAskDelete: (fileName: string | null) => void;
  onToggle: (pack: DatapackItem) => void;
  onDelete: (pack: DatapackItem) => void;
  onUpdate: (pack: DatapackItem, versionId: string) => void;
}

/** The packs of the world: archives and folders, from the catalogue or added by hand. */
export function InstalledDatapacks({
  datapacks,
  worldExists,
  updates,
  deleting,
  pending,
  failure,
  onAskDelete,
  onToggle,
  onDelete,
  onUpdate,
}: InstalledDatapacksProps) {
  if (datapacks.length === 0) {
    return (
      <EmptyState icon={Package} title="Aucun datapack">
        Cherchez-en un dans le catalogue, ou déposez un .zip dans le dossier world/datapacks depuis la section Fichiers.
      </EmptyState>
    );
  }
  return (
    <ul className="divide-y rounded-md border" aria-label="Datapacks installés">
      {datapacks.map((pack) => {
        const key = `${pack.file_name}-${String(pack.enabled)}`;
        const title = pack.origin?.project_name ?? pack.file_name;
        const update = updates.get(pack.file_name);
        return (
          <li key={key} className="space-y-2 p-3" aria-label={title}>
            <div className="flex flex-wrap items-start gap-3">
              <div className="min-w-0 flex-1 space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  {pack.is_folder && <Folder className="size-4 text-muted-foreground" aria-label="Dossier" />}
                  <span className={pack.enabled ? "font-medium" : "font-medium text-muted-foreground"}>{title}</span>
                  {pack.origin && <span className="text-sm text-muted-foreground">{pack.origin.version_name}</span>}
                  {pack.origin ? (
                    <Badge variant="outline">Modrinth</Badge>
                  ) : (
                    <Badge variant="outline" className="text-muted-foreground">
                      Ajouté à la main
                    </Badge>
                  )}
                  {pack.worldgen && (
                    <Badge variant="outline" className="border-primary/40 text-primary">
                      Génération du monde
                    </Badge>
                  )}
                  {!pack.enabled && <Badge variant="secondary">Désactivé</Badge>}
                </div>
                <p className="truncate text-xs text-muted-foreground" title={pack.file_name}>
                  {pack.file_name}
                  {!pack.is_folder && ` · ${formatBytes(pack.size_bytes)}`}
                </p>
                {pack.description && <p className="line-clamp-2 text-sm text-muted-foreground">{pack.description}</p>}
                {pack.worldgen && pack.enabled && worldExists && (
                  <p className="text-xs text-muted-foreground">{WORLDGEN_EXISTING}</p>
                )}
              </div>
              <div className="flex shrink-0 gap-1">
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  disabled={pending}
                  aria-label={`${pack.enabled ? "Désactiver" : "Activer"} ${pack.file_name}`}
                  onClick={() => {
                    onToggle(pack);
                  }}
                >
                  {pack.enabled ? <PowerOff /> : <Power />}
                  {pack.enabled ? "Désactiver" : "Activer"}
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  className="text-destructive hover:text-destructive"
                  disabled={pending}
                  aria-label={`Supprimer ${pack.file_name}`}
                  onClick={() => {
                    onAskDelete(pack.file_name);
                  }}
                >
                  <Trash2 />
                </Button>
              </div>
            </div>
            {pack.problem && (
              <p className="flex items-start gap-2 text-sm text-warning">
                <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
                {PROBLEMS[pack.problem]}
              </p>
            )}
            {update && (
              <UpdateLine
                update={update}
                pending={pending}
                onUpdate={(versionId) => {
                  onUpdate(pack, versionId);
                }}
              />
            )}
            {deleting === pack.file_name && (
              <ConfirmDialog
                title={`Confirmer la suppression de ${pack.file_name}`}
                confirmLabel="Supprimer"
                pending={pending}
                failure={failure ? { title: "Suppression impossible", error: failure } : null}
                onConfirm={() => {
                  onDelete(pack);
                }}
                onCancel={() => {
                  onAskDelete(null);
                }}
              >
                <p>
                  Supprimer « {pack.file_name} » ? Il ne pourra pas être récupéré, sauf depuis une sauvegarde.
                </p>
              </ConfirmDialog>
            )}
          </li>
        );
      })}
    </ul>
  );
}
