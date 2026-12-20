import type { FkChoice } from "./form";

export const teamNames = ["Rouge", "Bleu", "Vert", "Jaune", "Violet", "Orange", "Cyan", "Rose", "Aqua", "Blanc"];

export const maps = [
  { id: "oldschool", name: "Fallen Kingdoms Oldschool", author: "Endorah", bases: 2, theme: "Noël · 3 v 3 · Java 26.3", url: "https://endorah.net/fallen-kingdoms-oldschool/" },
  { id: "flying", name: "Flying Island", author: "patfrance", bases: 2, theme: "Îles flottantes", url: "https://forum.minecraft-france.fr/threads/map-fallen-kingdoms-flying-island-2-equipes.30489/" },
  { id: "fk8", name: "Fallen Kingdoms VIII", author: "Endorah", bases: 3, theme: "Village enneigé", url: "https://endorah.net/fallen-kingdoms-viii/" },
  { id: "angel", name: "Angel Kingdoms", author: "ChatMaleOooow", bases: 4, side: 768, theme: "Île centrale · Java 1.8 ou 1.21.10", url: "https://www.planetminecraft.com/project/map-fallen-kingdoms-4-quipes-768-x-768/" },
  { id: "gfight", name: "GFight Invitational", author: "Endorah", bases: 5, theme: "Temple maya", url: "https://endorah.net/fk-gfight-invitational/" },
  { id: "fk10", name: "Fallen Kingdoms X", author: "Endorah", bases: 10, theme: "Village de Namek", url: "https://endorah.net/fallen-kingdoms-x/" },
];

export function supportsOldschool(version: string) {
  const [major = 0, minor = 0] = version.split(".").map(Number);
  return major > 26 || (major === 26 && minor >= 3);
}

export function namesOf(fk: FkChoice) {
  return fk.roster.split(/[\s,;]+/u).filter(Boolean);
}

export function lineup(fk: FkChoice) {
  const names = namesOf(fk);
  return Array.from({ length: fk.count }, (_, i) =>
    names.filter((_, n) => (fk.seats[n] ?? n % fk.count) === i));
}

export function rosterIssue(fk: FkChoice) {
  const names = namesOf(fk);
  if (fk.count > fk.expectedPlayers) return "Prévoyez au moins un joueur par équipe.";
  if (names.length > fk.expectedPlayers) return "La liste contient plus de joueurs que prévu.";
  if (fk.host) names.push(fk.host);
  if (names.some((name) => !/^[a-zA-Z0-9_]{3,16}$/.test(name))) return "Les pseudos doivent contenir 3 à 16 lettres, chiffres ou traits de soulignement.";
  if (new Set(names.map((name) => name.toLowerCase())).size !== names.length) return "Un pseudo apparaît deux fois ou le maître du jeu figure dans une équipe.";
  return "";
}

export function shuffledSeats(length: number, teams: number) {
  const slots = Array.from({ length }, (_, i) => i % teams);
  for (let i = length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [slots[i], slots[j]] = [slots[j] ?? j % teams, slots[i] ?? i % teams];
  }
  return slots;
}
