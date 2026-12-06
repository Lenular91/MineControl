/**
 * Notifications: short messages that appear in a corner, then go away.
 *
 * Only for what the user would otherwise miss: an action that ends in the
 * background (a server is ready), or one that leaves the page (a server was
 * deleted). Errors stay where they happened, next to what failed; a
 * notification is never the only place an error is shown.
 *
 * A small store outside React, so that the API layer can notify without a
 * component: <Toaster> shows what it holds.
 */
import { useSyncExternalStore } from "react";

import type { Tone } from "@/lib/tones";

export interface Notification {
  id: number;
  title: string;
  description?: string | undefined;
  tone: Tone;
}

/** More at once would hide the page: the oldest go first. */
const MAX_SHOWN = 3;

let notifications: readonly Notification[] = [];
let nextId = 1;
const listeners = new Set<() => void>();

function emit(next: readonly Notification[]) {
  notifications = next;
  for (const listener of listeners) listener();
}

export function notify({ title, description, tone = "success" }: Omit<Notification, "id" | "tone"> & { tone?: Tone }) {
  emit([...notifications, { id: nextId++, title, description, tone }].slice(-MAX_SHOWN));
}

export function dismiss(id: number) {
  emit(notifications.filter((item) => item.id !== id));
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function useNotifications(): readonly Notification[] {
  return useSyncExternalStore(subscribe, () => notifications);
}
