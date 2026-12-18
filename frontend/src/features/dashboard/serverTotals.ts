import type { ServerItem } from "@/api/queries";

/**
 * What all the servers use together, from the last measure of each running
 * process (`/servers`). Only measured processes count: nothing is guessed.
 */
export interface ServerTotals {
  total: number;
  active: number; // servers with a process
  measured: number; // active servers with a measure
  cpuUnknown: number; // a process can report memory before its first CPU sample
  cpuPercent: number; // share of the whole machine
  memoryBytes: number;
  players: number;
  playersEstimated: boolean; // at least one count comes from a console
  playersUnknown: number; // active servers whose players are unknown
}

export function serverTotals(servers: readonly ServerItem[]): ServerTotals {
  const totals: ServerTotals = {
    total: servers.length,
    active: 0,
    measured: 0,
    cpuUnknown: 0,
    cpuPercent: 0,
    memoryBytes: 0,
    players: 0,
    playersEstimated: false,
    playersUnknown: 0,
  };
  for (const server of servers) {
    if (!server.process) continue;
    totals.active += 1;
    const metrics = server.process.metrics;
    if (!metrics) {
      totals.cpuUnknown += 1;
      totals.playersUnknown += 1;
      continue;
    }
    totals.measured += 1;
    if (metrics.cpu_percent === null) {
      totals.cpuUnknown += 1;
    } else {
      totals.cpuPercent += metrics.cpu_percent;
    }
    totals.memoryBytes += metrics.memory_bytes;
    if (metrics.players_online === null) {
      totals.playersUnknown += 1;
    } else {
      totals.players += metrics.players_online;
      if (metrics.players_source === "console") totals.playersEstimated = true;
    }
  }
  return totals;
}
