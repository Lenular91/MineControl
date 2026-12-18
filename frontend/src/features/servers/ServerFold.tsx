import { ChevronDown } from "lucide-react";
import { useId, useState, type ReactNode } from "react";

import { cn } from "@/lib/utils";

/** On small screens the summary opens the details. Resizing keeps their state. */
export function ServerFold({ summary, children }: { summary: ReactNode; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  return (
    <>
      <button
        type="button"
        aria-expanded={open}
        aria-controls={id}
        onClick={() => { setOpen(!open); }}
        className="flex min-h-11 w-full cursor-pointer items-center justify-between gap-2 rounded-lg px-4 py-2 text-sm font-medium hover:bg-muted focus-visible:-outline-offset-2 @min-[54rem]/server:hidden"
      >
        {summary}
        <ChevronDown aria-hidden className={cn("size-4 shrink-0 text-muted-foreground", open && "rotate-180")} />
      </button>
      <div id={id} className={open ? undefined : "hidden @min-[54rem]/server:block"}>{children}</div>
    </>
  );
}
