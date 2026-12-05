import { useId } from "react";

import type { PropertyItem } from "@/api/queries";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { PROPERTY_TEXT, propertyLabel } from "@/features/servers/settings/propertyLabels";
import { valueError } from "@/features/servers/settings/settingsDraft";

interface PropertyFieldProps {
  item: PropertyItem;
  value: string;
  changed: boolean;
  disabled: boolean;
  onChange: (value: string) => void;
}

function Changed() {
  return <span className="text-xs font-normal text-primary">modifié</span>;
}

/** One known key: a checkbox, a number or a text field, with its help. */
export function PropertyField({ item, value, changed, disabled, onChange }: PropertyFieldProps) {
  const id = useId();
  const text = PROPERTY_TEXT[item.key];
  const error = item.kind === "secret" && value === "" ? null : valueError(item, value);
  const warning = text?.warning?.when === value ? text.warning.text : null;
  const describedBy = `${id}-help`;
  const notes = (
    <div id={describedBy} className="space-y-0.5 text-xs">
      {text?.help && <p className="text-muted-foreground">{text.help}</p>}
      {warning && <p className="text-destructive">{warning}</p>}
      {error && <p className="text-destructive">{error}</p>}
      <p className="font-mono text-[0.7rem] text-muted-foreground/70">{item.key}</p>
    </div>
  );

  if (item.kind === "boolean") {
    return (
      <div className="flex items-start gap-3 rounded-md border p-3">
        <input
          id={id}
          type="checkbox"
          className="mt-0.5 size-4 shrink-0 accent-primary"
          checked={value === "true"}
          disabled={disabled}
          aria-describedby={describedBy}
          onChange={(event) => {
            onChange(event.target.checked ? "true" : "false");
          }}
        />
        <div className="min-w-0 space-y-1">
          <Label htmlFor={id} className="flex flex-wrap items-center gap-2">
            {propertyLabel(item.key)}
            {changed && <Changed />}
          </Label>
          {notes}
        </div>
      </div>
    );
  }

  const secret = item.kind === "secret";
  return (
    <div className="space-y-1.5 rounded-md border p-3">
      <Label htmlFor={id} className="flex flex-wrap items-center gap-2">
        {propertyLabel(item.key)}
        {changed && <Changed />}
      </Label>
      <Input
        id={id}
        type={secret ? "password" : item.kind === "integer" ? "number" : "text"}
        inputMode={item.kind === "integer" ? "numeric" : undefined}
        min={item.minimum ?? undefined}
        max={item.maximum ?? undefined}
        value={value}
        disabled={disabled}
        autoComplete={secret ? "new-password" : "off"}
        placeholder={secret ? (item.has_value ? "Défini : laissez vide pour le garder" : "Aucun") : undefined}
        aria-invalid={error !== null}
        aria-describedby={describedBy}
        onChange={(event) => {
          onChange(event.target.value);
        }}
      />
      {notes}
    </div>
  );
}
