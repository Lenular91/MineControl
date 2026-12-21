import { TriangleAlert } from "lucide-react";
import { useId, useState } from "react";

import {
  useCatalogVersion,
  usePerformanceAvailability,
  type Catalog,
  type CatalogVersion,
  type CatalogVersionDetail,
} from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { filterVersions, type ChannelFilter } from "@/features/catalog/filters";
import { FkVersionStep } from "@/features/servers/create/FkVersionStep";
import { JavaStatus } from "@/features/servers/create/JavaStatus";
import {
  availableMods,
  canOptimize,
  javaFor,
  javaNeededToInstall,
  joinNames,
  unavailableReason,
  type ServerForm,
  type Software,
} from "@/features/servers/create/form";
import { cn } from "@/lib/utils";
import { CHANNEL_LABELS, SOFTWARE_LABELS, VERSION_WARNINGS } from "@/lib/labels";

const CHANNELS: readonly { value: ChannelFilter; label: string }[] = [
  { value: "release", label: "Releases" },
  { value: "snapshot", label: "Snapshots" },
  { value: "all", label: "Toutes" },
];

const SOFTWARE_TEXT: Record<Software, string> = {
  vanilla: "Le serveur officiel de Mojang, sans modification.",
  paper: "Serveur optimisé, compatible avec les plugins Bukkit/Spigot.",
  fabric: "Le serveur officiel avec le loader Fabric, pour ajouter des mods.",
  neoforge: "Le serveur officiel préparé par l'installateur de NeoForge, pour ajouter des mods.",
  forge: "Le serveur officiel préparé par l'installateur de Forge, pour ajouter des mods.",
};

const SOFTWARES: readonly Software[] = ["vanilla", "paper", "fabric", "neoforge", "forge"];

/** Whether the version list says this software exists for the version (Vanilla always). */
function offered(version: CatalogVersion | undefined, software: Software): boolean {
  if (software === "vanilla") return true;
  return version?.[software] === true;
}

interface VersionStepProps {
  catalog: Catalog;
  form: ServerForm;
  onChange: (changes: Partial<ServerForm>) => void;
}

/** Choice of the Minecraft version and the server software. */
export function VersionStep({ catalog, form, onChange }: VersionStepProps) {
  if (form.fk) return <FkVersionStep catalog={catalog} form={form} fk={form.fk} onChange={onChange} />;
  return <ClassicVersionStep catalog={catalog} form={form} onChange={onChange} />;
}

function ClassicVersionStep({ catalog, form, onChange }: VersionStepProps) {
  const selectId = useId();
  const [channel, setChannel] = useState<ChannelFilter>(() => {
    const current = catalog.versions.find((version) => version.id === form.minecraftVersion);
    return current?.channel === "snapshot" ? "snapshot" : "release";
  });
  const [historical, setHistorical] = useState(false);
  const versions = filterVersions(catalog.versions, {
    channel,
    historical,
    paperOnly: false,
    search: "",
  });
  // Keep the chosen version listed even when the filters would hide it.
  const chosen = catalog.versions.find((version) => version.id === form.minecraftVersion);
  const options = chosen && !versions.includes(chosen) ? [chosen, ...versions] : versions;

  return (
    <div className="space-y-6">
      <fieldset className="space-y-3">
        <legend className="text-sm font-medium">Version de Minecraft</legend>
        <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Type de version">
          {CHANNELS.map(({ value, label }) => (
            <button
              key={value}
              type="button"
              aria-pressed={channel === value}
              onClick={() => {
                setChannel(value);
              }}
              className={cn(
                "rounded-md border px-3 py-1 text-sm transition-colors",
                channel === value
                  ? "border-primary bg-primary/15 text-foreground"
                  : "text-muted-foreground hover:text-foreground",
              )}
            >
              {label}
            </button>
          ))}
          <Label className="ml-2 font-normal text-muted-foreground">
            <input
              type="checkbox"
              className="accent-primary"
              checked={historical}
              onChange={(event) => {
                setHistorical(event.target.checked);
              }}
            />
            Versions historiques (avant 1.8)
          </Label>
        </div>
        <Label htmlFor={selectId} className="sr-only">
          Version
        </Label>
        <NativeSelect
          id={selectId}
          value={form.minecraftVersion}
          onChange={(event) => {
            const version = catalog.versions.find((item) => item.id === event.target.value);
            // Paper and the mod loaders do not cover every version: fall back to Vanilla rather than fail later.
            onChange({
              minecraftVersion: event.target.value,
              ...(offered(version, form.software) ? {} : { software: "vanilla" }),
            });
          }}
          className="max-w-xs"
        >
          {options.map((version) => (
            <option key={version.id} value={version.id}>
              {version.id}
              {version.id === catalog.latest_release ? " (dernière release)" : ""}
              {version.channel === "snapshot" ? ` (${CHANNEL_LABELS.snapshot.toLowerCase()})` : ""}
            </option>
          ))}
        </NativeSelect>
      </fieldset>

      <fieldset className="space-y-3">
        <legend className="text-sm font-medium">Logiciel serveur</legend>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {SOFTWARES.map((software) => {
            const disabled = !offered(chosen, software);
            return (
              <label
                key={software}
                className={cn(
                  "flex cursor-pointer items-start gap-3 rounded-lg border p-3 transition-colors has-[:focus-visible]:ring-[3px] has-[:focus-visible]:ring-ring",
                  form.software === software ? "border-primary bg-primary/10" : "hover:bg-accent/40",
                  disabled && "cursor-not-allowed opacity-50",
                )}
              >
                <input
                  type="radio"
                  name="software"
                  value={software}
                  className="mt-1.5 accent-primary"
                  checked={form.software === software}
                  disabled={disabled}
                  onChange={() => {
                    onChange({ software });
                  }}
                />
                <span className="space-y-1">
                  <span className="block font-medium">{SOFTWARE_LABELS[software]}</span>
                  <span className="block text-sm text-muted-foreground">
                    {disabled ? "Indisponible pour cette version." : SOFTWARE_TEXT[software]}
                  </span>
                </span>
              </label>
            );
          })}
        </div>
        {form.software !== "paper" && <OptimizedOption form={form} onChange={onChange} />}
        {form.software === "fabric" && (
          <div className="space-y-1 rounded-lg border p-3">
            <Label className="items-start leading-normal font-normal">
              <input
                type="checkbox"
                className="mt-1 accent-primary"
                checked={form.fabricApi}
                onChange={(event) => {
                  onChange({ fabricApi: event.target.checked });
                }}
              />
              <span>Installer Fabric API (recommandé)</span>
            </Label>
            <p className="pl-6 text-xs text-muted-foreground">
              La plupart des mods Fabric en ont besoin. Elle est téléchargée depuis Modrinth et vérifiée ; si
              elle ne peut pas l'être, le serveur est quand même installé.
            </p>
          </div>
        )}
      </fieldset>

      <VersionCheck form={form} />
    </div>
  );
}

