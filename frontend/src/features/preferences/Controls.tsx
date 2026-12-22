import type { LucideIcon } from "lucide-react";
import { Switch } from "radix-ui";
import { useId, type ReactNode } from "react";

import { cn } from "@/lib/utils";

interface LabelProps {
  icon: LucideIcon;
  title: string;
  detail?: string;
}

export function Panel({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="min-w-0 overflow-hidden rounded-xl border bg-card px-4 shadow-sm sm:px-6">
      <h2 className="pt-5 text-lg font-semibold tracking-tight">{title}</h2>
      <div className="divide-y">{children}</div>
    </section>
  );
}

function Label({ icon: Icon, title, detail }: LabelProps) {
  return (
    <span className="flex min-w-0 items-center gap-3">
      <Icon aria-hidden className="size-[1.125rem] shrink-0 text-muted-foreground" />
      <span className="space-y-0.5">
        <span className="block text-sm font-medium">{title}</span>
        {detail && <span className="block text-xs leading-relaxed text-muted-foreground">{detail}</span>}
      </span>
    </span>
  );
}

export function Toggle({ checked, onChange, ...label }: LabelProps & {
  checked: boolean;
  onChange: (value: boolean) => void;
}) {
  return (
    <label className="flex cursor-pointer items-center justify-between gap-4 py-4">
      <Label {...label} />
      <Switch.Root
        aria-label={label.title}
        checked={checked}
        onCheckedChange={onChange}
        className="flex h-[1.45rem] w-[2.6rem] shrink-0 cursor-pointer items-center rounded-full bg-input-border p-[0.2rem] transition-colors data-[state=checked]:bg-primary-strong"
      >
        <Switch.Thumb className="size-[1.05rem] rounded-full bg-white shadow-sm transition-transform data-[state=checked]:translate-x-[1.15rem] data-[state=checked]:bg-primary-foreground" />
      </Switch.Root>
    </label>
  );
}

export function Choice<T extends string | number>({ options, value, onChange, ...label }: LabelProps & {
  options: readonly (readonly [T, string])[];
  value: T;
  onChange: (value: T) => void;
}) {
  const name = useId();
  return (
    <div className="flex flex-col items-start justify-between gap-3 py-4 sm:flex-row sm:flex-wrap sm:items-center">
      <Label {...label} />
      <div role="radiogroup" aria-label={label.title} className="flex w-fit max-w-full flex-wrap gap-1 rounded-lg border bg-background/70 p-1">
        {options.map(([id, text]) => (
          <label key={id} className={cn(
            "cursor-pointer rounded-md px-2.5 py-1.5 text-center text-xs font-medium transition-colors has-focus-visible:outline-2 has-focus-visible:outline-ring sm:px-3 sm:text-sm",
            value === id ? "bg-primary/15 text-primary ring-1 ring-primary/40" : "text-muted-foreground hover:text-foreground",
          )}>
            <input type="radio" name={name} className="sr-only" checked={value === id} onChange={() => { onChange(id); }} />
            {text}
          </label>
        ))}
      </div>
    </div>
  );
}
