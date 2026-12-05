import type { LucideIcon } from "lucide-react";
import { useId, useState, type ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { MAX_REASON_LENGTH } from "@/features/servers/players/playerActions";

export function Section({
  title,
  icon: Icon,
  count,
  aside,
  children,
}: {
  title: string;
  icon: LucideIcon;
  count?: number;
  aside?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section aria-label={title} className="min-w-0 space-y-3 rounded-lg border p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 text-sm font-medium">
          <Icon className="size-4 text-primary" aria-hidden />
          {title}
          {count !== undefined && <span className="text-muted-foreground tabular-nums">({String(count)})</span>}
        </h3>
        {aside}
      </div>
      {children}
    </section>
  );
}

export interface Entry {
  key: string;
  label: string;
  detail?: string | undefined;
}

/** A list of names, each with one action button. */
export function EntryList({
  entries,
  empty,
  actionLabel,
  disabled,
  onAction,
}: {
  entries: Entry[];
  empty: string;
  actionLabel: string;
  disabled: boolean;
  onAction: (entry: Entry) => void;
}) {
  if (entries.length === 0) return <p className="text-sm text-muted-foreground">{empty}</p>;
  return (
    <ul className="max-h-64 divide-y overflow-y-auto">
      {entries.map((entry) => (
        <li key={entry.key} className="flex items-center justify-between gap-3 py-1.5">
          <div className="min-w-0">
            <p className="truncate text-sm" title={entry.label}>
              {entry.label}
            </p>
            {entry.detail && (
              <p className="truncate text-xs text-muted-foreground" title={entry.detail}>
                {entry.detail}
              </p>
            )}
          </div>
          <Button
            variant="ghost"
            size="sm"
            disabled={disabled}
            aria-label={`${actionLabel} ${entry.label}`}
            onClick={() => {
              onAction(entry);
            }}
          >
            {actionLabel}
          </Button>
        </li>
      ))}
    </ul>
  );
}

/** A destructive action on one player: confirmed, with an optional reason. */
export function ConfirmPanel({
  title,
  confirmLabel,
  pending,
  initialReason = "",
  onConfirm,
  onCancel,
}: {
  title: string;
  confirmLabel: string;
  pending: boolean;
  initialReason?: string;
  onConfirm: (reason: string) => void;
  onCancel: () => void;
}) {
  const id = useId();
  const [reason, setReason] = useState(initialReason);
  return (
    <form
      role="group"
      aria-label={title}
      className="space-y-3 rounded-md border border-destructive/40 bg-destructive/10 p-3"
      onSubmit={(event) => {
        event.preventDefault();
        onConfirm(reason);
      }}
    >
      <p className="text-sm font-medium">{title}</p>
      <div className="space-y-1.5">
        <Label htmlFor={id} className="font-normal">
          Raison (facultative)
        </Label>
        <Input
          id={id}
          value={reason}
          maxLength={MAX_REASON_LENGTH}
          autoComplete="off"
          autoFocus
          onChange={(event) => {
            setReason(event.target.value);
          }}
        />
      </div>
      <div className="flex flex-wrap justify-end gap-2">
        <Button type="button" variant="ghost" size="sm" disabled={pending} onClick={onCancel}>
          Annuler
        </Button>
        <Button type="submit" variant="destructive" size="sm" disabled={pending}>
          {confirmLabel}
        </Button>
      </div>
    </form>
  );
}

/** One field to add a name or an address, checked before it is sent. */
export function AddForm({
  label,
  placeholder,
  submitLabel,
  disabled,
  validate,
  onSubmit,
}: {
  label: string;
  placeholder: string;
  submitLabel: string;
  disabled: boolean;
  validate: (value: string) => string | null;
  onSubmit: (value: string) => void;
}) {
  const id = useId();
  const [value, setValue] = useState("");
  const [touched, setTouched] = useState(false);
  const error = value.trim() ? validate(value) : null;
  return (
    <form
      className="space-y-1.5"
      onSubmit={(event) => {
        event.preventDefault();
        setTouched(true);
        if (!value.trim() || error) return;
        onSubmit(value.trim());
        setValue("");
        setTouched(false);
      }}
    >
      <Label htmlFor={id} className="sr-only">
        {label}
      </Label>
      <div className="flex gap-2">
        <Input
          id={id}
          value={value}
          placeholder={placeholder}
          autoComplete="off"
          disabled={disabled}
          aria-invalid={touched && error !== null}
          aria-describedby={touched && error ? `${id}-error` : undefined}
          onChange={(event) => {
            setValue(event.target.value);
          }}
          onBlur={() => {
            setTouched(true);
          }}
        />
        <Button type="submit" size="sm" variant="secondary" disabled={disabled || !value.trim()}>
          {submitLabel}
        </Button>
      </div>
      {touched && error && (
        <p id={`${id}-error`} className="text-xs text-destructive">
          {error}
        </p>
      )}
    </form>
  );
}
