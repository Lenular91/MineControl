import { useId } from "react";

/** An id usable in `url(#…)`: React's own ids hold characters CSS rejects. */
export function useSvgId(): string {
  return `g${useId().replace(/[^a-zA-Z0-9_-]/g, "")}`;
}
