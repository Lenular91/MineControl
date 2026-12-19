import { FileArchive, LoaderCircle } from "lucide-react";
import { Dialog } from "radix-ui";
import { useState } from "react";

import { useChangeWorld } from "@/api/queries/worlds";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { formatBytes } from "@/lib/format";

export type Operation =
  | { kind: "import" }
  | { kind: "duplicate"; source: string }
  | { kind: "select"; target: string; current: string };

interface Props {
  serverId: string;
  operation: Operation;
  names: string[];
  disabled: boolean;
  onClose: () => void;
  onDone: (message: string) => void;
}

function available(base: string, names: string[]) {
  const name = Array.from(base.trim()).slice(0, 72).join("").trim();
  let next = name;
  let index = 2;
  while (name && names.some((item) => item.toLowerCase() === next.toLowerCase())) {
    next = `${name} (${String(index++)})`;
  }
  return next;
}

const labels = {
  import: ["Importer une carte", "Importer", "Import impossible"],
  duplicate: ["Dupliquer le monde", "Créer la copie", "Copie impossible"],
  select: ["Changer de monde ?", "Utiliser ce monde", "Changement impossible"],
} as const;

export function WorldDialog({ serverId, operation, names, disabled, onClose, onDone }: Props) {
  const [trigger] = useState(() => document.activeElement);
  const [name, setName] = useState(() => {
    if (operation.kind === "select") return operation.target;
    if (operation.kind === "duplicate") return available(`${Array.from(operation.source).slice(0, 61).join("")} - Copie`, names);
    return "";
  });
  const [file, setFile] = useState<File>();
  const [sent, setSent] = useState(0);
  const action = useChangeWorld(serverId);
  const pending = action.isPending;
  const [title, submitLabel, failure] = labels[operation.kind];
  const target = name.trim();
  const taken = operation.kind !== "select" && names.some((item) => item.toLowerCase() === target.toLowerCase());
  const invalidFile = file !== undefined && (!/\.zip$/iu.test(file.name) || !file.size || file.size > 4 * 1024 ** 3);
  const blocked = pending || disabled || !target || taken || invalidFile || (operation.kind === "import" && !file);

  function submit() {
    if (blocked) return;
    if (operation.kind === "select") {
      action.mutate({ kind: "select", name: operation.target, current: operation.current }, {
        onSuccess: () => { onDone(`« ${operation.target} » sera chargé au prochain démarrage.`); },
      });
    } else if (operation.kind === "duplicate") {
      action.mutate({ kind: "duplicate", name: target, source: operation.source }, {
        onSuccess: () => { onDone(`Copie « ${target} » créée. Le monde sélectionné reste inchangé.`); },
      });
    } else if (file) {
      setSent(0);
      action.mutate({ kind: "import", file, name: target, progress: setSent }, {
        onSuccess: (result) => {
          const n = result?.ignored_files ?? 0;
          const skipped = n === 0 ? "" : ` ${String(n)} fichier${n === 1 ? " ignoré" : "s ignorés"}.`;
          onDone(`Carte « ${target} » importée. Le monde sélectionné reste inchangé.${skipped}`);
        },
      });
    }
  }

  return (
    <Dialog.Root open onOpenChange={(open) => { if (!open && !pending) onClose(); }}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-black/65 backdrop-blur-sm" />
        <Dialog.Content className="fixed top-1/2 left-1/2 z-50 max-h-[92dvh] w-[calc(100%-2rem)] max-w-lg -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-xl border bg-card p-5 shadow-2xl outline-none"
          onCloseAutoFocus={(event) => {
            event.preventDefault();
            if (trigger instanceof HTMLElement && trigger.isConnected) trigger.focus();
          }}>
          <Dialog.Title className="text-lg font-semibold">{title}</Dialog.Title>
          <Dialog.Description className="mt-1 mb-4 text-sm leading-relaxed wrap-anywhere text-muted-foreground">
            {operation.kind === "select" ? (
              <>Au prochain démarrage, le serveur chargera <strong className="text-foreground">{operation.target}</strong> à la place de « {operation.current} ». L’ancien dossier sera conservé. Le suivi de la pré-génération sera réinitialisé. Vérifiez la compatibilité avec votre version et vos mods avant de démarrer.</>
            ) : operation.kind === "duplicate" ? (
              <>La copie de « {operation.source} » inclura les dimensions, les données des joueurs et les datapacks. Le dossier original restera intact.</>
            ) : (
              <>Choisissez une carte Java avec <code>level.dat</code>. Seuls le niveau et le terrain des dimensions standard seront importés. Les mods, datapacks et fichiers des joueurs seront ignorés.</>
            )}
          </Dialog.Description>
          <form className="space-y-4" onSubmit={(event) => { event.preventDefault(); submit(); }}>
            {operation.kind === "import" && (
              <div className="space-y-2">
                <label className="relative flex cursor-pointer flex-col items-center gap-2 rounded-lg border border-dashed border-primary/40 bg-primary/5 p-5 text-center text-sm hover:bg-primary/10 focus-within:ring-2 focus-within:ring-ring">
                  <FileArchive aria-hidden className="size-6 text-primary" />
                  <span className="max-w-full font-medium wrap-anywhere">{file ? file.name : "Choisir un fichier ZIP"}</span>
                  <span className="text-xs text-muted-foreground">{file ? formatBytes(file.size) : "4 Go maximum · 16 Go après décompression"}</span>
                  <input type="file" accept=".zip,application/zip" className="absolute inset-0 w-full cursor-pointer opacity-0"
                    aria-label="Carte au format ZIP" disabled={pending}
                    onChange={(event) => {
                      const next = event.target.files?.[0];
                      setFile(next);
                      setSent(0);
                      action.reset();
                      if (next) setName(available(next.name.replace(/\.zip$/iu, ""), names));
                    }} />
                </label>
                {invalidFile && <p role="alert" className="text-sm text-destructive">Choisissez un ZIP non vide de 4 Go maximum.</p>}
              </div>
            )}
            {operation.kind !== "select" && (
              <div className="space-y-2">
                <label className="block space-y-2 text-sm font-medium">
                  <span>Nom du nouveau monde</span>
                  <Input required maxLength={80} value={name} disabled={pending} placeholder="Ex. Survie entre amis"
                    onChange={(event) => { setName(event.target.value); action.reset(); }} />
                </label>
                {taken && <p role="alert" className="text-sm text-destructive">Un monde porte déjà ce nom.</p>}
              </div>
            )}
            {pending && (
              <div role="status" className="space-y-2 text-sm">
                <p className="flex items-center gap-2">
                  <LoaderCircle aria-hidden className="size-4 animate-spin" />
                  {file ? sent < file.size ? "Envoi de la carte…" : "Vérification et extraction…" : "Opération en cours…"}
                </p>
                {file && sent < file.size && <Progress aria-label="Envoi de la carte" value={Math.round(sent / file.size * 100)} />}
              </div>
            )}
            {disabled && !pending && <p role="alert" className="text-sm text-warning">Le serveur n’est plus disponible. Actualisez la liste.</p>}
            {action.isError && <ErrorState title={failure} error={action.error} />}
            <div className="flex flex-wrap justify-end gap-2 border-t pt-4">
              <Button type="button" variant="ghost" disabled={pending} onClick={onClose}>Annuler</Button>
              <Button type="submit" className="h-auto min-h-9 whitespace-normal" disabled={blocked}>{submitLabel}</Button>
            </div>
          </form>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
