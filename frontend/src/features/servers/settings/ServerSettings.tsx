import { CheckCircle2, SlidersHorizontal } from "lucide-react";
import { useState, type ReactNode } from "react";

import { errorMessage } from "@/api/client";
import {
  useServerProperties,
  useUpdateProperties,
  type PropertyCategory,
  type PropertyItem,
  type ServerItem,
  type ServerProperties,
} from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Notice } from "@/components/states/Notice";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { OtherProperties } from "@/features/servers/settings/OtherProperties";
import { PropertyField } from "@/features/servers/settings/PropertyField";
import { ReliabilitySettings } from "@/features/servers/settings/ReliabilitySettings";
import { ServerIconCard } from "@/features/servers/identity/ServerIconCard";
import { ServerConfiguration } from "@/features/servers/settings/ServerConfiguration";
import { ServerRecommendations } from "@/features/servers/settings/ServerRecommendations";
import { CATEGORIES, CATEGORY_LABELS } from "@/features/servers/settings/propertyLabels";
import {
  EMPTY_DRAFT,
  buildRequest,
  changeCount,
  currentValue,
  draftError,
  type Draft,
} from "@/features/servers/settings/settingsDraft";

type Tab = PropertyCategory | "other" | "managed";

const TAB_LABELS: Record<"other" | "managed", string> = { other: "Autres", managed: "Gérés par MineControl" };

function tabOf(item: PropertyItem): Tab {
  if (item.lock === "managed") return "managed";
  return item.category ?? "other";
}

