import { Check, CircleDashed, Copy, ExternalLink, LogOut, RefreshCw } from "lucide-react";
import { useState, type ReactNode, type SyntheticEvent } from "react";

import {
  useDisableRemote,
  useEnableRemote,
  useOsName,
  useRemoteLogout,
  useRemoteSession,
  useRemoteStatus,
  useSetRemotePassword,
  type RemoteStatus,
} from "@/api/queries";
import { ConfirmDialog } from "@/components/feedback/ConfirmDialog";
import { PageHeader } from "@/components/layout/PageHeader";
import { ErrorState } from "@/components/states/ErrorState";
import { Notice } from "@/components/states/Notice";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

const MIN_PASSWORD = 10;
const TAILSCALE_DOWNLOAD = "https://tailscale.com/download";

function Step({ number, title, done, children }: { number: number; title: string; done: boolean; children?: ReactNode }) {
  return (
    <Card>
      <CardContent className="flex gap-4">
        <span
          className={cn(
            "flex size-8 shrink-0 items-center justify-center rounded-full border text-sm font-semibold",
            done ? "border-success bg-success/15 text-success" : "border-border text-muted-foreground",
          )}
          aria-hidden
        >
          {done ? <Check className="size-4" /> : number}
        </span>
        <section className="min-w-0 flex-1 space-y-3" aria-label={`Étape ${String(number)} : ${title}`}>
          <h2 className="flex items-center gap-2 font-semibold">
            {title}
            <span className="sr-only">{done ? "(fait)" : "(à faire)"}</span>
          </h2>
          {children}
        </section>
      </CardContent>
    </Card>
  );
}

function PasswordForm({ passwordSet }: { passwordSet: boolean }) {
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [open, setOpen] = useState(!passwordSet);
  const save = useSetRemotePassword();

  if (!open) {
    return (
      <div className="flex flex-wrap items-center gap-3">
        <p className="text-sm text-muted-foreground">Un mot de passe est défini.</p>
        <Button
          variant="outline"
          size="sm"
          onClick={() => {
            setOpen(true);
          }}
        >
          Changer le mot de passe
        </Button>
      </div>
    );
  }

  const tooShort = password.length > 0 && password.length < MIN_PASSWORD;
  const mismatch = confirm.length > 0 && confirm !== password;
  const valid = password.length >= MIN_PASSWORD && confirm === password;

  function submit(event: SyntheticEvent) {
    event.preventDefault();
    if (!valid) return;
    save.mutate(password, {
      onSuccess: () => {
        setPassword("");
        setConfirm("");
        setOpen(false);
      },
    });
  }

  return (
    <form className="max-w-sm space-y-3" onSubmit={submit}>
      <p className="text-sm text-muted-foreground">
        Il sera demandé sur vos autres appareils, jamais sur ce PC. Au moins {MIN_PASSWORD} caractères.
      </p>
      <div className="space-y-1.5">
        <Label htmlFor="remote-new-password">Mot de passe</Label>
        <Input
          id="remote-new-password"
          type="password"
          autoComplete="new-password"
          value={password}
          aria-invalid={tooShort}
          onChange={(event) => {
            setPassword(event.target.value);
          }}
        />
        {tooShort && <p className="text-sm text-destructive">Au moins {MIN_PASSWORD} caractères.</p>}
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="remote-confirm-password">Confirmer le mot de passe</Label>
        <Input
          id="remote-confirm-password"
          type="password"
          autoComplete="new-password"
          value={confirm}
          aria-invalid={mismatch}
          onChange={(event) => {
            setConfirm(event.target.value);
          }}
        />
        {mismatch && <p className="text-sm text-destructive">Les deux mots de passe sont différents.</p>}
      </div>
      {save.error && <ErrorState title="Mot de passe non enregistré" error={save.error} />}
      <div className="flex gap-2">
        <Button type="submit" disabled={!valid || save.isPending}>
          Enregistrer le mot de passe
        </Button>
        {passwordSet && (
          <Button
            type="button"
            variant="ghost"
            onClick={() => {
              setOpen(false);
            }}
          >
            Annuler
          </Button>
        )}
      </div>
    </form>
  );
}

function CopyAddress({ url }: { url: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="flex flex-wrap items-center gap-2">
      <code className="rounded-md border bg-muted px-3 py-2 text-sm break-all">{url}</code>
      <Button
        variant="outline"
        size="sm"
        onClick={() => {
          void navigator.clipboard.writeText(url).then(() => {
            setCopied(true);
          });
        }}
      >
        {copied ? <Check className="text-success" /> : <Copy />}
        {copied ? "Copiée" : "Copier"}
      </Button>
    </div>
  );
}

