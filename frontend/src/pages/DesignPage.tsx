import { Cpu, Inbox, Play, Plus, Trash2 } from "lucide-react";
import { useState, type ReactNode } from "react";

import { ApiError } from "@/api/client";
import type { ServerItem } from "@/api/queries";
import { Block } from "@/components/brand/Block";
import { ConfirmDialog } from "@/components/feedback/ConfirmDialog";
import { PageHeader } from "@/components/layout/PageHeader";
import { EmptyState } from "@/components/states/EmptyState";
import { ErrorState } from "@/components/states/ErrorState";
import { Notice } from "@/components/states/Notice";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, NativeSelect } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ResourceCard } from "@/features/dashboard/ResourceCard";
import { ServerBlock } from "@/features/servers/ServerBlock";
import { notify } from "@/lib/notify";
import { ServerStatusBadge } from "@/features/servers/ServerStatusBadge";

/** Theme colors, by role. Status colors never color a chart series. */
const COLORS: { name: string; className: string; role: string }[] = [
  { name: "background", className: "bg-background", role: "Fond de page" },
  { name: "card", className: "bg-card", role: "Cartes" },
  { name: "muted", className: "bg-muted", role: "Zones discrètes" },
  { name: "console", className: "bg-console", role: "Console, lignes de journal" },
  { name: "primary", className: "bg-primary", role: "Violet : texte, liens, focus" },
  { name: "primary-strong", className: "bg-primary-strong", role: "Violet plein sous un texte : boutons, badges" },
  { name: "accent", className: "bg-accent", role: "Survol, éléments actifs" },
  { name: "success", className: "bg-success", role: "État : réussi" },
  { name: "warning", className: "bg-warning", role: "État : attention" },
  { name: "destructive", className: "bg-destructive", role: "État : erreur, action destructrice" },
  { name: "chart-1", className: "bg-chart-1", role: "Série 1 des graphiques" },
  { name: "chart-2", className: "bg-chart-2", role: "Série 2 des graphiques" },
  { name: "block-vanilla", className: "bg-(--block-vanilla)", role: "Bloc d'un serveur Vanilla" },
  { name: "block-paper", className: "bg-(--block-paper)", role: "Bloc d'un serveur Paper" },
  { name: "block-fabric", className: "bg-(--block-fabric)", role: "Bloc d'un serveur Fabric" },
  { name: "block-neoforge", className: "bg-(--block-neoforge)", role: "Bloc d'un serveur NeoForge" },
  { name: "block-forge", className: "bg-(--block-forge)", role: "Bloc d'un serveur Forge" },
];

const BUTTON_VARIANTS = ["default", "secondary", "outline", "ghost", "destructive", "link"] as const;

const SAMPLE_SERVER: ServerItem = {
  id: "0".repeat(32),
  name: "Exemple",
  software: "paper",
  minecraft_version: "26.3",
  software_build: 1,
  loader_version: null,
  java_major: 25,
  memory_min_mb: 1024,
  memory_max_mb: 2048,
  port: 25565,
  max_players: 20,
  gamemode: "survival",
  difficulty: "normal",
  motd: "Exemple",
  jvm_profile: "optimized",
  install_state: "installed",
  eula_accepted_at: null,
  running: false,
  status: "stopped",
  process: null,
  reliability: { restart_on_crash: false, daily_restart_time: null, start_with_app: false },
  open_to_friends: false,
  crash_restart: null,
  crash_restart_abandoned: false,
  scheduled_restart_at: null,
  created_at: "2026-12-06T10:00:00Z",
  updated_at: "2026-12-06T10:00:00Z",
};

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="space-y-3" aria-labelledby={`design-${title}`}>
      <h2 id={`design-${title}`} className="text-lg font-semibold tracking-tight">
        {title}
      </h2>
      {children}
    </section>
  );
}

