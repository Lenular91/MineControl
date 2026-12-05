import { Plus, RotateCcw, Trash2 } from "lucide-react";
import { useId, useState, type KeyboardEvent } from "react";

import type { PropertyItem } from "@/api/queries";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { keyError, valueError, type Draft } from "@/features/servers/settings/settingsDraft";

interface OtherPropertiesProps {
  items: PropertyItem[];
  draft: Draft;
  taken: ReadonlySet<string>;
  disabled: boolean;
  onChange: (key: string, value: string) => void;
  onRemove: (key: string, removed: boolean) => void;
  onDiscard: (key: string) => void;
}

function AddProperty({
  taken,
  disabled,
  onAdd,
}: {
  taken: ReadonlySet<string>;
  disabled: boolean;
  onAdd: (key: string, value: string) => void;
}) {
  const keyId = useId();
  const valueId = useId();
  const [key, setKey] = useState("");
  const [value, setValue] = useState("");
  const [tried, setTried] = useState(false);
  const trimmed = key.trim();
  const error = keyError(trimmed, taken) ?? valueError(undefined, value);
  const add = () => {
    setTried(true);
    if (error !== null) return;
    onAdd(trimmed, value);
    setKey("");
    setValue("");
    setTried(false);
  };
  // Inside the settings form: Enter adds the key instead of saving.
  const onEnter = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key !== "Enter") return;
    event.preventDefault();
    add();
  };
  return (
    <div role="group" aria-label="Ajouter un réglage" className="space-y-2 rounded-md border border-dashed p-3">
      <div className="grid gap-2 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] sm:items-end">
        <div className="space-y-1.5">
          <Label htmlFor={keyId}>Nouveau réglage</Label>
          <Input
            id={keyId}
            className="font-mono"
            value={key}
            maxLength={100}
            placeholder="nom-du-reglage"
            autoComplete="off"
            disabled={disabled}
            aria-invalid={tried && error !== null}
            onKeyDown={onEnter}
            onChange={(event) => {
              setKey(event.target.value);
            }}
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor={valueId}>Valeur</Label>
          <Input
            id={valueId}
            value={value}
            autoComplete="off"
            disabled={disabled}
            onKeyDown={onEnter}
            onChange={(event) => {
              setValue(event.target.value);
            }}
          />
        </div>
        <Button type="button" variant="secondary" disabled={disabled} onClick={add}>
          <Plus />
          Ajouter
        </Button>
      </div>
      {tried && error !== null && (
        <p className="text-xs text-destructive" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}

/** Keys MineControl does not know (plugins, newer versions): free text, removable. */
export function OtherProperties({ items, draft, taken, disabled, onChange, onRemove, onDiscard }: OtherPropertiesProps) {
  const added = Object.keys(draft.values).filter((key) => !items.some((item) => item.key === key) && !taken.has(key));
  const rows = [...items.map((item) => ({ key: item.key, item })), ...added.map((key) => ({ key, item: undefined }))];
  return (
    <div className="space-y-3">
      {rows.length === 0 ? (
        <p className="text-sm text-muted-foreground">Aucun autre réglage dans le fichier.</p>
      ) : (
        <ul className="space-y-2" aria-label="Autres réglages">
          {rows.map(({ key, item }) => {
            const removed = draft.removed.includes(key);
            const value = draft.values[key] ?? item?.value ?? "";
            const locked = item?.lock === "unsupported_key";
            const error = removed ? null : valueError(undefined, value);
            return (
              <li key={key} className="grid gap-2 sm:grid-cols-[minmax(0,14rem)_minmax(0,1fr)_auto] sm:items-center">
                <span className={`truncate font-mono text-sm ${removed ? "text-muted-foreground line-through" : ""}`} title={key}>
                  {key}
                  {item === undefined && <span className="ml-2 font-sans text-xs text-primary">nouveau</span>}
                </span>
                <Input
                  value={value}
                  aria-label={`Valeur de ${key}`}
                  disabled={disabled || removed || locked}
                  aria-invalid={error !== null}
                  title={locked ? "Ce nom de réglage ne peut pas être modifié par MineControl." : (error ?? undefined)}
                  onChange={(event) => {
                    onChange(key, event.target.value);
                  }}
                />
                {item === undefined ? (
                  <Button type="button" variant="ghost" size="sm" disabled={disabled} aria-label={`Retirer ${key}`} onClick={() => { onDiscard(key); }}>
                    <Trash2 />
                    Retirer
                  </Button>
                ) : removed ? (
                  <Button type="button" variant="ghost" size="sm" disabled={disabled} aria-label={`Garder ${key}`} onClick={() => { onRemove(key, false); }}>
                    <RotateCcw />
                    Garder
                  </Button>
                ) : (
                  <Button type="button" variant="ghost" size="sm" disabled={disabled || locked} aria-label={`Supprimer ${key}`} onClick={() => { onRemove(key, true); }}>
                    <Trash2 />
                    Supprimer
                  </Button>
                )}
              </li>
            );
          })}
        </ul>
      )}
      <AddProperty taken={new Set([...taken, ...added])} disabled={disabled} onAdd={onChange} />
    </div>
  );
}
