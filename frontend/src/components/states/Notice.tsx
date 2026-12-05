import { Info } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/** A short note above a section's content; "warning" for what the user must know before acting. */
export function Notice({ children, tone = "info" }: { children: ReactNode; tone?: "info" | "warning" }) {
  return (
    <p
      className={cn(
        "flex items-start gap-2 rounded-md border p-3 text-sm",
        tone === "warning" ? "border-amber-500/40 bg-amber-500/10" : "text-muted-foreground",
      )}
      role="status"
    >
      <Info className="mt-0.5 size-4 shrink-0" aria-hidden />
      <span>{children}</span>
    </p>
  );
}
