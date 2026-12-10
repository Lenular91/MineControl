import { ArrowLeft, ArrowRight, FileArchive, Plus, Search } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router";

import {
  discardModpack,
  useCatalogVersion,
  useCreateModpackServer,
  useServers,
  useSystem,
  type ModpackPreview,
  type ServerItem,
} from "@/api/queries";
import { PageHeader } from "@/components/layout/PageHeader";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ConfirmStep } from "@/features/servers/create/ConfirmStep";
import { InstallStep } from "@/features/servers/create/InstallStep";
import { ModpackCatalog } from "@/features/servers/create/modpack/ModpackCatalog";
import { ModpackImport } from "@/features/servers/create/modpack/ModpackImport";
import { ModpackSummary } from "@/features/servers/create/modpack/ModpackSummary";
import { SettingsStep } from "@/features/servers/create/SettingsStep";
import { IconPicker } from "@/features/servers/identity/IconPicker";
import { PendingIcon } from "@/features/servers/identity/ServerIconCard";
import { useObjectUrl } from "@/features/servers/identity/useObjectUrl";
import { toSection } from "@/lib/motd";
import { CreateModeSwitch, Stepper } from "@/features/servers/create/Stepper";
import {
  MEMORY_STEP_MB,
  MIN_MEMORY_MB,
  initialForm,
  validateSettings,
  type Context,
  type ServerForm,
  type SettingsField,
  javaNeededToInstall,
} from "@/features/servers/create/form";
import { SOFTWARE_LABELS } from "@/lib/labels";

const STEPS = ["Modpack", "Réglages", "Confirmation", "Installation"] as const;
type Step = 0 | 1 | 2;
const ALL_FIELDS: readonly SettingsField[] = ["name", "memoryMinMb", "memoryMaxMb", "port", "maxPlayers", "motd"];
const PACK_MEMORY_MB = 4096; // modpacks need more than a plain server

/** A modpack server's first settings: more memory than a plain server, when the machine has it. */
function packForm(preview: ModpackPreview, context: Context): ServerForm {
  const form = initialForm(preview.minecraft_version, context);
  const half = Math.floor(context.systemMemoryMb / 2 / MEMORY_STEP_MB) * MEMORY_STEP_MB;
  const max = Math.max(form.memoryMaxMb, Math.min(PACK_MEMORY_MB, half));
  return {
    ...form,
    software: preview.loader, // Fabric, NeoForge or Forge: the pack's
    fabricApi: false, // the pack brings its own
    memoryMinMb: Math.max(MIN_MEMORY_MB, Math.min(2048, max)),
    memoryMaxMb: max,
  };
}

function ChoosePack({ onChosen }: { onChosen: (preview: ModpackPreview) => void }) {
  return (
    <Tabs defaultValue="catalog" className="gap-4">
      <TabsList className="w-full sm:w-fit">
        <TabsTrigger value="catalog" className="flex-1">
          <Search aria-hidden />
          <span className="sm:hidden">Modrinth</span>
          <span className="hidden sm:inline">Rechercher sur Modrinth</span>
        </TabsTrigger>
        <TabsTrigger value="file" className="flex-1">
          <FileArchive aria-hidden />
          <span className="sm:hidden">Fichier .mrpack</span>
          <span className="hidden sm:inline">Importer un fichier</span>
        </TabsTrigger>
      </TabsList>
      <TabsContent value="catalog">
        <ModpackCatalog onChosen={onChosen} />
      </TabsContent>
      <TabsContent value="file">
        <ModpackImport onChosen={onChosen} />
      </TabsContent>
    </Tabs>
  );
}

