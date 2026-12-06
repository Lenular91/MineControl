import { CheckCircle2, ShieldCheck } from "lucide-react";
import { useId, useState, type ReactNode } from "react";

import { errorMessage } from "@/api/client";
import { useSetReliability, type Reliability, type ServerItem } from "@/api/queries";
import { Notice } from "@/components/states/Notice";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

const DEFAULT_TIME = "04:00";
const TIME = /^([01]\d|2[0-3]):[0-5]\d$/;

interface OptionProps {
  label: string;
  checked: boolean;
  disabled: boolean;
  onChange: (checked: boolean) => void;
  children: ReactNode;
}

/** One choice: a checkbox, what it does, and what else it may need. */
function Option({ label, checked, disabled, onChange, children }: OptionProps) {
  const id = useId();
  return (
    <div className="flex items-start gap-3 rounded-md border p-3">
      <input
        id={id}
        type="checkbox"
        className="mt-0.5 size-4 shrink-0 accent-primary"
        checked={checked}
        disabled={disabled}
        aria-describedby={`${id}-help`}
        onChange={(event) => {
          onChange(event.target.checked);
        }}
      />
      <div className="min-w-0 flex-1 space-y-2">
        <Label htmlFor={id}>{label}</Label>
        <div id={`${id}-help`} className="space-y-2 text-xs text-muted-foreground">
          {children}
        </div>
      </div>
    </div>
  );
}

function same(a: Reliability, b: Reliability): boolean {
  return (
    a.restart_on_crash === b.restart_on_crash &&
    a.daily_restart_time === b.daily_restart_time &&
    a.start_with_app === b.start_with_app
  );
}

/** What MineControl does by itself for this server; all off until chosen (ADR 0023). */
export function ReliabilitySettings({ server }: { server: ServerItem }) {
  const save = useSetReliability(server.id);
  const timeId = useId();
  const [draft, setDraft] = useState<Reliability>(server.reliability);
  // The time typed is kept while the daily restart is off, to turn it back on.
  const [time, setTime] = useState(server.reliability.daily_restart_time ?? DEFAULT_TIME);
  const [saved, setSaved] = useState(false);
  const daily = draft.daily_restart_time !== null;
  const timeValid = !daily || TIME.test(time);
  const request: Reliability = { ...draft, daily_restart_time: daily ? time : null };
  const changed = !same(request, server.reliability);
  const busy = save.isPending;

  const edit = (changes: Partial<Reliability>) => {
    setSaved(false);
    save.reset();
    setDraft((current) => ({ ...current, ...changes }));
  };

  return (
    <Card className="min-w-0">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <ShieldCheck className="size-4 text-primary" aria-hidden />
          Fiabilité
        </CardTitle>
        <CardDescription>
          Ce que MineControl fait seul pour ce serveur, tant qu'il est ouvert. Tout est désactivé tant que vous ne
          le choisissez pas ; un changement s'applique tout de suite.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form
          className="space-y-3"
          aria-label="Fiabilité du serveur"
          onSubmit={(event) => {
            event.preventDefault();
            if (!changed || !timeValid) return;
            save.mutate(request, {
              onSuccess: (updated) => {
                setDraft(updated.reliability);
                setSaved(true);
              },
            });
          }}
        >
          <Option
            label="Relancer après un plantage"
            checked={draft.restart_on_crash}
            disabled={busy}
            onChange={(checked) => {
              edit({ restart_on_crash: checked });
            }}
          >
            <p>
              Jusqu'à 3 relances en 10 min, après 10 s, 30 s puis 1 min. Au 4ᵉ plantage, MineControl s'arrête là et le
              signale : le diagnostic donne la cause probable.
            </p>
            <p>
              Un arrêt demandé (bouton « Arrêter », « stop » dans la console) n'est jamais relancé. Un serveur fermé
              depuis le Gestionnaire des tâches compte comme un plantage.
            </p>
          </Option>
          <Option
            label="Redémarrer chaque jour"
            checked={daily}
            disabled={busy}
            onChange={(checked) => {
              edit({ daily_restart_time: checked ? time : null });
            }}
          >
            <div className="flex flex-wrap items-center gap-2">
              <Label htmlFor={timeId} className="text-xs font-normal text-muted-foreground">
                Heure
              </Label>
              <Input
                id={timeId}
                type="time"
                className="h-8 w-32"
                value={time}
                disabled={!daily || busy}
                aria-invalid={!timeValid}
                onChange={(event) => {
                  setSaved(false);
                  save.reset();
                  setTime(event.target.value);
                }}
              />
              <span>heure de ce PC</span>
            </div>
            {!timeValid && <p className="text-destructive">Choisissez une heure.</p>}
            <p>
              Seulement si le serveur tourne. Les joueurs sont prévenus dans le chat 5 min, 1 min, 30 s et 10 s avant.
              Une heure manquée (MineControl fermé, PC en veille) n'est pas rattrapée.
            </p>
          </Option>
          <Option
            label="Démarrer avec MineControl"
            checked={draft.start_with_app}
            disabled={busy}
            onChange={(checked) => {
              edit({ start_with_app: checked });
            }}
          >
            <p>À l'ouverture de MineControl, les serveurs choisis démarrent un par un, par ordre de nom.</p>
          </Option>
          {draft.start_with_app && server.eula_accepted_at === null && (
            <Notice tone="warning">
              L'EULA de Minecraft n'est pas acceptée pour ce serveur : il ne démarrera pas tout seul. Démarrez-le une
              fois vous-même pour l'accepter.
            </Notice>
          )}
          <div className="flex flex-wrap items-center justify-end gap-3 border-t pt-4">
            {save.error ? (
              <p className="mr-auto text-sm text-destructive" role="alert">
                {errorMessage(save.error)}
              </p>
            ) : saved ? (
              <p className="mr-auto flex items-center gap-2 text-sm text-muted-foreground" role="status">
                <CheckCircle2 className="size-4 text-primary" aria-hidden />
                Fiabilité enregistrée.
              </p>
            ) : (
              <p className="mr-auto text-sm text-muted-foreground">
                {changed ? "Changements à enregistrer." : "Aucun changement."}
              </p>
            )}
            <Button
              type="button"
              variant="ghost"
              disabled={!changed || busy}
              onClick={() => {
                save.reset();
                setDraft(server.reliability);
                setTime(server.reliability.daily_restart_time ?? DEFAULT_TIME);
              }}
            >
              Annuler les changements
            </Button>
            <Button type="submit" disabled={!changed || !timeValid || busy}>
              Enregistrer
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
