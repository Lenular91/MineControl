import { ScrollText } from "lucide-react";
import { useState } from "react";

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

/** The plugin's rules, grouped; sent at once while the server runs, else at its next start. */
export function FkRulesCard({ server, view }: { server: ServerItem; view: FkView }) {
  return <RulesForm key={JSON.stringify(view.rules)} server={server} view={view} />;
}

function RulesForm({ server, view }: { server: ServerItem; view: FkView }) {
  const [values, setValues] = useState<Rules>(view.rules);
  const apply = useFkRules(server.id);
  const changed = Object.fromEntries(Object.entries(values).filter(([name, value]) => view.rules[name] !== value));
  const invalid = view.rule_specs.some((spec) => !valid(spec, values[spec.name]));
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
        <div className="grid gap-5 md:grid-cols-2">
          {groups.map((group) => (
            <fieldset key={group} className="space-y-2">
              <legend className="text-sm font-medium">{GROUP_LABELS[group]}</legend>
              {view.rule_specs
                .filter((spec) => spec.group === group)
                .map((spec) => (
                  <RuleField key={spec.name} spec={spec} value={values[spec.name]} onChange={set} />
                ))}
            </fieldset>
          ))}
        </div>
        <p className="text-xs text-muted-foreground">
          Un champ vide garde la valeur du plugin. Serveur arrêté, les règles sont envoyées dès qu'il est prêt.
        </p>
        {apply.isError && <ErrorState title="Règles non appliquées" error={apply.error} />}
        <div className="border-t pt-4">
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
  onChange: (name: string, value: number | boolean | undefined) => void;
}

function RuleField({ spec, value, onChange }: RuleFieldProps) {
  if (spec.kind === "bool") {
    return (
      <Label className="font-normal">
        <input
          type="checkbox"
          className="accent-primary"
          checked={value === true}
          onChange={(event) => {
            onChange(spec.name, event.target.checked);
          }}
        />
        {spec.label}
      </Label>
    );
  }
  const ok = valid(spec, value);
  return (
    <div className="flex items-center justify-between gap-3">
      <Label className="font-normal" htmlFor={`rule-${spec.name}`}>
        {spec.label}
      </Label>
      <Input
        id={`rule-${spec.name}`}
        type="number"
        inputMode="numeric"
        min={spec.minimum ?? undefined}
        max={spec.maximum ?? undefined}
        placeholder="Plugin"
        aria-invalid={!ok}
        className="h-8 w-24"
        value={typeof value === "number" ? String(value) : ""}
        onChange={(event) => {
          onChange(spec.name, event.target.value === "" ? undefined : Number(event.target.value));
        }}
      />
    </div>
  );
}
