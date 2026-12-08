import { ArrowRight, LoaderCircle, X } from "lucide-react";
import { Dialog } from "radix-ui";
import { useState } from "react";

import type { ModpackUpdatePlan, ServerItem } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Notice } from "@/components/states/Notice";
import { Button } from "@/components/ui/button";
import { javaNeededToInstall } from "@/features/servers/create/form";
import { formatBytes } from "@/lib/format";
import { SOFTWARE_LABELS } from "@/lib/labels";

type Change = ModpackUpdatePlan["changes"][number];
type Kept = ModpackUpdatePlan["kept"][number];

const CHANGE_GROUPS: { kind: Change["kind"]; label: string }[] = [
  { kind: "add", label: "Ajoutés" },
  { kind: "update", label: "Mis à jour" },
  { kind: "remove", label: "Retirés" },
];

const KEPT_REASONS: Record<Kept["reason"], string> = {
  modified: "modifié par vous : gardé tel quel",
  deleted: "supprimé par vous : pas remis",
  yours: "votre fichier : gardé",
};

/** A list of paths, cut after a few with the rest counted. */
function Paths({ label, paths }: { label: string; paths: string[] }) {
  const [all, setAll] = useState(false);
  const shown = all ? paths : paths.slice(0, 5);
  return (
    <div className="space-y-1">
      <p className="text-sm font-medium">
        {label} ({String(paths.length)})
      </p>
      <ul className="space-y-0.5 text-xs text-muted-foreground" aria-label={label}>
        {shown.map((path) => (
          <li key={path} className="truncate font-mono" title={path}>
            {path}
          </li>
        ))}
      </ul>
      {paths.length > shown.length && (
        <Button
          type="button"
          variant="link"
          size="sm"
          className="h-auto p-0 text-xs"
          onClick={() => {
            setAll(true);
          }}
        >
          Voir les {String(paths.length - shown.length)} autres
        </Button>
      )}
    </div>
  );
}

function PlanDetails({ plan, software }: { plan: ModpackUpdatePlan; software: ServerItem["software"] }) {
  const newLoader = plan.loader_to !== plan.loader_from;
  const groups = CHANGE_GROUPS.map((group) => ({
    ...group,
    paths: plan.changes.filter((change) => change.kind === group.kind).map((change) => change.path),
  })).filter((group) => group.paths.length > 0);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <span className="font-medium">{plan.version_from}</span>
        <ArrowRight className="size-4 text-muted-foreground" aria-label="vers" />
        <span className="font-medium">{plan.version_to}</span>
        {newLoader && (
          <span className="text-muted-foreground">
            · {SOFTWARE_LABELS[software]} {plan.loader_from} → {plan.loader_to}
          </span>
        )}
        {plan.download_bytes > 0 && (
          <span className="text-muted-foreground">· {formatBytes(plan.download_bytes)} à télécharger</span>
        )}
      </div>
      {newLoader && javaNeededToInstall(software) && (
        <p className="text-sm text-muted-foreground">
          L'installateur officiel de {SOFTWARE_LABELS[software]} sera relancé pour la version {plan.loader_to}, avant les
          fichiers du pack.
        </p>
      )}
      {groups.length === 0 ? (
        <p className="text-sm text-muted-foreground">Aucun fichier ne change.</p>
      ) : (
        groups.map((group) => <Paths key={group.kind} label={group.label} paths={group.paths} />)
      )}
      {plan.kept.length > 0 && (
        <div className="space-y-1">
          <p className="text-sm font-medium">Vos changements gardés ({String(plan.kept.length)})</p>
          <ul className="space-y-0.5 text-xs" aria-label="Vos changements gardés">
            {plan.kept.map((item) => (
              <li key={item.path} className="break-words">
                <span className="font-mono text-muted-foreground">{item.path}</span> — {KEPT_REASONS[item.reason]}
              </li>
            ))}
          </ul>
        </div>
      )}
      {plan.settings.length > 0 && (
        <p className="text-sm text-muted-foreground">
          Le pack fixe aussi dans server.properties : <span className="font-mono">{plan.settings.join(", ")}</span>.
        </p>
      )}
    </div>
  );
}

interface ModpackUpdateDialogProps {
  name: string;
  /** The server's loader: its new version comes with the update. */
  software: ServerItem["software"];
  plan: ModpackUpdatePlan | undefined;
  /** Why the plan could not be made, if it could not. */
  planError: unknown;
  starting: boolean;
  startError: unknown;
  onConfirm: () => void;
  onClose: () => void;
}

/** What the update would change, then the user's go-ahead (a backup is made first). */
export function ModpackUpdateDialog({
  name,
  software,
  plan,
  planError,
  starting,
  startError,
  onConfirm,
  onClose,
}: ModpackUpdateDialogProps) {
  const [returnTo] = useState(() => document.activeElement);
  let body;
  if (planError) {
    body = <ErrorState title="Cette mise à jour n'est pas possible" error={planError} />;
  } else if (!plan) {
    body = (
      <p className="flex items-center gap-2 text-sm text-muted-foreground" role="status">
        <LoaderCircle className="size-4 animate-spin" aria-hidden />
        Comparaison avec les fichiers du serveur…
      </p>
    );
  } else {
    body = (
      <>
        <PlanDetails plan={plan} software={software} />
        <Notice>
          Une sauvegarde du serveur est faite d'abord : vous pourrez y revenir depuis l'onglet Sauvegardes. Les joueurs
          devront prendre la nouvelle version du pack.
        </Notice>
        {startError !== null && <ErrorState title="La mise à jour n'a pas démarré" error={startError} />}
      </>
    );
  }
  return (
    <Dialog.Root
      open
      onOpenChange={(open) => {
        if (!open && !starting) onClose();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-black/60 backdrop-blur-[2px] data-[state=open]:motion-safe:animate-in data-[state=open]:motion-safe:fade-in-0" />
        <Dialog.Content
          onCloseAutoFocus={(event) => {
            event.preventDefault();
            if (returnTo instanceof HTMLElement && returnTo.isConnected) returnTo.focus();
          }}
          className="fixed top-1/2 left-1/2 z-50 flex max-h-[calc(100dvh-2rem)] w-[calc(100%-2rem)] max-w-xl -translate-x-1/2 -translate-y-1/2 flex-col gap-4 overflow-y-auto rounded-xl border bg-card p-5 text-card-foreground shadow-2xl outline-none data-[state=open]:motion-safe:animate-in data-[state=open]:motion-safe:zoom-in-95"
        >
          <div className="flex items-start gap-3">
            <div className="min-w-0 flex-1">
              <Dialog.Title className="truncate text-base font-semibold">Mettre à jour {name}</Dialog.Title>
              <Dialog.Description className="text-sm text-muted-foreground">
                Les fichiers que vous avez changés ne sont pas écrasés.
              </Dialog.Description>
            </div>
            <Dialog.Close asChild>
              <Button type="button" variant="ghost" size="icon" aria-label="Fermer" disabled={starting}>
                <X />
              </Button>
            </Dialog.Close>
          </div>
          {body}
          <div className="flex flex-wrap justify-end gap-2">
            <Button type="button" variant="outline" disabled={starting} onClick={onClose}>
              Annuler
            </Button>
            {plan && !planError && (
              <Button type="button" disabled={starting} onClick={onConfirm}>
                {starting && <LoaderCircle className="animate-spin" aria-hidden />}
                Sauvegarder puis mettre à jour
              </Button>
            )}
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
