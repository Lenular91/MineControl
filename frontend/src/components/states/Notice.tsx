import { CheckCircle2, Info, OctagonAlert, TriangleAlert, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import { TONE_SURFACE, TONE_TEXT, type Tone } from "@/lib/tones";
import { cn } from "@/lib/utils";

const ICONS: Record<Tone, LucideIcon> = {
  info: Info,
  success: CheckCircle2,
  warning: TriangleAlert,
  danger: OctagonAlert,
};

interface NoticeProps {
  children: ReactNode;
  /** "warning": what the user must know before acting. */
  tone?: Tone;
  /** Buttons shown at the end of the line. */
  actions?: ReactNode;
  className?: string;
}

/** A short note above a section's content, in a status tone. */
export function Notice({ children, tone = "info", actions, className }: NoticeProps) {
  const Icon = ICONS[tone];
  return (
    <div
      className={cn("flex flex-wrap items-start gap-2 rounded-md border p-3 text-sm", TONE_SURFACE[tone], className)}
      role="status"
    >
      <Icon className={cn("mt-0.5 size-4 shrink-0", TONE_TEXT[tone])} aria-hidden />
      <div className="min-w-0 flex-1">{children}</div>
      {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}
