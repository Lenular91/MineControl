import {
  Activity, ChartNoAxesCombined, Check, Clock3, EyeOff, FolderClosed, Image, LayoutDashboard, List,
  Monitor, Palette, RotateCcw, Rows3, Server, Shield, SquareTerminal, Type, WrapText,
} from "lucide-react";
import { Tabs } from "radix-ui";
import { useState } from "react";
import { useSearchParams } from "react-router";

import { ConfirmDialog } from "@/components/feedback/ConfirmDialog";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/button";
import { DashboardBanner } from "@/features/dashboard/DashboardBanner";
import { clearLibrary, useLibrary } from "@/features/servers/library/library";
import { cn } from "@/lib/utils";
import { Appearance } from "./Appearance";
import { Choice, Panel, Toggle } from "./Controls";
import { defaults, updatePreferences, usePreferences } from "./preferences";

function DashboardSettings() {
  const { prefs: p } = usePreferences();
  return (
    <>
      <DashboardBanner preview />
      <Panel title="Disposition">
        <Toggle icon={Image} title="Bannière illustrée" detail="Afficher les illustrations sur l’accueil, les cartes de la bibliothèque et les fiches des serveurs."
          checked={p.banner} onChange={(banner) => { updatePreferences({ banner }); }} />
        <Choice icon={List} title="Afficher en premier" value={p.first}
          options={[["servers", "Serveurs"], ["system", "Machine"]]}
          onChange={(first) => { updatePreferences({ first }); }} />
      </Panel>
      <Panel title="Blocs visibles">
        <Toggle icon={Clock3} title="Événements récents" checked={p.events}
          onChange={(events) => { updatePreferences({ events }); }} />
        <Toggle icon={Activity} title="Ressources et état du backend" checked={p.resources}
          onChange={(resources) => { updatePreferences({ resources }); }} />
        <Toggle icon={ChartNoAxesCombined} title="Graphique du processeur et de la mémoire" checked={p.chart}
          onChange={(chart) => { updatePreferences({ chart }); }} />
        <Toggle icon={Monitor} title="Machine hôte" checked={p.host}
          onChange={(host) => { updatePreferences({ host }); }} />
        <p className="flex items-center gap-3 py-4 text-xs text-muted-foreground">
          <Server className="size-4 shrink-0" aria-hidden />
          Les serveurs et les alertes de récupération restent visibles.
        </p>
      </Panel>
    </>
  );
}

function ConsoleSettings() {
  const { prefs: p } = usePreferences();
  return (
    <Panel title="Console des serveurs">
      <Choice icon={Type} title="Taille du texte" value={p.logSize}
        options={[[12, "12 px"], [13, "13 px"], [14, "14 px"], [16, "16 px"]]}
        onChange={(logSize) => { updatePreferences({ logSize }); }} />
      <Choice icon={Rows3} title="Interligne" value={p.logSpacing}
        options={[["tight", "Serré"], ["normal", "Normal"], ["loose", "Aéré"]]}
        onChange={(logSpacing) => { updatePreferences({ logSpacing }); }} />
      <Toggle icon={WrapText} title="Retour à la ligne automatique" detail="Désactivez cette option pour faire défiler les lignes longues horizontalement."
        checked={p.wrap} onChange={(wrap) => { updatePreferences({ wrap }); }} />
      <div className="space-y-3 py-5">
        <h3 className="text-sm font-medium">Aperçu avec des lignes d’exemple</h3>
        <div tabIndex={0} className="mc-log overflow-auto rounded-lg border bg-console p-4 font-mono">
          <p className="text-foreground/90">[18:21:02] [Server thread/INFO] Preparing spawn area for the overworld</p>
          <p className="text-warning">[18:21:03] [Server thread/WARN] Can't keep up! Is the server overloaded?</p>
          <p className="text-primary">&gt; save-all</p>
          <p>[18:21:07] [Server thread/INFO] Saved the game</p>
        </div>
      </div>
    </Panel>
  );
}