function Steps({ status, remote }: { status: RemoteStatus; remote: boolean }) {
  const enable = useEnableRemote();
  const disable = useDisableRemote();
  const [confirmDisable, setConfirmDisable] = useState(false);
  const { tailscale } = status;
  const installed = tailscale.state !== "not_installed";
  const running = tailscale.state === "running";
  const linux = useOsName() === "Linux";
  const active = status.enabled && tailscale.serving;
  const consentUrl = enable.data?.consent_url ?? null;
  const ready = status.password_set && running;

  return (
    <div className="space-y-4">
      <Step number={1} title="Choisir un mot de passe" done={status.password_set}>
        {remote ? (
          <p className="text-sm text-muted-foreground">
            {status.password_set ? "Un mot de passe est défini." : "Aucun mot de passe."}
          </p>
        ) : (
          <PasswordForm passwordSet={status.password_set} />
        )}
      </Step>

      <Step number={2} title="Installer Tailscale" done={installed}>
        {installed ? (
          <p className="text-sm text-muted-foreground">Tailscale est installé sur ce PC.</p>
        ) : (
          <>
            <p className="text-sm text-muted-foreground">
              Tailscale crée un réseau privé entre vos appareils : MineControl n'est jamais ouvert à tout Internet.
              Installez-le sur ce PC et sur l'appareil qui vous servira à distance (téléphone, autre PC).
            </p>
            <Button asChild variant="outline" size="sm">
              <a href={TAILSCALE_DOWNLOAD} target="_blank" rel="noreferrer">
                <ExternalLink />
                Télécharger Tailscale
              </a>
            </Button>
          </>
        )}
      </Step>

      <Step number={3} title="Se connecter à Tailscale" done={running}>
        {running ? (
          <p className="text-sm text-muted-foreground">
            Connecté{tailscale.dns_name ? ` : ce PC s'appelle ${tailscale.dns_name}` : ""}.
          </p>
        ) : (
          <p className="text-sm text-muted-foreground">
            {linux
              ? "Dans un terminal de cette machine, lancez « sudo tailscale up », puis ouvrez le lien affiché et connectez-vous avec le même compte que sur votre autre appareil."
              : tailscale.state === "stopped"
                ? "Tailscale est installé mais arrêté : lancez-le depuis le menu Démarrer."
                : "Ouvrez Tailscale et connectez-vous, avec le même compte que sur votre autre appareil."}
          </p>
        )}
      </Step>

      <Step number={4} title="Activer l'accès à distance" done={active}>
        {status.enabled && !tailscale.serving && running && (
          <Notice tone="warning">Tailscale ne transmet plus vers MineControl : réactivez l'accès.</Notice>
        )}
        {consentUrl && (
          <Notice
            tone="warning"
            actions={
              <Button asChild variant="outline" size="sm">
                <a href={consentUrl} target="_blank" rel="noreferrer">
                  <ExternalLink />
                  Autoriser HTTPS sur votre réseau Tailscale
                </a>
              </Button>
            }
          >
            Tailscale demande une autorisation, une seule fois. Ouvrez le lien, acceptez, puis cliquez sur « Activer »
            à nouveau.
          </Notice>
        )}
        {enable.error && <ErrorState title="Activation impossible" error={enable.error} />}
        {!remote && !active && (
          <Button
            disabled={!ready || enable.isPending}
            onClick={() => {
              enable.mutate();
            }}
          >
            Activer l'accès à distance
          </Button>
        )}
        {!remote && !ready && !active && (
          <p className="text-sm text-muted-foreground">Faites d'abord les étapes 1 à 3.</p>
        )}
        {active && <p className="text-sm text-muted-foreground">L'accès à distance est activé.</p>}
      </Step>

      <Step number={5} title="Ouvrir MineControl sur l'autre appareil" done={active}>
        {status.url ? (
          <>
            <p className="text-sm text-muted-foreground">
              Sur l'appareil connecté à Tailscale, ouvrez cette adresse puis entrez votre mot de passe.
            </p>
            <CopyAddress url={status.url} />
            {!remote && (
              <Button
                variant="destructive"
                size="sm"
                onClick={() => {
                  setConfirmDisable(true);
                }}
              >
                Couper l'accès
              </Button>
            )}
          </>
        ) : (
          <p className="text-sm text-muted-foreground">L'adresse apparaîtra ici une fois l'accès activé.</p>
        )}
      </Step>

      {confirmDisable && (
        <ConfirmDialog
          title="Couper l'accès à distance ?"
          confirmLabel="Couper l'accès"
          pending={disable.isPending}
          failure={disable.error ? { title: "Impossible de couper l'accès", error: disable.error } : null}
          onConfirm={() => {
            disable.mutate(undefined, {
              onSuccess: () => {
                setConfirmDisable(false);
              },
            });
          }}
          onCancel={() => {
            setConfirmDisable(false);
          }}
        >
          Les appareils connectés à distance seront déconnectés, et l'adresse ne répondra plus.
        </ConfirmDialog>
      )}
    </div>
  );
}

export function RemoteAccessPage() {
  const status = useRemoteStatus();
  const session = useRemoteSession();
  const logout = useRemoteLogout();
  const remote = session.data?.remote ?? false;

  let content: ReactNode;
  if (status.isPending) {
    content = (
      <div className="space-y-4" aria-busy="true" aria-label="Chargement">
        {Array.from({ length: 5 }, (_, index) => (
          <Skeleton key={index} className="h-20 w-full" />
        ))}
      </div>
    );
  } else if (!status.data) {
    content = (
      <ErrorState
        title="Impossible de lire l'accès à distance"
        error={status.error}
        onRetry={() => void status.refetch()}
      />
    );
  } else {
    content = <Steps status={status.data} remote={remote} />;
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Accès à distance"
        description="Utilisez MineControl depuis votre téléphone ou un autre PC, par votre réseau privé Tailscale et avec un mot de passe."
        actions={
          remote ? (
            <Button
              variant="outline"
              onClick={() => {
                logout.mutate();
              }}
            >
              <LogOut />
              Se déconnecter
            </Button>
          ) : (
            <Button variant="outline" onClick={() => void status.refetch()} disabled={status.isFetching}>
              <RefreshCw />
              Vérifier à nouveau
            </Button>
          )
        }
      />
      {remote && (
        <Notice>
          <span className="inline-flex items-center gap-1">
            <CircleDashed className="size-3.5" aria-hidden />
            Vous êtes connecté à distance : ces réglages se changent depuis le PC où MineControl est installé.
          </span>
        </Notice>
      )}
      {content}
    </div>
  );
}
