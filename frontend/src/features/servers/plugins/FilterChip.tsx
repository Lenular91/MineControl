import type { ReactNode } from "react";

import { Button } from "@/components/ui/button";

/** A toggle in a row of filters: one is pressed at a time, in the solid accent. */
export function FilterChip({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <Button
      type="button"
      size="xs"
      variant={active ? "default" : "outline"}
      className="rounded-full border px-3"
      aria-pressed={active}
      onClick={onClick}
    >
      {children}
    </Button>
  );
}
