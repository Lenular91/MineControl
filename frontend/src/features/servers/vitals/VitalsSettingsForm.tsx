import { useState } from "react";

import { useSaveVitalsSettings, type VitalsSettings } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { NativeSelect } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

const LEVELS: { id: VitalsSettings["level"]; label: string; help: string }[] = [
  { id: "off", label: "Coupé", help: "MineControl ne mesure plus ce serveur." },
  { id: "essential", label: "Essentiel", help: "Le rythme du jeu, la mémoire de Java et les ralentissements." },
  { id: "advanced", label: "Avancé", help: "En plus : les mondes, les créatures et les arènes, tant que cette page est ouverte." },
];
const INTERVALS = [5, 10, 30, 60];
const SLOW_TPS = [19, 18, 15, 10];
const SLOW_TICKS = [200, 500, 1000, 2000];

/** The values offered, and the one that was saved from elsewhere. */
function withCurrent(values: number[], current: number): number[] {
  return values.includes(current) ? values : [...values, current].sort((a, b) => a - b);
}

export function VitalsSettingsForm({ serverId, settings, onDone }: {
  serverId: string;
  settings: VitalsSettings;
  onDone: () => void;
}) {
  const save = useSaveVitalsSettings(serverId);
  const [draft, setDraft] = useState(settings);
  const change = (values: Partial<VitalsSettings>) => { save.reset(); setDraft({ ...draft, ...values }); };
  const off = draft.level === "off";
  return (
    <form
      aria-label="Réglages du diagnostic"
      className="space-y-4 rounded-lg border bg-background/50 p-4 text-sm"
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate(draft, { onSuccess: onDone });
      }}
    >
      <fieldset className="space-y-2">
        <legend className="mb-2 font-medium">Ce que MineControl mesure</legend>
        {LEVELS.map(({ id, label, help }) => (
          <label key={id} className="flex cursor-pointer items-start gap-3">
            <input
              type="radio"
              name="vitals-level"
              className="mt-1 size-4 shrink-0"
              checked={draft.level === id}
              onChange={() => { change({ level: id }); }}
            />
            <span>
              <span className="font-medium">{label}</span>
              <span className="block text-xs text-muted-foreground">{help}</span>
            </span>
          </label>
        ))}
      </fieldset>
      <div className="grid gap-4 @min-[34rem]/diagnostic:grid-cols-3">
        <div className="space-y-1.5">
          <Label htmlFor="vitals-interval">Une mesure toutes les</Label>
          <NativeSelect id="vitals-interval" disabled={off} value={draft.interval_seconds}
            onChange={(event) => { change({ interval_seconds: Number(event.target.value) }); }}>
            {INTERVALS.map((seconds) => <option key={seconds} value={seconds}>{seconds} secondes</option>)}
          </NativeSelect>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="vitals-slow-tps">Ralentissement sous</Label>
          <NativeSelect id="vitals-slow-tps" disabled={off} value={draft.slow_tps}
            onChange={(event) => { change({ slow_tps: Number(event.target.value) }); }}>
            {withCurrent(SLOW_TPS, draft.slow_tps).map((tps) => <option key={tps} value={tps}>{tps} TPS</option>)}
          </NativeSelect>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="vitals-slow-tick">Ou un blocage de</Label>
          <NativeSelect id="vitals-slow-tick" disabled={off} value={draft.slow_tick_ms}
            onChange={(event) => { change({ slow_tick_ms: Number(event.target.value) }); }}>
            {withCurrent(SLOW_TICKS, draft.slow_tick_ms).map((ms) => <option key={ms} value={ms}>{ms} ms</option>)}
          </NativeSelect>
        </div>
      </div>
      {settings.level === "off" && !off && (
        <p className="text-muted-foreground">Un serveur déjà en marche sera mesuré à partir de son prochain démarrage.</p>
      )}
      {save.isError && <ErrorState title="Réglages non enregistrés" error={save.error} />}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" size="sm" disabled={save.isPending}>{save.isPending ? "Enregistrement…" : "Enregistrer"}</Button>
        <Button type="button" size="sm" variant="ghost" disabled={save.isPending} onClick={onDone}>Annuler</Button>
      </div>
    </form>
  );
}
