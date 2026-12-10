import { useMemo } from "react";

/**
 * A temporary address for a picture held in memory. Never revoked: React may
 * run effects twice and break a revoked address, and a 256 x 256 PNG is small.
 */
export function useObjectUrl(blob: Blob | null): string | null {
  return useMemo(() => (blob ? URL.createObjectURL(blob) : null), [blob]);
}
