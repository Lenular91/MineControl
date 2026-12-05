import type { PropertiesRequest, PropertyItem } from "@/api/queries";

/** Changes not saved yet: new values (keys may be new) and keys to delete. */
export interface Draft {
  values: Readonly<Record<string, string>>;
  removed: readonly string[];
}

export const EMPTY_DRAFT: Draft = { values: {}, removed: [] };

const KEY_PATTERN = /^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$/;
const MANAGED_KEYS = new Set(["server-port", "max-players", "gamemode", "difficulty", "motd"]);
const MANAGEMENT_PREFIX = "management-server-";
export const MAX_VALUE_LENGTH = 1000;

// Same rule as the backend (str.isprintable): no control or separator character but the space.
const CONTROL = /(?! )[\p{C}\p{Z}]/u;

export function isManagedKey(key: string): boolean {
  return MANAGED_KEYS.has(key) || key.startsWith(MANAGEMENT_PREFIX);
}

/** The value shown in a field: the draft's, else the file's ("" for a secret). */
export function currentValue(item: PropertyItem, draft: Draft): string {
  return draft.values[item.key] ?? item.value ?? "";
}

/** Why a value cannot be saved, or null. Mirrors the backend's checks. */
export function valueError(item: Pick<PropertyItem, "kind" | "minimum" | "maximum"> | undefined, value: string): string | null {
  if (value.length > MAX_VALUE_LENGTH) return `${String(MAX_VALUE_LENGTH)} caractères au plus.`;
  if (CONTROL.test(value)) return "Pas de retour à la ligne ni de caractère de contrôle.";
  if (item?.kind === "integer") {
    if (!/^-?[0-9]{1,10}$/.test(value)) return "Un nombre entier.";
    const number = Number(value);
    if (item.minimum !== null && number < item.minimum) return `Au moins ${String(item.minimum)}.`;
    if (item.maximum !== null && number > item.maximum) return `Au plus ${String(item.maximum)}.`;
  }
  if (item?.kind === "boolean" && value !== "true" && value !== "false") return "true ou false.";
  return null;
}

/** Why a new key cannot be added, or null. */
export function keyError(key: string, taken: ReadonlySet<string>): string | null {
  if (key === "") return "Saisissez un nom.";
  if (!KEY_PATTERN.test(key)) return "Lettres, chiffres, points, tirets et tirets bas uniquement.";
  if (isManagedKey(key)) return "Ce réglage est géré par MineControl.";
  if (taken.has(key)) return "Ce réglage existe déjà.";
  return null;
}

/** What to send: only values that differ from the file. An empty secret means "unchanged". */
export function buildRequest(items: readonly PropertyItem[], draft: Draft): Required<PropertiesRequest> {
  const byKey = new Map(items.map((item) => [item.key, item]));
  const changes: Record<string, string> = {};
  for (const [key, value] of Object.entries(draft.values)) {
    if (draft.removed.includes(key)) continue;
    const item = byKey.get(key);
    if (item === undefined) changes[key] = value;
    else if (item.kind === "secret" ? value !== "" : value !== item.value) changes[key] = value;
  }
  return { changes, remove: draft.removed.filter((key) => byKey.has(key)) };
}

export function changeCount(request: Required<PropertiesRequest>): number {
  return Object.keys(request.changes).length + request.remove.length;
}

/** The first invalid value of the draft, with its key, or null. */
export function draftError(items: readonly PropertyItem[], draft: Draft): string | null {
  const byKey = new Map(items.map((item) => [item.key, item]));
  for (const [key, value] of Object.entries(draft.values)) {
    if (draft.removed.includes(key)) continue;
    if (valueError(byKey.get(key), value) !== null) return key;
  }
  return null;
}