function Wizard({ context }: { context: Context }) {
  const [step, setStep] = useState<Step>(0);
  const [preview, setPreview] = useState<ModpackPreview | null>(null);
  const [form, setForm] = useState<ServerForm | null>(null);
  const [shown, setShown] = useState<ReadonlySet<SettingsField>>(new Set());
  const [icon, setIcon] = useState<Blob | null>(null);
  const iconUrl = useObjectUrl(icon);
  const create = useCreateModpackServer();
  const detail = useCatalogVersion(preview?.minecraft_version ?? null);
  const consumed = useRef(false);

  // A received pack the user leaves (another pack, or this page) is forgotten by the backend.
  const uploadId = preview?.upload_id;
  useEffect(
    () => () => {
      if (uploadId && !consumed.current) discardModpack(uploadId);
    },
    [uploadId],
  );

  const errors = form ? validateSettings(form, context) : {};
  const settingsValid = Object.keys(errors).length === 0;
  // NeoForge's and Forge's installers run on the server's Java: it must be installed first.
  const java = detail.data?.java;
  const javaReady =
    java?.recommended != null && !(preview && javaNeededToInstall(preview.loader) && java.runtime_id === null);

  const choose = (chosen: ModpackPreview | null) => {
    setPreview(chosen);
    setForm(chosen ? packForm(chosen, context) : null);
    setShown(new Set());
    create.reset();
  };
  const change = (changes: Partial<ServerForm>) => {
    setForm((current) => (current ? { ...current, ...changes } : current));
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
        <CardContent className="space-y-4">
          <p className="text-sm text-muted-foreground">
            MineControl installe {SOFTWARE_LABELS[created.software]}, puis télécharge et vérifie chaque mod du
            modpack.
          </p>
          <InstallStep server={created} />
          {icon && <PendingIcon server={created} picture={icon} />}
        </CardContent>
      </Card>
    );
  }

  const next = () => {
    if (step === 0 && preview && javaReady) setStep(1);
    else if (step === 1) {
      if (settingsValid) setStep(2);
      else setShown(new Set(ALL_FIELDS));
    } else if (step === 2 && preview && form && settingsValid) {
      consumed.current = true;
      create.mutate(
        {
          upload_id: preview.upload_id,
          name: form.name.trim(),
          memory_min_mb: form.memoryMinMb,
          memory_max_mb: form.memoryMaxMb,
          port: form.port,
          max_players: form.maxPlayers,
          gamemode: form.gamemode,
          difficulty: form.difficulty,
          motd: toSection(form.motd),
          jvm_profile: form.jvmProfile,
          accept_eula: form.acceptEula,
        },
        {
          onError: () => {
            consumed.current = false; // still the user's to retry, or to leave
          },
        },
      );
    }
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
          {step === 0 &&
            (preview ? (
              <ModpackSummary
                preview={preview}
                onChange={() => {
                  choose(null);
                }}
              />
            ) : (
              <ChoosePack onChosen={choose} />
            ))}
          {step === 1 && form && (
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
          {step === 2 && form && preview && (
            <ConfirmStep
              form={form}
              onChange={change}
              modpack={{ name: preview.name, version: preview.version, loaderVersion: preview.loader_version }}
            />
          )}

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
              <Button type="submit" disabled={step === 0 && !(preview && javaReady)}>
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
  const servers = useServers();
  const system = useSystem();

  if (servers.isPending || system.isPending) {
    return <Skeleton className="h-96" aria-busy="true" aria-label="Chargement" />;
  }
  if (!servers.data || !system.data) {
    const failed = !servers.data ? servers : system;
    return (
      <ErrorState
        title={!servers.data ? "Impossible de charger les serveurs" : "Impossible de lire la mémoire de la machine"}
        error={failed.error}
        onRetry={() => void failed.refetch()}
      />
    );
  }
  return (
    <Wizard
      key={location.key}
      context={{
        systemMemoryMb: Math.floor(system.data.memory.total_bytes / 2 ** 20),
        servers: servers.data.items,
      }}
    />
  );
}

export function CreateModpackServerPage() {
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <PageHeader
        title="Nouveau serveur"
        description="Un serveur Fabric, NeoForge ou Forge fait d'un modpack Modrinth : chaque fichier est vérifié par son empreinte."
        back={{ to: "/servers", label: "Serveurs" }}
      />
      <CreateModeSwitch />
      <WizardLoader />
    </div>
  );
}
