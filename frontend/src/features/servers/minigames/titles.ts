import type { components } from "@/api/schema";
import { isPlayerName } from "@/lib/players";

export type Titles = components["schemas"]["TitlesRequest"];

const MAX_ADMINS = 10; // as the backend

/** With one more admin; null when this name cannot be added. */
export function withAdmin(titles: Titles, name: string): Titles | null {
  const taken = [titles.founder, ...titles.admins].some((item) => item?.toLowerCase() === name.toLowerCase());
  if (taken || !isPlayerName(name) || titles.admins.length >= MAX_ADMINS) return null;
  return { ...titles, admins: [...titles.admins, name] };
}

/** What keeps the titles from being saved; null when nothing does. */
export function titlesProblem({ founder, admins }: Titles): string | null {
  if (founder === null) return null;
  if (!isPlayerName(founder)) return "Le pseudo du fondateur compte 3 à 16 lettres, chiffres ou traits de soulignement.";
  if (admins.some((name) => name.toLowerCase() === founder.toLowerCase())) {
    return "Un joueur porte un seul titre : retirez-le d’abord des admins.";
  }
  return null;
}
