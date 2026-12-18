import type { ServerItem } from "@/api/queries";
import { formatMegabytes, formatTime } from "@/lib/format";
import { DIFFICULTY_LABELS, GAMEMODE_LABELS, JVM_PROFILE_LABELS, softwareLabel } from "@/lib/labels";

/** Shared by the server list and the detail header. */
export function serverFacts(server: ServerItem) {
  const software = `${softwareLabel(server)} ${server.minecraft_version}${
    server.software_build ? ` (build ${String(server.software_build)})` : ""
  }`;
  const config: [string, string][] = [
    ["Mémoire", `${formatMegabytes(server.memory_min_mb)} – ${formatMegabytes(server.memory_max_mb)}`],
    ["Joueurs max", String(server.max_players)],
    ["Mode", `${GAMEMODE_LABELS[server.gamemode]} · ${DIFFICULTY_LABELS[server.difficulty]}`],
    ["Java", `${String(server.java_major)} · options ${JVM_PROFILE_LABELS[server.jvm_profile].toLowerCase()}`],
  ];
  const activity: [string, string][] = [];
  const { reliability } = server;
  if (reliability.daily_restart_time) activity.push(["Redémarrage", `Chaque jour à ${reliability.daily_restart_time}`]);
  if (reliability.restart_on_crash) activity.push(["Si plantage", "Relancé"]);
  if (reliability.start_with_app) activity.push(["Démarrage", "Avec MineControl"]);
  const process = server.process;
  if (process) {
    activity.push(
      ["Processus", `PID ${String(process.pid)}`],
      [
        process.ready_at ? "Prêt depuis" : "Lancé à",
        formatTime(new Date(process.ready_at ?? process.started_at)),
      ],
    );
  }
  return { software, config, activity };
}