function LibrarySettings() {
  const { prefs: { rememberVisits } } = usePreferences();
  const library = useLibrary();
  const [confirm, setConfirm] = useState(false);
  const [failed, setFailed] = useState(false);
  return (
    <Panel title="Bibliothèque locale">
      <Toggle icon={Clock3} title="Mémoriser les serveurs consultés"
        detail="Retrouver la dernière fiche ouverte sur l’accueil. Désactiver cette option masque les dates et suspend leur mise à jour."
        checked={rememberVisits} onChange={(rememberVisits) => { updatePreferences({ rememberVisits }); }} />
      <div className="flex flex-wrap items-center justify-between gap-3 py-4">
        <p className="min-w-0 flex-[1_1_18rem] text-sm text-muted-foreground">
          Effacer les favoris, les catégories, les couvertures et les dates de consultation de ce navigateur.
        </p>
        <Button size="sm" variant="outline" className="h-auto min-h-8 whitespace-normal" disabled={!library.size}
          onClick={() => { setConfirm(true); }}>
          Effacer mes choix
        </Button>
        {failed && <p role="alert" className="text-sm text-destructive">Ce navigateur n’a pas pu effacer tous vos choix.</p>}
      </div>
      {confirm && (
        <ConfirmDialog title="Effacer les choix de la bibliothèque ?" confirmLabel="Effacer" pending={false}
          onCancel={() => { setConfirm(false); }}
          onConfirm={() => { setFailed(!clearLibrary()); setConfirm(false); }}>
          Ce navigateur oubliera les favoris, catégories, couvertures et dates de consultation. Vos serveurs et vos mondes resteront intacts.
        </ConfirmDialog>
      )}
    </Panel>
  );
}

function Privacy() {
  const { prefs } = usePreferences();
  return (
    <>
      <Panel title="Partage d’écran">
        <Toggle icon={EyeOff} title="Masquer l’adresse publique"
          detail="Dans « Jouer avec des amis », l’adresse reste copiable sans apparaître à l’écran."
          checked={prefs.hideAddress} onChange={(hideAddress) => { updatePreferences({ hideAddress }); }} />
        <Toggle icon={FolderClosed} title="Masquer le chemin de stockage"
          detail="Retirer le chemin du disque de la carte Stockage du tableau de bord."
          checked={prefs.hidePath} onChange={(hidePath) => { updatePreferences({ hidePath }); }} />
        <p className="py-4 text-sm text-muted-foreground">
          Ces options modifient uniquement l’affichage des deux cartes. La console, les journaux et les fichiers peuvent toujours contenir des informations personnelles.
        </p>
      </Panel>
      <LibrarySettings />
    </>
  );
}

const sections = [
  { id: "appearance", name: "Apparence", icon: Palette, panel: Appearance },
  { id: "dashboard", name: "Tableau de bord", icon: LayoutDashboard, panel: DashboardSettings },
  { id: "console", name: "Console", icon: SquareTerminal, panel: ConsoleSettings },
  { id: "privacy", name: "Confidentialité", icon: Shield, panel: Privacy },
];

export function PreferencesPage() {
  const { saved } = usePreferences();
  const [reset, setReset] = useState(false);
  const [search, setSearch] = useSearchParams();
  const section = sections.find(({ id }) => id === search.get("section"))?.id ?? "appearance";

  return (
    <div className="@container/settings mx-auto max-w-6xl space-y-6">
      <PageHeader title="Paramètres"
        description={
          <span role="status" className={cn("flex items-center gap-1.5", !saved && "text-warning")}>
            {saved && <Check className="size-4 text-success" aria-hidden />}
            {saved ? "Enregistrement automatique dans ce navigateur" : "Stockage indisponible. Vos changements sont temporaires."}
          </span>
        }
        actions={<Button type="button" variant="outline" size="sm" onClick={() => { setReset(true); }}>
          <RotateCcw /> Réinitialiser
        </Button>}
      />
      <Tabs.Root value={section} onValueChange={(id) => {
        setSearch(id === "appearance" ? {} : { section: id }, { replace: true, preventScrollReset: true });
      }}>
        <Tabs.List aria-label="Paramètres" className="mb-5 grid grid-cols-2 gap-x-3 border-b @lg/settings:flex @lg/settings:flex-wrap @lg/settings:gap-x-6">
          {sections.map(({ id, name, icon: Icon }) => (
            <Tabs.Trigger key={id} value={id}
              className="flex cursor-pointer items-center justify-center gap-2 border-b-2 border-transparent py-3 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground data-[state=active]:border-primary data-[state=active]:text-primary @lg/settings:text-sm">
              <Icon className="size-4 shrink-0" aria-hidden />{name}
            </Tabs.Trigger>
          ))}
        </Tabs.List>
        {sections.map(({ id, panel: Section }) => (
          <Tabs.Content key={id} value={id} className="space-y-5"><Section /></Tabs.Content>
        ))}
      </Tabs.Root>
      {reset && (
        <ConfirmDialog title="Réinitialiser les paramètres de l’application ?" confirmLabel="Réinitialiser" pending={false}
          onCancel={() => { setReset(false); }}
          onConfirm={() => { updatePreferences(defaults); setReset(false); }}>
          Les quatre onglets retrouveront leurs valeurs par défaut dans ce navigateur, y compris l’affichage de l’adresse publique et du chemin de stockage. Vos serveurs et les choix propres à chaque fiche resteront inchangés.
        </ConfirmDialog>
      )}
    </div>
  );
}
