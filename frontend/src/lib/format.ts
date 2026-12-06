const LOCALE = "fr-FR";
const BYTE_UNITS = ["o", "Ko", "Mo", "Go", "To"] as const;

/** 34262474752 → "31,9 Go" (binary multiples, as Windows displays them). */
export function formatBytes(bytes: number): string {
  let value = bytes;
  let unit = 0;
  while (value >= 1024 && unit < BYTE_UNITS.length - 1) {
    value /= 1024;
    unit += 1;
  }
  const digits = unit === 0 || value >= 100 ? 0 : 1;
  const number = value.toLocaleString(LOCALE, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
  return `${number} ${BYTE_UNITS[unit] ?? "o"}`;
}

export function formatPercent(percent: number): string {
  return `${percent.toLocaleString(LOCALE, { maximumFractionDigits: 1 })} %`;
}

/** 3725 → "1 h 02 min"; 42 → "42 s". */
export function formatDuration(totalSeconds: number): string {
  const seconds = Math.floor(totalSeconds);
  const days = Math.floor(seconds / 86_400);
  const hours = Math.floor((seconds % 86_400) / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  if (days > 0) return `${String(days)} j ${String(hours)} h`;
  if (hours > 0) return `${String(hours)} h ${String(minutes).padStart(2, "0")} min`;
  if (minutes > 0) return `${String(minutes)} min`;
  return `${String(seconds)} s`;
}

export function formatTime(date: Date): string {
  return date.toLocaleTimeString(LOCALE, { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

/** 04:00, without seconds. */
export function formatHourMinute(date: Date): string {
  return date.toLocaleTimeString(LOCALE, { hour: "2-digit", minute: "2-digit" });
}

/** A countdown: 245 → "4 min 05 s"; 28 → "28 s". */
export function formatCountdown(totalSeconds: number): string {
  const seconds = Math.max(0, Math.ceil(totalSeconds));
  const minutes = Math.floor(seconds / 60);
  if (minutes === 0) return `${String(seconds)} s`;
  return `${String(minutes)} min ${String(seconds % 60).padStart(2, "0")} s`;
}

export function formatDateTime(date: Date): string {
  return date.toLocaleString(LOCALE, { dateStyle: "short", timeStyle: "short" });
}

/** 4096 → "4,0 Go"; 512 → "512 Mo". */
export function formatMegabytes(megabytes: number): string {
  return formatBytes(megabytes * 1024 * 1024);
}

export function formatDate(date: Date): string {
  return date.toLocaleDateString(LOCALE, { dateStyle: "short" });
}
