import { ArrowLeft, ArrowRight, Check, Plus, Server } from "lucide-react";
import { useState } from "react";
import { Link, useLocation } from "react-router";

import {
  useCatalog,
  useCatalogVersion,
  useCreateServer,
  useServers,
  useSystem,
  type Catalog,
  type ServerItem,
} from "@/api/queries";
import { EmptyState } from "@/components/states/EmptyState";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { ConfirmStep } from "@/features/servers/create/ConfirmStep";
import { InstallStep } from "@/features/servers/create/InstallStep";
import { SettingsStep } from "@/features/servers/create/SettingsStep";
import { VersionStep } from "@/features/servers/create/VersionStep";
import {
  initialForm,
  javaFor,
  toRequest,
  unavailableReason,
  validateSettings,
  type Context,
  type ServerForm,
  type SettingsField,
} from "@/features/servers/create/form";
import { cn } from "@/lib/utils";

const STEPS = ["Version", "Réglages", "Confirmation", "Installation"] as const;
type Step = 0 | 1 | 2;
const ALL_FIELDS: readonly SettingsField[] = ["name", "memoryMinMb", "memoryMaxMb", "port", "maxPlayers", "motd"];

function Stepper({ current }: { current: number }) {
  return (
    <ol className="flex flex-wrap gap-x-6 gap-y-2 text-sm" aria-label="Étapes">
      {STEPS.map((label, index) => (
        <li
          key={label}
          aria-current={index === current ? "step" : undefined}
          className={cn(
            "flex items-center gap-2",
            index === current ? "font-medium text-foreground" : "text-muted-foreground",
          )}
        >
          <span
            className={cn(
              "flex size-6 items-center justify-center rounded-full border text-xs tabular-nums",
              index < current && "border-primary bg-primary text-primary-foreground",
              index === current && "border-primary text-primary shadow-[0_0_8px] shadow-primary/40",
            )}
            aria-hidden
          >
            {index < current ? <Check className="size-3.5" /> : index + 1}
          </span>
          {label}
        </li>
      ))}
    </ol>
  );
}

interface WizardProps {
  catalog: Catalog;
  context: Context;
}

function Wizard({ catalog, context }: WizardProps) {
  const [step, setStep] = useState<Step>(0);
  const [form, setForm] = useState<ServerForm>(() =>
    initialForm(catalog.latest_release ?? catalog.versions[0]?.id ?? "", context),
  );
  const [shown, setShown] = useState<ReadonlySet<SettingsField>>(new Set());
  const create = useCreateServer();
  const detail = useCatalogVersion(form.minecraftVersion);

  const errors = validateSettings(form, context);
  const settingsValid = Object.keys(errors).length === 0;
  const versionReady =
    detail.data !== undefined &&
    unavailableReason(detail.data, form.software) === null &&
    javaFor(detail.data, form.software)?.recommended != null;

  const change = (changes: Partial<ServerForm>) => {
    setForm((current) => ({ ...current, ...changes }));
    if (create.isError) create.reset();
  };

  const created: ServerItem | undefined = create.data;
  if (created) {
    return (
      <Card>
        <CardHeader className="space-y-4">
          <Stepper current={3} />
          <CardTitle className="sr-only">Installation</CardTitle>
        </CardHeader>
        <CardContent>
          <InstallStep server={created} />
        </CardContent>
      </Card>
    );
  }

  const next = () => {
    if (step === 0 && versionReady) setStep(1);
    else if (step === 1) {
      if (settingsValid) setStep(2);
      else setShown(new Set(ALL_FIELDS));
    } else if (step === 2 && settingsValid && versionReady) create.mutate(toRequest(form));
  };

  return (
    <Card>
      <CardHeader className="space-y-4">
        <Stepper current={step} />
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
              onChange={change}
              onBlur={(field) => {
                setShown((current) => new Set(current).add(field));
              }}
            />
          )}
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

function WizardLoader() {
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
      context={{
        systemMemoryMb: Math.floor(system.data.memory.total_bytes / 2 ** 20),
        servers: servers.data.items,
      }}
    />
  );
}

export function CreateServerPage() {
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <Button asChild variant="ghost" size="sm" className="-ml-2 mb-2">
          <Link to="/servers">
            <ArrowLeft />
            Serveurs
          </Link>
        </Button>
        <h1 className="text-2xl font-semibold tracking-tight">Nouveau serveur</h1>
        <p className="text-sm text-muted-foreground">
          MineControl télécharge le serveur depuis sa source officielle et vérifie son empreinte.
        </p>
      </div>
      <WizardLoader />
    </div>
  );
}
