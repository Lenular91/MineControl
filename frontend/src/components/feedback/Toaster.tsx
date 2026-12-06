import { X } from "lucide-react";
import { Toast } from "radix-ui";

import { dismiss, useNotifications } from "@/lib/notify";
import { TONE_ICON, TONE_TEXT } from "@/lib/tones";
import { cn } from "@/lib/utils";

/** How long a notification stays: paused while hovered or focused. */
const DURATION_MS = 6_000;

/**
 * Where notifications appear: bottom right, above everything. Read out by
 * screen readers; F8 moves the focus to them.
 */
export function Toaster() {
  const items = useNotifications();
  return (
    <Toast.Provider duration={DURATION_MS} label="Notification" swipeDirection="right">
      {items.map((item) => {
        const Icon = TONE_ICON[item.tone];
        return (
          <Toast.Root
            key={item.id}
            type={item.tone === "success" || item.tone === "info" ? "background" : "foreground"}
            onOpenChange={(open) => {
              if (!open) dismiss(item.id);
            }}
            className={cn(
              "flex items-start gap-3 rounded-lg border bg-popover p-4 text-popover-foreground shadow-lg",
              item.tone === "warning" && "border-warning/50",
              item.tone === "danger" && "border-destructive/60",
              "data-[state=open]:motion-safe:animate-in data-[state=open]:motion-safe:slide-in-from-right-4",
              "data-[swipe=move]:translate-x-(--radix-toast-swipe-move-x) data-[swipe=end]:hidden",
            )}
          >
            <Icon className={cn("mt-0.5 size-4 shrink-0", TONE_TEXT[item.tone])} aria-hidden />
            <div className="min-w-0 flex-1 space-y-1">
              <Toast.Title className="text-sm font-medium">{item.title}</Toast.Title>
              {item.description && (
                <Toast.Description className="text-sm text-muted-foreground">{item.description}</Toast.Description>
              )}
            </div>
            <Toast.Close
              aria-label="Fermer"
              className="-m-1 rounded-sm p-1 text-muted-foreground hover:text-foreground focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none"
            >
              <X className="size-4" aria-hidden />
            </Toast.Close>
          </Toast.Root>
        );
      })}
      <Toast.Viewport
        label="Notifications ({hotkey})"
        className="fixed right-0 bottom-0 z-50 flex w-full max-w-sm flex-col gap-2 p-4 outline-none"
      />
    </Toast.Provider>
  );
}
