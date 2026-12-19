import { Ellipsis, FileArchive, Trash2 } from "lucide-react";
import { DropdownMenu } from "radix-ui";
import { useRef } from "react";

import { Button } from "@/components/ui/button";

type Selection = "export" | "delete";

export function MoreActions({ canExport, canDelete, busy, onSelect }: {
  canExport: boolean;
  canDelete: boolean;
  busy: boolean;
  onSelect: (selection: Selection) => void;
}) {
  const trigger = useRef<HTMLButtonElement>(null);
  const selection = useRef<Selection | null>(null);
  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger asChild>
        <Button ref={trigger} disabled={busy} size="icon" variant="outline" aria-label="Autres actions" title="Autres actions">
          <Ellipsis />
        </Button>
      </DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content align="end" sideOffset={6} collisionPadding={12}
          className="z-40 min-w-44 rounded-lg border bg-popover p-1 text-sm text-popover-foreground shadow-xl"
          onCloseAutoFocus={(event) => {
            // Close the menu before mounting the confirmation. It can then restore focus to the trigger.
            if (selection.current) {
              event.preventDefault();
              trigger.current?.focus();
              onSelect(selection.current);
              selection.current = null;
            }
          }}>
          {canExport && (
            <DropdownMenu.Item className="flex items-center gap-2 rounded-md p-2 outline-none data-highlighted:bg-muted"
              onSelect={() => { selection.current = "export"; }}>
              <FileArchive aria-hidden className="size-4" />Exporter
            </DropdownMenu.Item>
          )}
          {canDelete && (
            <DropdownMenu.Item className="flex items-center gap-2 rounded-md p-2 text-destructive outline-none data-highlighted:bg-destructive/10"
              onSelect={() => { selection.current = "delete"; }}>
              <Trash2 aria-hidden className="size-4" />Supprimer
            </DropdownMenu.Item>
          )}
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}
