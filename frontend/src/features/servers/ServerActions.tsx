import {
  ExternalLink,
  FileArchive,
  FileCheck,
  OctagonX,
  Play,
  RefreshCw,
  RotateCcw,
  Square,
  TerminalSquare,
  Trash2,
  TriangleAlert,
} from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import {
  useAcceptEula,
  useDeleteServer,
  useForceStopServer,
  useReinstallServer,
  useServerAction,
  type ServerItem,
} from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { notify } from "@/lib/notify";
import { Button } from "@/components/ui/button";
import { ConfirmByName } from "@/features/servers/ConfirmByName";
import { EULA_URL } from "@/features/servers/create/form";
import { forgetServer } from "./library/library";
import { MoreActions } from "./library/MoreActions";
import { ExportDialog } from "@/features/servers/transfer/ExportDialog";

type Panel = "force" | "delete" | "eula" | "export" | null;

function EulaPanel({ server, onClose }: { server: ServerItem; onClose: () => void }) {
  const accept = useAcceptEula();
  const [checked, setChecked] = useState(false);
  return (
    <form
      role="group"
      aria-label="Accepter l'EULA"
      className="space-y-3 rounded-md border p-3"
      onSubmit={(event) => {
        event.preventDefault();
        if (checked) accept.mutate(server.id, { onSuccess: onClose });
      }}
    >
      <label className="flex items-start gap-2 text-sm">
        <input
          type="checkbox"
          className="mt-1"
          checked={checked}
          onChange={(event) => {
            setChecked(event.target.checked);
          }}
        />
        <span>
          J'ai lu et j'accepte le{" "}
          <a
            href={EULA_URL}
            target="_blank"
            rel="noreferrer noopener"
            className="inline-flex items-center gap-1 text-primary underline-offset-4 hover:underline"
          >
            contrat de licence utilisateur final de Minecraft (EULA)
            <ExternalLink className="size-3" aria-hidden />
          </a>
          .
        </span>
      </label>
      <div className="flex flex-wrap justify-end gap-2">
        <Button type="button" variant="ghost" size="sm" disabled={accept.isPending} onClick={onClose}>
          Annuler
        </Button>
        <Button type="submit" size="sm" className="h-auto min-h-8 whitespace-normal" disabled={!checked || accept.isPending}>
          Enregistrer l'acceptation
        </Button>
      </div>
      {accept.isError && <ErrorState title="Acceptation impossible" error={accept.error} />}
    </form>
  );
}

