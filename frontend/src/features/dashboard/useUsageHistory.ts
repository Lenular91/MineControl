import { useState } from "react";

import type { SystemInfo } from "@/api/queries";

export interface UsageSample {
  /** Epoch milliseconds of the backend measurement. */
  time: number;
  cpu: number;
  memory: number;
}

/** About five minutes at the 3-second refresh interval. */
export const MAX_SAMPLES = 100;

/**
 * Accumulates real measurements received while the page is open. Nothing is
 * stored server-side yet, so the history starts empty on every visit.
 */
export function useUsageHistory(system: SystemInfo | undefined): UsageSample[] {
  const [history, setHistory] = useState<UsageSample[]>([]);
  const [lastCollectedAt, setLastCollectedAt] = useState<string | null>(null);

  // Adjusting state while rendering (React-recommended over an effect).
  if (system && system.collected_at !== lastCollectedAt) {
    setLastCollectedAt(system.collected_at);
    const sample: UsageSample = {
      time: Date.parse(system.collected_at),
      cpu: system.cpu.usage_percent,
      memory: system.memory.usage_percent,
    };
    setHistory((previous) => [...previous, sample].slice(-MAX_SAMPLES));
  }

  return history;
}
