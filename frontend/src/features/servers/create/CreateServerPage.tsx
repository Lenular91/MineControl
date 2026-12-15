import { ArrowLeft, ArrowRight, Plus, Server } from "lucide-react";
import { useState } from "react";
import { Link, useLocation } from "react-router";

import {
  useCatalog,
  useCatalogVersion,
  useCreateServer,
  usePerformanceAvailability,
  useServers,
  useSystem,
  type Catalog,
  type ServerItem,
} from "@/api/queries";
import { PageHeader } from "@/components/layout/PageHeader";
import { EmptyState } from "@/components/states/EmptyState";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { ConfirmStep } from "@/features/servers/create/ConfirmStep";
import { InstallStep } from "@/features/servers/create/InstallStep";
import { CreateModeSwitch, Stepper } from "@/features/servers/create/Stepper";
import { SettingsStep } from "@/features/servers/create/SettingsStep";
import { IconPicker } from "@/features/servers/identity/IconPicker";
import { PendingIcon } from "@/features/servers/identity/ServerIconCard";
import { useObjectUrl } from "@/features/servers/identity/useObjectUrl";
import { VersionStep } from "@/features/servers/create/VersionStep";
import {
  canOptimize,
  initialForm,
  javaFor,
  javaNeededToInstall,
  newestPaperRelease,
  toRequest,
  unavailableReason,
  validateSettings,
  type Context,
  type ServerForm,
  type SettingsField,
} from "@/features/servers/create/form";

const STEPS = ["Version", "Réglages", "Confirmation", "Installation"] as const;
type Step = 0 | 1 | 2;
const ALL_FIELDS: readonly SettingsField[] = [
  "name",
  "memoryMinMb",
  "memoryMaxMb",
  "port",
  "maxPlayers",
  "expectedPlayers",
  "motd",
];

interface WizardProps {
  catalog: Catalog;
  context: Context;
  fallenKingdom: boolean;
}

function Wizard({ catalog, context, fallenKingdom }: WizardProps) {
  const [step, setStep] = useState<Step>(0);
  const [form, setForm] = useState<ServerForm>(() => {
    const latest = catalog.latest_release ?? catalog.versions[0]?.id ?? "";
    // Fallen Kingdom runs on Paper: start from a version Paper publishes.
    const version = fallenKingdom ? (newestPaperRelease(catalog) ?? latest) : latest;
    return initialForm(version, context, fallenKingdom);
  });
  const [shown, setShown] = useState<ReadonlySet<SettingsField>>(new Set());
  const [icon, setIcon] = useState<Blob | null>(null);
  const iconUrl = useObjectUrl(icon);
  const create = useCreateServer();
  const detail = useCatalogVersion(form.minecraftVersion);
  const performance = usePerformanceAvailability(form.software, form.minecraftVersion);

  const errors = validateSettings(form, context);
  const settingsValid = Object.keys(errors).length === 0;
  const java = detail.data ? javaFor(detail.data, form.software) : null;
  const versionReady =
    detail.data !== undefined &&
    unavailableReason(detail.data, form.software) === null &&
    java?.recommended != null &&
    (!javaNeededToInstall(form.software) || java.runtime_id !== null);

  const change = (changes: Partial<ServerForm>) => {
    setForm((current) => ({ ...current, ...changes }));
    if (create.isError) create.reset();
  };

  const created: ServerItem | undefined = create.data;
  if (created) {
    return (
      <Card>
        <CardHeader className="space-y-4">
          <Stepper steps={STEPS} current={3} />
          <CardTitle className="sr-only">Installation</CardTitle>
        </CardHeader>
        <CardContent>
          <InstallStep server={created} />
          {icon && <PendingIcon server={created} picture={icon} />}
        </CardContent>
      </Card>
    );
  }

  const next = () => {
    if (step === 0 && versionReady) setStep(1);
    else if (step === 1) {
      if (settingsValid) setStep(2);
      else setShown(new Set(ALL_FIELDS));
    } else if (step === 2 && settingsValid && versionReady) create.mutate(toRequest(form, canOptimize(form.software, performance.data)));
  };

  return (
    <Card>
      <CardHeader className="space-y-4">
        <Stepper steps={STEPS} current={step} />
        <CardTitle className="sr-only">{STEPS[step]}</CardTitle>
      </CardHeader>
      <CardContent>
        <form
          noValidate
          onSubmit={(event) => {
            event.preventDefault();
            next();
          }}
          className="space-y-6"
        >
          {step === 0 && <VersionStep catalog={catalog} form={form} onChange={change} />}
          {step === 1 && (
            <SettingsStep
              form={form}
              errors={errors}
              shown={shown}
              systemMemoryMb={context.systemMemoryMb}
              iconUrl={iconUrl}
              onChange={change}
              onBlur={(field) => {
                setShown((current) => new Set(current).add(field));
              }}
            />
          )}
          <div hidden={step !== 1} className="space-y-2">
            <p className="text-sm font-medium">Icône du serveur</p>
            <p className="text-xs text-muted-foreground">
              Facultative : affichée à côté du nom dans la liste Multijoueur. Vous pourrez la changer plus tard.
            </p>
            <IconPicker onChange={setIcon} />
          </div>
          {step === 2 && <ConfirmStep form={form} onChange={change} />}

          {create.isError && <ErrorState title="Création impossible" error={create.error} />}

          <div className="flex flex-wrap justify-between gap-2 border-t pt-4">
            {step === 0 ? (
              <Button asChild variant="ghost">
                <Link to="/servers">Annuler</Link>
              </Button>
            ) : (
              <Button
                type="button"
                variant="ghost"
                disabled={create.isPending}
                onClick={() => {
                  setStep((step - 1) as Step);
                }}
              >
                <ArrowLeft />
                Retour
              </Button>
            )}
            {step < 2 ? (
              <Button type="submit" disabled={step === 0 && !versionReady}>
                Suivant
                <ArrowRight />
              </Button>
            ) : (
              <Button type="submit" disabled={create.isPending}>
                <Plus />
                {create.isPending ? "Création…" : "Créer le serveur"}
              </Button>
            )}
          </div>
        </form>
      </CardContent>
    </Card>
  );
}