function ManagedList({ items }: { items: PropertyItem[] }) {
  return (
    <div className="space-y-3">
      <p className="text-sm text-muted-foreground">
        MineControl écrit ces réglages à chaque démarrage : modifiez le port, les joueurs, le mode de jeu, la difficulté
        et le message dans « Configuration », plus haut.
      </p>
      <dl className="grid gap-x-4 gap-y-1 text-sm sm:grid-cols-[minmax(0,16rem)_minmax(0,1fr)]">
        {items.map((item) => (
          <div key={item.key} className="contents">
            <dt className="truncate font-mono text-muted-foreground" title={item.key}>
              {item.key}
            </dt>
            <dd className="truncate" title={item.key.endsWith("-secret") ? undefined : (item.value ?? undefined)}>
              {item.key.endsWith("-secret") ? "••••••" : item.value === "" ? "—" : item.value}
            </dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

interface SettingsFormProps {
  server: ServerItem;
  properties: ServerProperties;
}

function SettingsForm({ server, properties }: SettingsFormProps) {
  const update = useUpdateProperties(server.id);
  const [draft, setDraft] = useState<Draft>(EMPTY_DRAFT);
  const [saved, setSaved] = useState(false);
  const items = properties.items;
  const tabs = [
    ...CATEGORIES.filter((category) => items.some((item) => tabOf(item) === category)),
    "other" as const,
    ...(items.some((item) => item.lock === "managed") ? ["managed" as const] : []),
  ];
  const [chosen, setTab] = useState<Tab>(tabs[0] ?? "other");
  const tab = tabs.includes(chosen) ? chosen : (tabs[0] ?? "other");
  const request = buildRequest(items, draft);
  const count = changeCount(request);
  const invalid = draftError(items, draft) !== null;
  const starting = server.status === "starting";
  const disabled = update.isPending;
  const taken = new Set(items.map((item) => item.key));

  const edit = (next: (draft: Draft) => Draft) => {
    setSaved(false);
    update.reset();
    setDraft(next);
  };
  const setValue = (key: string, value: string) => {
    edit((current) => ({ ...current, values: { ...current.values, [key]: value } }));
  };

  const shown = items.filter((item) => tabOf(item) === tab);
  let panel: ReactNode;
  if (tab === "managed") {
    panel = <ManagedList items={shown} />;
  } else if (tab === "other") {
    panel = (
      <OtherProperties
        items={shown}
        draft={draft}
        taken={taken}
        disabled={disabled}
        onChange={setValue}
        onRemove={(key, removed) => {
          edit((current) => ({
            ...current,
            removed: removed ? [...current.removed, key] : current.removed.filter((other) => other !== key),
          }));
        }}
        onDiscard={(key) => {
          edit((current) => ({
            ...current,
            values: Object.fromEntries(Object.entries(current.values).filter(([other]) => other !== key)),
          }));
        }}
      />
    );
  } else {
    panel = (
      <div className="grid gap-3 md:grid-cols-2">
        {shown.map((item) => (
          <PropertyField
            key={item.key}
            item={item}
            value={currentValue(item, draft)}
            changed={item.key in request.changes}
            disabled={disabled}
            onChange={(value) => {
              setValue(item.key, value);
            }}
          />
        ))}
      </div>
    );
  }

  return (
    <form
      className="space-y-4"
      aria-label="Réglages du serveur"
      onSubmit={(event) => {
        event.preventDefault();
        if (count === 0 || invalid || starting) return;
        update.mutate(request, {
          onSuccess: () => {
            setDraft(EMPTY_DRAFT);
            setSaved(true);
          },
        });
      }}
    >
      {!properties.generated && (
        <Notice>
          Démarrez le serveur une fois : Minecraft écrira alors tous ses réglages, qui apparaîtront ici. Vous pouvez déjà
          ajouter des réglages dans « Autres ».
        </Notice>
      )}
      {starting ? (
        <Notice tone="warning">Le serveur démarre et réécrit ses réglages : attendez qu'il soit prêt pour enregistrer.</Notice>
      ) : (
        server.status !== "stopped" && (
          <Notice tone="warning">
            Le serveur est en marche : les changements seront pris en compte à son prochain démarrage.
          </Notice>
        )
      )}
      <div className="flex flex-wrap gap-1" role="group" aria-label="Catégories">
        {tabs.map((name) => (
          <Button
            key={name}
            type="button"
            size="sm"
            variant={name === tab ? "secondary" : "ghost"}
            aria-pressed={name === tab}
            onClick={() => {
              setTab(name);
            }}
          >
            {name === "other" || name === "managed" ? TAB_LABELS[name] : CATEGORY_LABELS[name]}
          </Button>
        ))}
      </div>
      {panel}
      <div className="flex flex-wrap items-center justify-end gap-3 border-t pt-4">
        {update.error ? (
          <p className="mr-auto text-sm text-destructive" role="alert">
            {errorMessage(update.error)}
          </p>
        ) : saved ? (
          <p className="mr-auto flex items-center gap-2 text-sm text-muted-foreground" role="status">
            <CheckCircle2 className="size-4 text-primary" aria-hidden />
            {server.status === "stopped"
              ? "Réglages enregistrés."
              : "Réglages enregistrés : redémarrez le serveur pour les appliquer."}
          </p>
        ) : (
          <p className="mr-auto text-sm text-muted-foreground tabular-nums">
            {count === 0 ? "Aucun changement." : `${String(count)} changement${count > 1 ? "s" : ""} à enregistrer.`}
            {invalid && <span className="text-destructive"> Une valeur est invalide.</span>}
          </p>
        )}
        <Button
          type="button"
          variant="ghost"
          disabled={count === 0 || disabled}
          onClick={() => {
            edit(() => EMPTY_DRAFT);
          }}
        >
          Annuler les changements
        </Button>
        <Button type="submit" disabled={count === 0 || invalid || starting || disabled}>
          Enregistrer
        </Button>
      </div>
    </form>
  );
}

/** The server's configuration, what MineControl does for it by itself, then its server.properties. */
export function ServerSettings({ server }: { server: ServerItem }) {
  return (
    <div className="min-w-0 space-y-4">
      <ServerRecommendations server={server} />
      <ServerIconCard server={server} />
      <ServerConfiguration server={server} />
      <ReliabilitySettings server={server} />
      <PropertiesCard server={server} />
    </div>
  );
}

/** The server's server.properties as a form. */
function PropertiesCard({ server }: { server: ServerItem }) {
  const properties = useServerProperties(server.id);
  let content: ReactNode;
  if (server.install_state !== "installed") {
    content = <p className="text-sm text-muted-foreground">Les réglages seront disponibles une fois le serveur installé.</p>;
  } else if (properties.isPending) {
    content = (
      <div className="space-y-3" aria-busy="true" aria-label="Chargement">
        <Skeleton className="h-9 w-80" />
        <Skeleton className="h-40 w-full" />
      </div>
    );
  } else if (!properties.data) {
    content = (
      <ErrorState
        title="Impossible de lire les réglages"
        error={properties.error}
        onRetry={() => void properties.refetch()}
      />
    );
  } else {
    content = <SettingsForm server={server} properties={properties.data} />;
  }
  return (
    <Card className="min-w-0">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <SlidersHorizontal className="size-4 text-primary" aria-hidden />
          Réglages
        </CardTitle>
        <CardDescription>Le fichier server.properties du serveur, réglage par réglage.</CardDescription>
      </CardHeader>
      <CardContent>{content}</CardContent>
    </Card>
  );
}
