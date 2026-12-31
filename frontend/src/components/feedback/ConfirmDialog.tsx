import { TriangleAlert } from "lucide-react";
import { AlertDialog } from "radix-ui";
import { useState, type ReactNode } from "react";

import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";

interface ConfirmDialogProps {
  /** The dialog's heading and accessible name, e.g. "Confirmer la suppression". */
  title: string;
  /** What will happen: read out when the dialog opens. */
  children?: ReactNode;
  /** A field the confirmation needs, below the text. */
  fields?: ReactNode;
  confirmLabel: string;
  pending: boolean;
  /** A field must be filled first: the name of the server, for instance. */
  confirmDisabled?: boolean;
  /** Why the last attempt failed, shown inside: the page behind is covered. */
  failure?: { title: string; error: unknown } | null | undefined;
  onConfirm: () => void;
  onCancel: () => void;
}

/**
 * A destructive action, confirmed in a dialog over the page. Open while
 * mounted: render it only when the user asked for the action.
 *
 * Clicking outside does not close it; Escape and "Annuler" do, except while
 * the action is being sent. The focus goes to the first field, otherwise to
 * "Annuler": Enter alone never destroys anything.
 */
export function ConfirmDialog({
  title,
  children,
  fields,
  confirmLabel,
  pending,
  confirmDisabled = false,
  failure,
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  // No Radix trigger here: give the focus back to what had it, if still there.
  const [returnTo] = useState(() => document.activeElement);
  return (
    <AlertDialog.Root
      open
      onOpenChange={(open) => {
        if (!open && !pending) onCancel();
      }}
    >
      <AlertDialog.Portal>
        <AlertDialog.Overlay className="fixed inset-0 z-50 bg-black/60 backdrop-blur-[2px] data-[state=open]:motion-safe:animate-in data-[state=open]:motion-safe:fade-in-0" />
        <AlertDialog.Content
          className="fixed top-1/2 left-1/2 z-50 w-[calc(100%-2rem)] max-w-md -translate-x-1/2 -translate-y-1/2 rounded-xl border border-destructive/40 bg-card p-5 text-card-foreground shadow-2xl outline-none data-[state=open]:motion-safe:animate-in data-[state=open]:motion-safe:zoom-in-95"
          // Without a text, the title says it all: no empty description.
          {...(children === undefined && { "aria-describedby": undefined })}
          onOpenAutoFocus={(event) => {
            const field = (event.currentTarget as HTMLElement).querySelector<HTMLElement>("input:not([type=checkbox])");
            if (field) {
              event.preventDefault();
              field.focus();
            }
          }}
          onCloseAutoFocus={(event) => {
            event.preventDefault();
            if (returnTo instanceof HTMLElement && returnTo.isConnected) returnTo.focus();
          }}
          onEscapeKeyDown={(event) => {
            if (pending) event.preventDefault();
          }}
        >
          <form
            className="space-y-4"
            onSubmit={(event) => {
              event.preventDefault();
              if (!confirmDisabled && !pending) onConfirm();
            }}
          >
            <div className="flex items-start gap-3">
              <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-destructive/15 text-destructive">
                <TriangleAlert className="size-4" aria-hidden />
              </span>
              <div className="min-w-0 flex-1 space-y-1">
                <AlertDialog.Title className="text-base font-semibold">{title}</AlertDialog.Title>
                {children !== undefined && (
                  <AlertDialog.Description asChild>
                    <div className="space-y-1 text-sm">{children}</div>
                  </AlertDialog.Description>
                )}
              </div>
            </div>
            {fields}
            {failure && <ErrorState title={failure.title} error={failure.error} />}
            <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
              <AlertDialog.Cancel asChild>
                <Button type="button" variant="ghost" disabled={pending}>
                  Annuler
                </Button>
              </AlertDialog.Cancel>
              <Button type="submit" variant="destructive" disabled={confirmDisabled || pending}>
                {confirmLabel}
              </Button>
            </div>
          </form>
        </AlertDialog.Content>
      </AlertDialog.Portal>
    </AlertDialog.Root>
  );
}
