import { useSyncExternalStore } from "react";

import type { ServerItem } from "@/api/queries";
import { themes, type Theme } from "@/features/preferences/preferences";

const PREFIX = "minecontrol.library.v1.";
export const CATEGORY_LIMIT = 32;
type Photo = `data:image/jpeg;base64,${string}`;
export type Cover = Theme | Photo | null;

interface Entry {
  favorite: boolean;
  category: string;
  cover: Cover;
  visited: number;
}

const blank: Entry = { favorite: false, category: "", cover: null, visited: 0 };
type Library = ReadonlyMap<string, Entry>;

export function entryFor(library: Library, id: string) {
  return library.get(id) ?? blank;
}

export function coverSource(cover: Cover, theme: Theme) {
  return cover?.startsWith("data:") ? cover : `/themes/${cover ?? theme}.png`;
}

function isPhoto(value: string): value is Photo {
  return value.length <= 240_000 && /^data:image\/jpeg;base64,\/9j\/[a-zA-Z0-9+/]+={0,2}$/u.test(value);
}

function decode(raw: string | null): Entry {
  if (!raw) return blank;
  try {
    const data: unknown = JSON.parse(raw);
    if (!data || typeof data !== "object") return blank;
    const { favorite, category, cover, visited } = data as Record<string, unknown>;
    return {
      favorite: favorite === true,
      category: typeof category === "string" ? category.trim().slice(0, CATEGORY_LIMIT) : "",
      cover: typeof cover === "string" && (Object.hasOwn(themes, cover) || isPhoto(cover))
        ? cover as Cover : null,
      visited: typeof visited === "number" && Number.isSafeInteger(visited) && visited > 0 && visited <= 8.64e15
        ? visited : 0,
    };
  } catch {
    return blank;
  }
}

// One record per server. A new picture never rewrites another server's settings.
function load(): Library {
  const entries = new Map<string, Entry>();
  try {
    for (let i = 0; i < localStorage.length; i++) {
      const key = localStorage.key(i);
      if (key?.startsWith(PREFIX)) entries.set(key.slice(PREFIX.length), decode(localStorage.getItem(key)));
    }
  } catch {
    // Browsers can disallow persistent storage.
  }
  return entries;
}

let library = load();
const listeners = new Set<() => void>();

function publish(next: Library) {
  library = next;
  listeners.forEach((listener) => { listener(); });
}

window.addEventListener("storage", (event) => {
  if (event.key === null || event.key.startsWith(PREFIX)) publish(load());
});

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}

export function useLibrary() {
  return useSyncExternalStore(subscribe, () => library);
}

export function editEntry(id: string, changes: Partial<Entry>): boolean {
  try {
    // Another tab may already have written a change before its storage event arrives.
    const entry = { ...decode(localStorage.getItem(PREFIX + id)), ...changes };
    localStorage.setItem(PREFIX + id, JSON.stringify(entry));
    publish(new Map(library).set(id, entry));
  } catch {
    // Keep the previous record and the user's draft if the browser is full.
    return false;
  }
  return true;
}

export function forgetServer(id: string) {
  const next = new Map(library);
  next.delete(id);
  try {
    localStorage.removeItem(PREFIX + id);
  } catch {
    // The server was already deleted. Its id cannot match a new server.
  }
  publish(next);
}

export function clearLibrary(): boolean {
  try {
    for (const id of library.keys()) localStorage.removeItem(PREFIX + id);
  } catch {
    publish(load());
    return false;
  }
  publish(new Map());
  return true;
}

export function byRecent(library: Library) {
  return (a: ServerItem, b: ServerItem) => entryFor(library, b.id).visited - entryFor(library, a.id).visited;
}

export function byFavorite(library: Library) {
  return (a: ServerItem, b: ServerItem) =>
    Number(entryFor(library, b.id).favorite) - Number(entryFor(library, a.id).favorite);
}

// Only keep a scaled, centre-cropped JPEG. No path, metadata, original file or external URL.
export async function makeCover(file: File): Promise<Photo> {
  if (!["image/png", "image/jpeg", "image/webp"].includes(file.type) || file.size > 8 * 1024 ** 2) {
    throw new Error("Choisissez une image PNG, JPEG ou WebP de 8 Mo maximum.");
  }
  const bitmap = await createImageBitmap(file).catch(() => {
    throw new Error("Image illisible. Essayez un autre fichier.");
  });
  try {
    const canvas = document.createElement("canvas");
    canvas.width = 1200;
    canvas.height = 400;
    const ctx = canvas.getContext("2d");
    if (!ctx) throw new Error("Ce navigateur ne permet pas de préparer l’image.");
    const scale = Math.max(canvas.width / bitmap.width, canvas.height / bitmap.height);
    const w = bitmap.width * scale;
    const h = bitmap.height * scale;
    ctx.drawImage(bitmap, (canvas.width - w) / 2, (canvas.height - h) / 2, w, h);
    for (const quality of [0.85, 0.65, 0.45]) {
      const photo = canvas.toDataURL("image/jpeg", quality);
      if (isPhoto(photo)) return photo;
    }
    throw new Error("Image trop détaillée. Choisissez une image plus simple.");
  } finally {
    bitmap.close();
  }
}
