import type { BackupItem, BackupJob, ServerItem } from "@/api/queries";

export const KIND_LABELS: Record<BackupItem["kind"], string> = {
  manual: "Manuelle",
  automatic: "Automatique",
  pre_restore: "Avant restauration",
};

export const PHASE_LABELS: Record<BackupJob["phase"], string> = {
  queued: "En attente…",
  saving: "Enregistrement des mondes par le serveur…",
  archiving: "Copie des fichiers…",
  restoring: "Remise en place des fichiers…",
  done: "Terminée",
  failed: "Échec",
  cancelled: "Interrompue",
};

export const INTERVALS = [1, 6, 12, 24] as const;
export const MAX_KEPT = 50;

export function isActive(job: BackupJob | null | undefined): boolean {
  return job != null && (["queued", "saving", "archiving", "restoring"] as const).some((phase) => phase === job.phase);
}

/** 0 to 100, or undefined while the total is not known yet. */
export function jobPercent(job: BackupJob): number | undefined {
  if (job.total_bytes <= 0) return undefined;
  return Math.min(100, Math.round((job.done_bytes / job.total_bytes) * 100));
}

/** Why a backup cannot be made right now, or null. */
export function backupBlocker(server: ServerItem, job: BackupJob | null | undefined): string | null {
  if (isActive(job)) return "Une opération est déjà en cours.";
  if (server.install_state !== "installed") return "Les fichiers du serveur ne sont pas installés.";
  switch (server.status) {
    case "starting":
      return "Attendez que le serveur soit prêt.";
    case "stopping":
      return "Le serveur est en train de s'arrêter.";
    case "orphaned":
      return "Arrêtez d'abord ce serveur : MineControl n'a plus sa console.";
    default:
      return null;
  }
}

/** Why a restore is not possible right now, or null. */
export function restoreBlocker(server: ServerItem, job: BackupJob | null | undefined): string | null {
  if (isActive(job)) return "Une opération est déjà en cours.";
  if (server.status !== "stopped") return "Arrêtez d'abord le serveur pour restaurer une sauvegarde.";
  return null;
}
