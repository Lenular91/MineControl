import { FileCheck2, Undo2 } from "lucide-react";
import { useState } from "react";

import { codeMessage } from "@/api/client";
import {
  useCheckMinigames,
  useGoBackMinigames,
  useMinigamesUpdates,
  type FilesCheck,
  type MinigamesUpdate,
  type ServerItem,
} from "@/api/queries";
import { ConfirmDialog } from "@/components/feedback/ConfirmDialog";
import { Notice } from "@/components/states/Notice";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { formatDateTime } from "@/lib/format";
import { TONE_ICON, TONE_TEXT, type Tone } from "@/lib/tones";
import { cn } from "@/lib/utils";

const COUNT = new Intl.NumberFormat("fr-FR");
const SHOWN_FILES = 5;

const OUTCOMES: Record<MinigamesUpdate["outcome"], { tone: Tone; text: string }> = {
  done: { tone: "success", text: "Terminée" },
  undone: { tone: "warning", text: "Annulée : tous les fichiers sont revenus comme avant" },
  recovered_done: { tone: "success", text: "Interrompue, puis terminée toute seule" },
  recovered_undone: { tone: "warning", text: "Interrompue, puis annulée toute seule : rien n’a changé" },
};

function files(names: string[]): string {
  const more = names.length - SHOWN_FILES;
  return `${names.slice(0, SHOWN_FILES).join(", ")}${more > 0 ? ` et ${COUNT.format(more)} autres` : ""}`;
}

function CheckResult({ check }: { check: FilesCheck }) {
  const wrong = check.damaged.length + check.missing.length;
  if (wrong === 0) {
    return (
      <Notice tone="success">
        {COUNT.format(check.checked)} fichiers comparés, tous intacts.
        {check.added.length > 0 && ` ${COUNT.format(check.added.length)} fichiers en plus, ajoutés à la main.`}
      </Notice>
    );
  }
  return (
    <Notice tone="warning">
      <p className="font-medium">{wrong > 1 ? `${COUNT.format(wrong)} fichiers sont abîmés ou absents` : "1 fichier est abîmé ou absent"}</p>
      {check.damaged.length > 0 && <p className="wrap-anywhere">Modifiés : {files(check.damaged)}</p>}
      {check.missing.length > 0 && <p className="wrap-anywhere">Absents : {files(check.missing)}</p>}
    </Notice>
  );
}

function JournalItem({ update }: { update: MinigamesUpdate }) {
  const { tone, text } = OUTCOMES[update.outcome];
  const Icon = TONE_ICON[tone];
  return (
    <li className="flex items-start gap-2.5 border-t py-2.5 first:border-t-0 first:pt-0">
      <Icon className={cn("mt-0.5 size-4 shrink-0", TONE_TEXT[tone])} aria-hidden />
      <div className="min-w-0 flex-1 space-y-0.5">
        <p className="flex flex-wrap justify-between gap-x-3">
          <span className="font-medium">
            {update.to_revision < update.from_revision ? "Retour" : "Passage"} de la version {update.from_revision} à la {update.to_revision}
          </span>
          <time dateTime={update.started_at} className="text-muted-foreground">{formatDateTime(new Date(update.started_at))}</time>
        </p>
        <p className="text-muted-foreground">
          {text}{update.files > 0 && `, ${COUNT.format(update.files)} fichiers vérifiés`}.
          {update.error_code !== null && ` ${codeMessage(update.error_code, "La cause est dans le journal de MineControl.")}`}
        </p>
      </div>
    </li>
  );
}

/** The files of the minigames: their journal, a check, and the way back (ADR 0103). */
export function MinigamesFilesCard({ server }: { server: ServerItem }) {
  const updates = useMinigamesUpdates(server.id);
  const check = useCheckMinigames(server.id);
  const back = useGoBackMinigames(server.id);
  const [asked, setAsked] = useState(false);
  const stopped = server.status === "stopped";
  const view = updates.data;
  const previous = view?.previous_revision ?? null;
  return (
    <Card className="gap-4 py-5">
      <CardHeader className="px-5"><CardTitle><h3>Fichiers des mini-jeux</h3></CardTitle></CardHeader>
      <CardContent className="space-y-4 px-5 text-sm">
        {updates.isPending ? (
          <Skeleton className="h-24" aria-busy="true" aria-label="Chargement du journal" />
        ) : !view ? (
          <ErrorState title="Impossible de lire le journal" error={updates.error} onRetry={() => void updates.refetch()} />
        ) : (
          <>
            <div className="flex flex-wrap gap-2">
              <Button type="button" variant="outline" size="sm" disabled={check.isPending || back.isPending} onClick={() => { check.mutate(undefined); }}>
                <FileCheck2 aria-hidden />
                {check.isPending ? "Vérification…" : "Vérifier les fichiers"}
              </Button>
              {previous !== null && (
                <Button type="button" variant="ghost" size="sm" disabled={!stopped || back.isPending} onClick={() => { back.reset(); setAsked(true); }}>
                  <Undo2 aria-hidden />
                  Revenir à la version précédente
                </Button>
              )}
            </div>
            {previous !== null && !stopped && (
              <p className="text-xs text-muted-foreground">Arrêtez le serveur pour revenir à la version {previous}.</p>
            )}
            {check.isError && <ErrorState title="Fichiers non vérifiés" error={check.error} />}
            {check.data && <CheckResult check={check.data} />}
            {view.history.length === 0 ? (
              <p className="text-muted-foreground">Aucune mise à jour pour l’instant.</p>
            ) : (
              <ol aria-label="Journal des mises à jour">
                {view.history.map((update) => <JournalItem key={update.id} update={update} />)}
              </ol>
            )}
          </>
        )}
      </CardContent>
      {asked && previous !== null && (
        <ConfirmDialog
          title={`Revenir à la version ${String(previous)} ?`}
          confirmLabel={back.isPending ? "Retour en cours…" : "Revenir"}
          pending={back.isPending}
          failure={back.isError ? { title: "Version non changée", error: back.error } : null}
          onCancel={() => { setAsked(false); }}
          onConfirm={() => { back.mutate(previous, { onSuccess: () => { setAsked(false); } }); }}
        >
          Les jeux, leurs plugins et leurs réglages reviennent à cette version. Le monde, le classement, les profils, les
          records et les succès ne changent pas.
        </ConfirmDialog>
      )}
    </Card>
  );
}
