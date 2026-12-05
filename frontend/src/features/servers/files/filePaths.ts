import type { FileEntry } from "@/api/queries";

/** At the top of the server folder: changed only through their own screens. */
const PROTECTED = new Set(["server.jar", "eula.txt", "server.properties"]);
const RESERVED = /^(con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³])$/i;
// Same rule as the backend: Windows-forbidden characters and control characters.
// eslint-disable-next-line no-control-regex
const FORBIDDEN = /[<>:"/\\|?*\x00-\x1f]/;

export function isProtected(entry: Pick<FileEntry, "path" | "name">): boolean {
  return !entry.path.includes("/") && PROTECTED.has(entry.name.toLowerCase());
}

export function parentOf(path: string): string {
  const index = path.lastIndexOf("/");
  return index < 0 ? "" : path.slice(0, index);
}

export function joinPath(folder: string, name: string): string {
  return folder === "" ? name : `${folder}/${name}`;
}

/** The folders leading to ``path``, the server folder first. */
export function crumbs(path: string): { name: string; path: string }[] {
  const parts = path === "" ? [] : path.split("/");
  return [
    { name: "Serveur", path: "" },
    ...parts.map((name, index) => ({ name, path: parts.slice(0, index + 1).join("/") })),
  ];
}

/** Why a file or folder name is refused on Windows, or null. Mirrors the backend. */
export function nameError(name: string): string | null {
  if (name === "" || name === "." || name === "..") return "Saisissez un nom.";
  if (name.length > 255) return "255 caractères au plus.";
  if (FORBIDDEN.test(name)) return 'Pas de caractère < > : " / \\ | ? *.';
  if (name.endsWith(".") || name.endsWith(" ")) return "Pas de point ni d'espace à la fin.";
  if (RESERVED.test((name.split(".")[0] ?? "").trimEnd())) return "Nom réservé par Windows.";
  return null;
}