function WizardLoader({ fallenKingdom }: { fallenKingdom: boolean }) {
  const location = useLocation();
  const catalog = useCatalog();
  const servers = useServers();
  const system = useSystem();

  if (catalog.isPending || servers.isPending || system.isPending) {
    return <Skeleton className="h-96" aria-busy="true" aria-label="Chargement" />;
  }
  const failed = !catalog.data
    ? { title: "Impossible de charger les versions de Minecraft", query: catalog }
    : !servers.data
      ? { title: "Impossible de charger les serveurs", query: servers }
      : !system.data
        ? { title: "Impossible de lire la mémoire de la machine", query: system }
        : null;
  if (failed || !catalog.data || !servers.data || !system.data) {
    return (
      <ErrorState
        title={failed?.title ?? "Chargement impossible"}
        error={failed?.query.error}
        onRetry={() => void failed?.query.refetch()}
      />
    );
  }
  if (catalog.data.versions.length === 0) {
    return (
      <EmptyState icon={Server} title="Aucune version disponible">
        Le catalogue des versions de Minecraft est vide.
      </EmptyState>
    );
  }
  return (
    <Wizard
      // a new visit (e.g. "create another server") starts from scratch
      key={location.key}
      catalog={catalog.data}
      fallenKingdom={fallenKingdom}
      context={{
        systemMemoryMb: Math.floor(system.data.memory.total_bytes / 2 ** 20),
        servers: servers.data.items,
      }}
    />
  );
}

export function CreateServerPage({ fallenKingdom = false }: { fallenKingdom?: boolean }) {
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <PageHeader
        title={fallenKingdom ? "Nouveau Fallen Kingdom" : "Nouveau serveur"}
        description={
          fallenKingdom
            ? "Un serveur Paper avec le plugin FallenKingdom : vous en êtes le maître du jeu."
            : "MineControl télécharge le serveur depuis sa source officielle et vérifie son empreinte."
        }
        back={{ to: "/servers", label: "Serveurs" }}
      />
      <CreateModeSwitch />
      <WizardLoader fallenKingdom={fallenKingdom} />
    </div>
  );
}
