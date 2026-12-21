import { ScrollText } from "lucide-react";
import { useEffect, useState } from "react";

import { useFkRules, type FkView, type ServerItem } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { GROUP_LABELS, PRESETS } from "@/features/servers/fk/fkLabels";

type Rules = Record<string, number | boolean>;
type Spec = FkView["rule_specs"][number];
type PluginRules = NonNullable<FkView["plugin_rules"]>;

function pluginValue(view: FkView, name: string): number | boolean | undefined {
  const value = view.plugin_rules?.[name];
  return typeof value === "number" || typeof value === "boolean" ? value : undefined;
}

/** The plugin's rules, grouped; sent at once while the server runs, else at its next start. */
interface Props {
  server: ServerItem;
  view: FkView;
  changed: (dirty: boolean) => void;
}

export function FkRulesCard({ server, view, changed }: Props) {
  return <RulesForm key={JSON.stringify(view.rules)} server={server} view={view} changed={changed} />;
}

function RulesForm({ server, view, changed: onDirty }: Props) {
  const [values, setValues] = useState<Rules>(view.rules);
  const apply = useFkRules(server.id);
  const changed = Object.fromEntries(Object.entries(values).filter(([name, value]) => view.rules[name] !== value));
  const creepers = ["creeperSpawn", "creeperDrop", "creeperTnt"].filter((key) => values[key] !== undefined).length;
  const incomplete = creepers > 0 && creepers < 3;
  const cleared = Object.keys(view.rules).some((key) => values[key] === undefined);
  const dirty = Boolean(Object.keys(changed).length || cleared || apply.isPending);
  useEffect(() => { onDirty(dirty); }, [onDirty, dirty]);
  const invalid = incomplete || cleared || view.rule_specs.some((spec) => !valid(spec, values[spec.name]));
  const groups = Object.keys(GROUP_LABELS) as Spec["group"][];

  const set = (name: string, value: number | boolean | undefined) => {
    setValues((current) => {
      const others = Object.fromEntries(Object.entries(current).filter(([key]) => key !== name));
      return value === undefined ? others : { ...others, [name]: value };
    });
    apply.reset();
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex flex-wrap items-center gap-2">
          <ScrollText className="size-4 text-primary" aria-hidden />
          Règles
          {view.rules_pending && <Badge variant="outline">À appliquer au démarrage</Badge>}
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-5">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-sm text-muted-foreground">Modèles :</span>
          {Object.values(PRESETS).map((preset) => (
            <Button
              key={preset.label}
              type="button"
              size="sm"
              variant="outline"
              onClick={() => {
                setValues((current) => ({ ...current, ...preset.rules }));
                apply.reset();
              }}
            >
              {preset.label}
            </Button>
          ))}
        </div>
        <div className="grid gap-5 @min-[40rem]/fk:grid-cols-2">
          {groups.map((group) => (
            <fieldset key={group} className="min-w-0 space-y-3 rounded-xl border p-4">
              <legend className="px-2 text-sm font-medium text-primary">{GROUP_LABELS[group]}</legend>
              {group === "assauts" && <p className="text-xs text-muted-foreground">Le taux de capture indique la part de l’équipe qui doit entrer dans la salle des coffres. Pour les creepers, renseignez les trois valeurs ensemble.</p>}
              {view.rule_specs
                .filter((spec) => spec.group === group)
                .map((spec) => (
                  <RuleField key={spec.name} spec={spec} value={values[spec.name]} plugin={pluginValue(view, spec.name)} onChange={set} />
                ))}
            </fieldset>
          ))}
        </div>
        {view.plugin_rules ? <PluginSettings rules={view.plugin_rules} />
          : <p className="text-xs text-muted-foreground">Valeurs du plugin inconnues : démarrez le serveur une fois pour que le plugin enregistre ses règles.</p>}
        <p className="text-xs text-muted-foreground">
          Un champ vide garde la valeur du plugin, affichée en gris. Les modèles modifient le calendrier. Serveur arrêté, les règles sont envoyées dès qu’il est prêt.
        </p>
        {incomplete && <p role="alert" className="text-sm text-warning">Complétez les trois valeurs des creepers ou laissez-les toutes vides.</p>}
        {cleared && <p role="alert" className="text-sm text-warning">Renseignez une nouvelle valeur pour les règles déjà enregistrées.</p>}
        {apply.isError && <ErrorState title="Règles non appliquées" error={apply.error} />}
        <div className="flex flex-wrap gap-2 border-t pt-4">
          {dirty && <Button variant="outline" type="button" disabled={apply.isPending} onClick={() => { setValues(view.rules); apply.reset(); }}>Annuler les changements</Button>}
          <Button
            type="button"
            disabled={Object.keys(changed).length === 0 || invalid || apply.isPending}
            onClick={() => {
              apply.mutate(changed);
            }}
          >
            {apply.isPending ? "Envoi…" : server.status === "running" ? "Appliquer" : "Enregistrer"}
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}

function valid(spec: Spec, value: number | boolean | undefined): boolean {
  if (value === undefined || typeof value === "boolean") return true;
  return (
    Number.isInteger(value) &&
    (spec.minimum === null || value >= spec.minimum) &&
    (spec.maximum === null || value <= spec.maximum)
  );
}

interface RuleFieldProps {
  spec: Spec;
  value: number | boolean | undefined;
  plugin: number | boolean | undefined;
  onChange: (name: string, value: number | boolean | undefined) => void;
}

function PluginHint({ shown, plugin }: { shown: boolean; plugin: unknown }) {
  if (!shown) return null;
  return <span className="text-xs text-muted-foreground">{plugin === undefined ? "valeur inconnue" : "valeur du plugin"}</span>;
}

function RuleField({ spec, value, plugin, onChange }: RuleFieldProps) {
  if (spec.kind === "bool") {
    return (
      <div className="flex flex-col items-start justify-between gap-2 @min-[20rem]/fk:flex-row @min-[20rem]/fk:items-center">
        <Label className="font-normal" htmlFor={`rule-${spec.name}`}>{spec.label}</Label>
        <select id={`rule-${spec.name}`} className="h-8 w-24 shrink-0 rounded-md border bg-card px-2 text-sm"
          value={value === undefined ? "" : String(value)}
          onChange={(event) => {
            const next = event.target.value;
            onChange(spec.name, next === "" ? undefined : next === "true");
          }}>
          <option value="">{plugin === undefined ? "Valeur du plugin inconnue" : `${plugin ? "Oui" : "Non"} (valeur du plugin)`}</option>
          <option value="true">Oui</option><option value="false">Non</option>
        </select>
      </div>
    );
  }
  const ok = valid(spec, value);
  return (
    <div className="flex flex-col items-start justify-between gap-2 @min-[20rem]/fk:flex-row @min-[20rem]/fk:items-center">
      <span className="flex min-w-0 flex-col">
        <Label className="font-normal" htmlFor={`rule-${spec.name}`}>
          {spec.label}
        </Label>
        <PluginHint shown={value === undefined} plugin={plugin} />
      </span>
      <Input
        id={`rule-${spec.name}`}
        type="number"
        inputMode="numeric"
        min={spec.minimum ?? undefined}
        max={spec.maximum ?? undefined}
        placeholder={plugin === undefined ? "?" : String(plugin)}
        aria-invalid={!ok}
        className="h-8 w-24 shrink-0"
        value={typeof value === "number" ? String(value) : ""}
        onChange={(event) => {
          onChange(spec.name, event.target.value === "" ? undefined : Number(event.target.value));
        }}
      />
    </div>
  );
}

const ROOM: [string, string, (value: number | boolean) => string][] = [
  ["enabled", "Salle des coffres", (v) => (v ? "Activée" : "Désactivée")],
  ["captureTime", "Temps de capture", (v) => `${String(v)} s`],
  ["coreHealth", "Vie du cœur de la salle", String],
  ["regeneration", "Régénération par minute", String],
  ["regenerationPerAlly", "Régénération par allié présent", String],
  ["offset", "Marge autour de la salle (blocs)", String],
];

/** Plugin settings MineControl shows but does not change. */
function PluginSettings({ rules }: { rules: PluginRules }) {
  const prefix = rules.globalChatPrefix;
  const blocks = Array.isArray(rules.allowedBlocks) ? rules.allowedBlocks : [];
  const potions = Array.isArray(rules.disabledPotions) ? rules.disabledPotions : [];
  const room = rules.chestsRoom && typeof rules.chestsRoom === "object" && !Array.isArray(rules.chestsRoom) ? rules.chestsRoom : {};
  const rows: [string, string][] = [];
  if (typeof prefix === "string") rows.push(["Préfixe du chat global", prefix]);
  for (const [key, label, show] of ROOM) {
    const value = room[key];
    if (value !== undefined) rows.push([label, show(value)]);
  }
  return (
    <fieldset className="min-w-0 space-y-3 rounded-xl border p-4">
      <legend className="px-2 text-sm font-medium text-primary">Autres réglages du plugin (lecture seule)</legend>
      <dl className="grid gap-x-4 gap-y-2 text-sm @min-[30rem]/fk:grid-cols-2">
        {rows.map(([label, value]) => <div key={label} className="flex justify-between gap-3">
          <dt className="text-muted-foreground">{label}</dt><dd className="font-mono">{value}</dd>
        </div>)}
      </dl>
      <details className="text-sm">
        <summary className="cursor-pointer">Blocs posables partout ({blocks.length})</summary>
        <p className="mt-2 font-mono text-xs wrap-anywhere text-muted-foreground">{blocks.join(", ") || "Aucun"}</p>
      </details>
      <details className="text-sm">
        <summary className="cursor-pointer">Potions interdites ({potions.length})</summary>
        <p className="mt-2 font-mono text-xs wrap-anywhere text-muted-foreground">{potions.join(", ") || "Aucune"}</p>
      </details>
    </fieldset>
  );
}