function ConfirmExample() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button
        variant="destructive"
        onClick={() => {
          setOpen(true);
        }}
      >
        <Trash2 />
        Supprimer…
      </Button>
      {open && (
        <ConfirmDialog
          title="Confirmer la suppression"
          confirmLabel="Supprimer"
          pending={false}
          onConfirm={() => {
            setOpen(false);
          }}
          onCancel={() => {
            setOpen(false);
          }}
        >
          <p>Supprimer « Exemple » ? C'est irréversible.</p>
        </ConfirmDialog>
      )}
    </>
  );
}

/** Every building block of the interface, in one place (development only). */
export function DesignPage() {
  return (
    <div className="space-y-10">
      <PageHeader
        title="Design system"
        description="Référence visuelle de MineControl : couleurs, typographie, composants et états. Visible en développement seulement."
        badge={<Badge variant="outline">dev</Badge>}
        back={{ to: "/", label: "Tableau de bord" }}
      />

      <Section title="Couleurs">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {COLORS.map((color) => (
            <div key={color.name} className="flex items-center gap-3 rounded-lg border p-3">
              <span className={`size-10 shrink-0 rounded-md border ${color.className}`} aria-hidden />
              <span className="min-w-0">
                <span className="block font-mono text-sm">{color.name}</span>
                <span className="block text-xs text-muted-foreground">{color.role}</span>
              </span>
            </div>
          ))}
        </div>
      </Section>

      <Section title="Typographie">
        <div className="space-y-2 rounded-lg border p-4">
          <p className="text-2xl font-bold tracking-tight md:text-3xl">Titre de page (h1) — text-3xl bold</p>
          <p className="text-lg font-semibold tracking-tight">Titre de section (h2) — text-lg semibold</p>
          <p className="font-medium">Titre de carte — font-medium</p>
          <p className="text-sm">Texte courant — text-sm</p>
          <p className="text-sm text-muted-foreground">Texte secondaire — text-sm muted</p>
          <p className="text-xs text-muted-foreground">Détail, horodatage — text-xs muted</p>
          <p className="font-mono text-xs">[10:00:00] [Server thread/INFO]: Done (2.207s)! — font-mono</p>
        </div>
      </Section>

      <Section title="Blocs">
        <div className="flex flex-wrap items-center gap-6 rounded-lg border p-4 text-sm">
          <span className="flex items-center gap-2">
            <Block color="--block-brand" /> Marque
          </span>
          <span className="flex items-center gap-2">
            <ServerBlock server={{ ...SAMPLE_SERVER, software: "vanilla" }} /> Vanilla
          </span>
          <span className="flex items-center gap-2">
            <ServerBlock server={SAMPLE_SERVER} /> Paper
          </span>
          <span className="flex items-center gap-2">
            <ServerBlock server={{ ...SAMPLE_SERVER, status: "running", running: true }} /> En marche (halo)
          </span>
        </div>
      </Section>

      <Section title="Boutons">
        <div className="flex flex-wrap items-center gap-2">
          {BUTTON_VARIANTS.map((variant) => (
            <Button key={variant} variant={variant}>
              {variant}
            </Button>
          ))}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button size="lg">
            <Play />
            Grand
          </Button>
          <Button>
            <Plus />
            Normal
          </Button>
          <Button size="sm">Petit</Button>
          <Button size="xs">Très petit</Button>
          <Button size="icon" variant="outline" aria-label="Supprimer">
            <Trash2 />
          </Button>
          <Button disabled>Désactivé</Button>
        </div>
      </Section>

      <Section title="Badges et états des serveurs">
        <div className="flex flex-wrap items-center gap-2">
          <Badge>default</Badge>
          <Badge variant="secondary">secondary</Badge>
          <Badge variant="outline">outline</Badge>
          <Badge variant="destructive">destructive</Badge>
          {(["stopped", "starting", "running", "stopping", "orphaned"] as const).map((status) => (
            <ServerStatusBadge key={status} server={{ ...SAMPLE_SERVER, status, running: status !== "stopped" }} />
          ))}
        </div>
      </Section>

      <Section title="Cartes et mesures">
        <div className="grid gap-4 md:grid-cols-3">
          <Card>
            <CardHeader>
              <CardTitle>Carte</CardTitle>
              <CardDescription>Une section d'une page.</CardDescription>
            </CardHeader>
            <CardContent className="text-sm">Contenu de la carte.</CardContent>
          </Card>
          <ResourceCard title="Processeur" icon={Cpu} value="42 %" percent={42} detail="Part de toute la machine." />
          <div className="space-y-3 rounded-xl border p-4">
            <Skeleton className="h-4 w-24" />
            <Skeleton className="h-8 w-28" />
            <Progress value={66} aria-label="Exemple de progression" />
          </div>
        </div>
      </Section>

      <Section title="Messages">
        <div className="space-y-3">
          <Notice>Information : une précision avant d'agir.</Notice>
          <Notice tone="success">Réussi : l'action est terminée.</Notice>
          <Notice tone="warning">Attention : ce qu'il faut savoir avant d'agir.</Notice>
          <Notice
            tone="danger"
            actions={
              <Button size="sm" variant="destructive">
                Remplacer
              </Button>
            }
          >
            Danger : une action irréversible attend une confirmation.
          </Notice>
          <ErrorState
            title="Erreur avec nouvel essai"
            error={new ApiError(503, "network_error", "Le backend MineControl est injoignable.")}
            onRetry={() => undefined}
          />
          <EmptyState icon={Inbox} title="État vide">
            Rien à afficher pour l'instant, et ce qu'on peut faire.
          </EmptyState>
        </div>
      </Section>

      <Section title="Notifications">
        <p className="text-sm text-muted-foreground">
          Seulement pour ce qui se termine en arrière-plan ou fait quitter la page. Les erreurs restent sur place.
        </p>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="outline"
            onClick={() => {
              notify({ title: "« Exemple » est prêt", description: "Les joueurs peuvent se connecter." });
            }}
          >
            Réussite
          </Button>
          <Button
            variant="outline"
            onClick={() => {
              notify({
                title: "« Exemple » s'est arrêté",
                description: "Arrêt non demandé : le diagnostic est sur la page du serveur.",
                tone: "warning",
              });
            }}
          >
            Attention
          </Button>
        </div>
      </Section>

      <Section title="Confirmations">
        <p className="text-sm text-muted-foreground">
          Toute action destructrice passe par une boîte de dialogue. Supprimer un serveur, un dossier, restaurer ou
          forcer un arrêt demande en plus de taper le nom.
        </p>
        <ConfirmExample />
      </Section>

      <Section title="Formulaires">
        <div className="grid max-w-2xl gap-4 sm:grid-cols-2">
          <div className="space-y-2">
            <Label htmlFor="design-input">Champ texte</Label>
            <Input id="design-input" placeholder="Ex. : Survie entre amis" />
          </div>
          <div className="space-y-2">
            <Label htmlFor="design-select">Liste</Label>
            <NativeSelect id="design-select" defaultValue="normal">
              <option value="easy">Facile</option>
              <option value="normal">Normale</option>
            </NativeSelect>
          </div>
          <div className="space-y-2">
            <Label htmlFor="design-invalid">Champ en erreur</Label>
            <Input id="design-invalid" aria-invalid defaultValue="99999" />
            <p className="text-xs text-destructive">Entre 1024 et 65535.</p>
          </div>
        </div>
      </Section>

      <Section title="Onglets">
        <Tabs defaultValue="un" className="gap-4">
          <TabsList aria-label="Exemple d'onglets">
            <TabsTrigger value="un">Premier</TabsTrigger>
            <TabsTrigger value="deux">Second</TabsTrigger>
          </TabsList>
          <TabsContent value="un" className="text-sm">
            Contenu du premier onglet.
          </TabsContent>
          <TabsContent value="deux" className="text-sm">
            Contenu du second onglet.
          </TabsContent>
        </Tabs>
      </Section>
    </div>
  );
}