/** What can be done with a server now, from its real state. */
export function ServerActions({ server, toolbar = false }: { server: ServerItem; toolbar?: boolean }) {
  const [panel, setPanel] = useState<Panel>(null);
  const action = useServerAction();
  const force = useForceStopServer();
  const remove = useDeleteServer();
  const reinstall = useReinstallServer();
  const busy = action.isPending || force.isPending || remove.isPending || reinstall.isPending;
  const process = server.process;
  const installed = server.install_state === "installed";
  const canExport = server.status === "running" || (server.status === "stopped" && installed);
  const canDelete = server.status === "stopped" && server.install_state !== "installing";
  const eulaMissing = server.eula_accepted_at === null;

  const run = (name: "start" | "stop" | "restart") => {
    force.reset();
    action.mutate({ serverId: server.id, action: name });
  };
  const close = () => {
    setPanel(null);
    force.reset();
    remove.reset();
  };

  const exportButton = (
    <Button key="export" title="Exporter" size="sm" variant="outline" disabled={busy} onClick={() => { setPanel("export"); }}>
      <FileArchive />
      <span className="sr-only @min-[24rem]/server:not-sr-only">Exporter</span>
    </Button>
  );
  const buttons: React.ReactNode[] = [];
  switch (server.status) {
    case "stopped":
      if (installed) {
        buttons.push(
          <Button key="start" size="sm" disabled={busy || eulaMissing} onClick={() => { run("start"); }}>
            <Play />
            Démarrer
          </Button>,
        );
      } else if (server.install_state !== "installing") {
        buttons.push(
          <Button key="install" size="sm" variant="secondary" disabled={busy} onClick={() => { reinstall.mutate(server.id); }}>
            <RotateCcw />
            Réinstaller
          </Button>,
        );
      }
      if (eulaMissing) {
        buttons.push(
          <Button key="eula" size="sm" variant="outline" disabled={busy} onClick={() => { setPanel("eula"); }}>
            <FileCheck />
            Accepter l'EULA
          </Button>,
        );
      }
      break;
    case "running":
      buttons.push(
        <Button key="stop" title="Arrêter" size="sm" variant="secondary" disabled={busy} onClick={() => { run("stop"); }}>
          <Square />
          <span className={toolbar ? undefined : "sr-only @min-[17rem]/tile:not-sr-only"}>Arrêter</span>
        </Button>,
        <Button key="restart" title="Redémarrer" size="sm" variant="outline" disabled={busy} onClick={() => { run("restart"); }}>
          <RefreshCw />
          <span className={toolbar ? undefined : "sr-only @min-[26rem]/tile:not-sr-only"}>Redémarrer</span>
        </Button>,
      );
      break;
    case "starting":
      if (process) {
        buttons.push(
          <Button key="stop" size="sm" variant="secondary" disabled={busy} onClick={() => { run("stop"); }}>
            <Square />
            Arrêter
          </Button>,
        );
      }
      break;
    case "orphaned":
      if (process?.graceful_stop_available && process.stop_requested_at === null) {
        buttons.push(
          <Button key="stop" size="sm" variant="secondary" disabled={busy} onClick={() => { run("stop"); }}>
            <Square />
            Arrêter
          </Button>,
        );
      }
      break;
    case "stopping":
      break;
  }
  if (process?.can_force_stop && server.status !== "stopped") {
    buttons.push(
      <Button key="force" size="sm" variant="destructive" disabled={busy} onClick={() => { setPanel("force"); }}>
        <OctagonX />
        Forcer l'arrêt
      </Button>,
    );
  }

  if (toolbar) {
    if (canExport) buttons.push(exportButton);
    if (canDelete) {
      buttons.push(
        <Button
          key="delete"
          size="sm"
          variant="ghost"
          title="Supprimer le serveur"
          className="size-9 border bg-card px-0 text-muted-foreground hover:text-destructive"
          disabled={busy}
          onClick={() => { setPanel("delete"); }}
        >
          <Trash2 />
          <span className="sr-only">Supprimer</span>
        </Button>,
      );
    }
  } else {
    if (installed) {
      buttons.push(
        <Button asChild key="console" size="sm" variant="outline">
          <Link to={`/servers/${server.id}`} title="Console">
            <TerminalSquare /><span className="sr-only @min-[19rem]/tile:not-sr-only">Console</span>
          </Link>
        </Button>,
      );
    }
    if (canExport || canDelete) {
      buttons.push(<MoreActions key="more" canExport={canExport} canDelete={canDelete} busy={busy} onSelect={setPanel} />);
    }
  }

  return (
    <div className={toolbar
      ? "space-y-3 rounded-lg has-[>p,>form,>[role=group],>[role=alert]]:bg-card has-[>p,>form,>[role=group],>[role=alert]]:p-3"
      : "space-y-3"}>
      {server.status === "orphaned" && (
        <p className="flex items-start gap-2 text-sm text-warning">
          <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
          <span>
            Ce serveur tourne encore depuis un arrêt inattendu de MineControl.{" "}
            {process?.stop_requested_at
              ? "Arrêt demandé : il sauvegarde le monde avant de s'arrêter."
              : process?.graceful_stop_available
              ? "Arrêtez-le avant de le redémarrer."
              : "Sa version ne permet pas de l'arrêter normalement : seul un arrêt forcé est possible."}
          </span>
        </p>
      )}
      {server.status === "stopping" && !process?.can_force_stop && (
        <p className="text-sm text-muted-foreground">
          Arrêt en cours : le serveur sauvegarde le monde. L'arrêt forcé sera proposé s'il ne s'arrête pas.
        </p>
      )}
      {server.status === "stopped" && installed && eulaMissing && panel !== "eula" && (
        <p className="text-sm text-muted-foreground">Acceptez l'EULA de Minecraft pour pouvoir démarrer ce serveur.</p>
      )}

      {buttons.length > 0 && panel !== "eula" && (
        <div className={toolbar
          ? "flex flex-wrap gap-2 @min-[54rem]/server:justify-end [&>button]:min-h-9 [&>button[data-variant=outline]]:bg-card [&>button[data-variant=outline]]:hover:bg-accent"
          : "flex flex-wrap items-center gap-2 [&>button]:min-h-9 [&>a]:min-h-9 [&>button[aria-haspopup=menu]]:ml-auto @min-[53rem]/tile:[&>button[aria-haspopup=menu]]:ml-0"}>
          {buttons}
        </div>
      )}

      {panel === "eula" && <EulaPanel server={server} onClose={close} />}
      {panel === "export" && <ExportDialog serverId={server.id} onClose={close} />}
      {panel === "force" && (
        <ConfirmByName
          title="Confirmer l'arrêt forcé"
          name={server.name}
          confirmLabel="Forcer l'arrêt"
          pending={force.isPending}
          failure={force.isError ? { title: "Arrêt forcé impossible", error: force.error } : null}
          onCancel={close}
          onConfirm={(typed) => {
            force.mutate({ serverId: server.id, confirm: typed }, { onSuccess: close });
          }}
        >
          <p className="font-medium">Forcer l'arrêt de « {server.name} » ?</p>
          <p className="text-muted-foreground">
            Le processus est tué sans laisser le serveur sauvegarder : la progression depuis la dernière sauvegarde
            automatique peut être perdue.
          </p>
        </ConfirmByName>
      )}
      {panel === "delete" && (
        <ConfirmByName
          title="Confirmer la suppression"
          name={server.name}
          confirmLabel="Supprimer définitivement"
          pending={remove.isPending}
          failure={remove.isError ? { title: "Suppression impossible", error: remove.error } : null}
          onCancel={close}
          onConfirm={(typed) => {
            remove.mutate(
              { serverId: server.id, confirm: typed },
              {
                // Its page closes: say what was deleted.
                onSuccess: () => {
                  forgetServer(server.id);
                  notify({ title: `« ${server.name} » supprimé` });
                },
              },
            );
          }}
        >
          <p className="font-medium">Supprimer « {server.name} » ?</p>
          <p className="text-muted-foreground">
            Le serveur et tout son dossier sont supprimés, <strong>monde compris</strong>. C'est irréversible.
          </p>
        </ConfirmByName>
      )}

      {action.isError && <ErrorState title="Action impossible" error={action.error} />}
      {force.isError && <ErrorState title="Arrêt forcé impossible" error={force.error} />}
      {remove.isError && <ErrorState title="Suppression impossible" error={remove.error} />}
      {reinstall.isError && <ErrorState title="Réinstallation impossible" error={reinstall.error} />}
    </div>
  );
}
