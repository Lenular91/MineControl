import { useId, useState } from "react";

import { ConfirmDialog } from "@/components/feedback/ConfirmDialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

interface ConfirmByNameProps {
  /** The dialog's heading, e.g. "Confirmer la suppression". */
  title: string;
  name: string;
  children: React.ReactNode;
  confirmLabel: string;
  pending: boolean;
  failure?: { title: string; error: unknown } | null | undefined;
  onConfirm: (typed: string) => void;
  onCancel: () => void;
}

/** A destructive action, confirmed by typing the server's name. */
export function ConfirmByName({ name, children, onConfirm, ...dialog }: ConfirmByNameProps) {
  const id = useId();
  const [typed, setTyped] = useState("");
  // Same comparison as the backend: trimmed, case ignored.
  const matches = typed.trim().toLocaleLowerCase("fr-FR") === name.toLocaleLowerCase("fr-FR");

  return (
    <ConfirmDialog
      {...dialog}
      confirmDisabled={!matches}
      onConfirm={() => {
        onConfirm(typed);
      }}
      fields={
        <div className="space-y-2">
          <Label htmlFor={id} className="font-normal">
            Tapez « {name} » pour confirmer
          </Label>
          <Input
            id={id}
            value={typed}
            autoComplete="off"
            onChange={(event) => {
              setTyped(event.target.value);
            }}
          />
        </div>
      }
    >
      {children}
    </ConfirmDialog>
  );
}