/** « Serveur optimisé » (ADR 0038): the performance mods the server would get, or why none. */
function OptimizedOption({ form, onChange }: Omit<VersionStepProps, "catalog">) {
  const availability = usePerformanceAvailability(form.software, form.minecraftVersion);
  const data = availability.data;
  const possible = canOptimize(form.software, data);
  const names = availableMods(data);
  let text: string;
  if (availability.isPending) text = "Recherche des mods de performance…";
  else if (!possible)
    text = `Aucun mod de performance n'existe encore pour ${form.minecraftVersion} : le serveur sera ${SOFTWARE_LABELS[form.software]} standard.`;
  else if (!data?.reachable) text = "Liste vérifiée à l'installation.";
  else text = `Installe ${joinNames(names)} : le serveur est plus fluide et consomme moins de mémoire.`;
  return (
    <div className="space-y-1 rounded-lg border p-3">
      <Label className={cn("items-start leading-normal font-normal", !possible && "opacity-60")}>
        <input
          type="checkbox"
          className="mt-1 accent-primary"
          checked={possible && form.optimized}
          disabled={!possible}
          onChange={(event) => {
            onChange({ optimized: event.target.checked });
          }}
        />
        <span>Serveur optimisé (recommandé)</span>
      </Label>
      <p className="pl-6 text-xs text-muted-foreground">{text}</p>
      {possible && form.software === "vanilla" && (
        <p className="pl-6 text-xs text-muted-foreground">
          Le serveur tourne sur Fabric ; vos amis se connectent avec le launcher officiel, sans rien installer.
        </p>
      )}
    </div>
  );
}

/** Warnings and Java of the chosen version, from the catalogue's detail. */
export function VersionCheck({ form }: { form: ServerForm }) {
  const detail = useCatalogVersion(form.minecraftVersion);

  if (detail.isPending) {
    return (
      <div className="space-y-2" aria-busy="true" aria-label="Chargement de la version">
        <Skeleton className="h-5 w-2/3" />
        <Skeleton className="h-5 w-1/2" />
      </div>
    );
  }
  if (!detail.data) {
    return (
      <ErrorState
        title="Impossible de vérifier cette version"
        error={detail.error}
        onRetry={() => void detail.refetch()}
      />
    );
  }
  return <VersionCheckBody fk={!!form.fk} detail={detail.data} software={form.software} />;
}

function VersionCheckBody({ detail, software, fk }: { fk: boolean; detail: CatalogVersionDetail; software: Software }) {
  const availability = unavailableReason(detail, software);
  const reason = fk && availability ? "Fallen Kingdom exige une version stable de Paper. Choisissez une autre version de Minecraft." : availability;
  const java = javaFor(detail, software);
  return (
    <div className="space-y-3">
      {detail.warnings.map((warning) => (
        <Alert key={warning}>
          <TriangleAlert className="text-warning" />
          <AlertTitle>{VERSION_WARNINGS[warning].title}</AlertTitle>
          <AlertDescription>{VERSION_WARNINGS[warning].text}</AlertDescription>
        </Alert>
      ))}
      {reason !== null ? (
        <p role="alert" className="text-sm text-destructive">
          {reason}
        </p>
      ) : (
        java && (
          <JavaStatus
            java={java}
            installerOf={javaNeededToInstall(software) ? SOFTWARE_LABELS[software] : undefined}
          />
        )
      )}
    </div>
  );
}
