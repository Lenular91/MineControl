import { useId, useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

interface ConfirmByNameProps {
  /** Accessible name of the panel, e.g. "Confirmer la suppression". */
  title: string;
  name: string;
  children: React.ReactNode;
  confirmLabel: string;
  pending: boolean;
  onConfirm: (typed: string) => void;
  onCancel: () => void;
}

/** A destructive action, confirmed by typing the server's name. */
export function ConfirmByName({
  title,
  name,
  children,
  confirmLabel,
  pending,
  onConfirm,
  onCancel,
}: ConfirmByNameProps) {
  const id = useId();
  const [typed, setTyped] = useState("");
  // Same comparison as the backend: trimmed, case ignored.
  const matches = typed.trim().toLocaleLowerCase("fr-FR") === name.toLocaleLowerCase("fr-FR");

  return (
    <form
      role="group"
      aria-label={title}
      className="space-y-3 rounded-md border border-destructive/40 bg-destructive/10 p-3"
      onSubmit={(event) => {
        event.preventDefault();
        if (matches) onConfirm(typed);
      }}
    >
      <div className="space-y-1 text-sm">{children}</div>
      <div className="space-y-2">
        <Label htmlFor={id} className="font-normal">
          Tapez « {name} » pour confirmer
        </Label>
        <Input
          id={id}
          value={typed}
          autoComplete="off"
          autoFocus
          onChange={(event) => {
            setTyped(event.target.value);
          }}
        />
      </div>
      <div className="flex flex-wrap justify-end gap-2">
        <Button type="button" variant="ghost" size="sm" disabled={pending} onClick={onCancel}>
          Annuler
        </Button>
        <Button type="submit" variant="destructive" size="sm" disabled={!matches || pending}>
          {confirmLabel}
        </Button>
      </div>
    </form>
  );
}
