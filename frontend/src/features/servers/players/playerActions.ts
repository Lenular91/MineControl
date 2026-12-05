import type { PlayerActionName, PlayerActionResult, ServerPlayers } from "@/api/queries";
import { formatDate } from "@/lib/format";

/** Same rules as the backend: the server refuses anything else. */
const PLAYER_NAME = /^[A-Za-z0-9_]{1,16}$/;
const IPV4 = /^(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(\.(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3}$/;
export const MAX_REASON_LENGTH = 200;

export function playerNameError(value: string): string | null {
  return PLAYER_NAME.test(value.trim()) ? null : "1 à 16 lettres, chiffres ou tirets bas (_).";
}

export function ipError(value: string): string | null {
  return IPV4.test(value.trim()) ? null : "Une adresse IPv4, par exemple 203.0.113.7.";
}

/** What the answer means: seen in Minecraft's files, or only sent. */
export function resultMessage(action: PlayerActionName, result: PlayerActionResult): string {
  if (result.applied) return "Modification enregistrée par le serveur.";
  if (action === "kick") return "Expulsion envoyée au serveur.";
  return "Commande envoyée, mais la modification n'apparaît pas encore : consultez la console.";
}

export type Ban = ServerPlayers["banned_players"][number];

/** "Grief · le 05/12/2026 · définitif" */
export function banDetail(ban: Ban): string {
  const parts = [ban.reason ?? "Sans raison"];
  if (ban.created) parts.push(`le ${formatDate(new Date(ban.created))}`);
  parts.push(ban.expires ? `jusqu'au ${formatDate(new Date(ban.expires))}` : "définitif");
  return parts.join(" · ");
}
