import type { LucideIcon } from "lucide-react";
import { useId, useState, type ReactNode } from "react";

import { cn } from "@/lib/utils";
import { ConfirmDialog } from "@/components/feedback/ConfirmDialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { MAX_REASON_LENGTH } from "@/features/servers/players/playerActions";

export function Section({
  title,
  icon: Icon,
  count,
  aside,
  fullWidth,
  children,
}: {
  title: string;
  icon: LucideIcon;
  count?: number;
  aside?: ReactNode;
  fullWidth?: boolean;
  children: ReactNode;
}) {
  return (
    <section
      aria-label={title}
      className={cn(
        "flex min-w-0 flex-col gap-4 rounded-xl border bg-card p-4 shadow-sm @min-[24rem]/players:p-5",
        fullWidth && "col-span-full",
      )}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 font-semibold">
          <Icon className="size-4 text-primary" aria-hidden />
          {title}
          {count !== undefined && <span className="rounded-md bg-muted px-2 py-0.5 text-xs font-medium text-muted-foreground tabular-nums">{count}</span>}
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
  inline,
  empty,
  actionLabel,
  disabled,
  onAction,
}: {
  entries: Entry[];
  inline?: boolean;
  empty: string;
  actionLabel: string;
  disabled: boolean;
  onAction: (entry: Entry) => void;
}) {
  if (entries.length === 0) return <p className="text-sm text-muted-foreground">{empty}</p>;
  return (
    <ul className={cn("max-h-64 overflow-y-auto", inline ? "grid grid-cols-[repeat(auto-fit,minmax(min(100%,16rem),1fr))] gap-2" : "divide-y")}>
      {entries.map((entry) => (
        <li key={entry.key} className={cn(
          "flex min-w-0 items-center gap-3 py-1.5",
          inline && "rounded-lg border bg-background/50 pr-1 pl-3",
        )}>
          {inline && <span className="size-2 shrink-0 rounded-full bg-success" aria-hidden />}
          <div className="min-w-0 flex-1">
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
            className="text-muted-foreground hover:text-foreground"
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
  failure,
  onConfirm,
  onCancel,
}: {
  title: string;
  confirmLabel: string;
  pending: boolean;
  initialReason?: string;
  failure?: { title: string; error: unknown } | null | undefined;
  onConfirm: (reason: string) => void;
  onCancel: () => void;
}) {
  const id = useId();
  const [reason, setReason] = useState(initialReason);
  return (
    <ConfirmDialog
      title={title}
      confirmLabel={confirmLabel}
      pending={pending}
      failure={failure}
      onConfirm={() => {
        onConfirm(reason);
      }}
      onCancel={onCancel}
      fields={
        <div className="space-y-1.5">
          <Label htmlFor={id} className="font-normal">
            Raison (facultative)
          </Label>
          <Input
            id={id}
            value={reason}
            maxLength={MAX_REASON_LENGTH}
            autoComplete="off"
            onChange={(event) => {
              setReason(event.target.value);
            }}
          />
        </div>
      }
    />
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
      className="mt-auto space-y-1.5"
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
