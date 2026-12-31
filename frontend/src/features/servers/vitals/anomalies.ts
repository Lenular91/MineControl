import type { Anomaly, AnomalyCode } from "@/api/queries";
import type { TabId } from "@/features/servers/serverTabs";
import { formatBytes } from "@/lib/format";

import { formatMs } from "./vitals";

interface Explanation {
  title: string;
  text: (anomaly: Anomaly) => string;
  action: string;
  link?: { tab: TabId; label: string };
}

const count = (anomaly: Anomaly) => String(anomaly.number ?? "");
const several = (anomaly: Anomaly) => ((anomaly.number ?? 0) > 1 ? "s" : "");

/** What MineControl found, and what to do about it. */
export const ANOMALIES: Record<AnomalyCode, Explanation> = {
  update_unfinished: {
    title: "Une mise à jour n’est pas terminée",
    text: () => "Elle a été interrompue, et un fichier empêche encore MineControl de la terminer ou de l’annuler.",
    action: "Fermez les programmes qui utilisent le dossier du serveur, puis redémarrez MineControl. Rien n’est perdu.",
  },
  failed_after_update: {
    title: "Le serveur s’est arrêté juste après une mise à jour",
    text: (anomaly) => `La version ${count(anomaly)} des mini-jeux est toujours là : vous pouvez y revenir.`,
    action: "Arrêtez le serveur, puis utilisez « Revenir à la version précédente » plus bas.",
  },
  points_paused: {
    title: "Les parties ne donnent pas de points",
    text: () => "MineControl n’arrive pas à lire les arènes, et ne veut pas donner les points au mauvais jeu.",
    action: "Redémarrez le serveur, ou mettez les mini-jeux à jour.",
    link: { tab: "soiree", label: "Ouvrir la soirée" },
  },
  plugin_missing: {
    title: "Un plugin a disparu",
    text: (anomaly) => `${anomaly.names.join(", ")} : ce que MineControl avait installé n’est plus dans le dossier du serveur.`,
    action: "Réinstallez-le depuis le catalogue.",
    link: { tab: "plugins", label: "Ouvrir les plugins" },
  },
  crashes: {
    title: "Arrêt inattendu",
    text: (anomaly) => `Le serveur s’est arrêté tout seul ${count(anomaly)} fois depuis 24 heures.`,
    action: "Le message en haut de la page donne la cause quand MineControl l’a trouvée.",
  },
  disk_low: {
    title: "Le disque est presque plein",
    text: (anomaly) => `Il reste ${formatBytes(anomaly.number ?? 0)}. Sans place, le monde ne peut plus être enregistré.`,
    action: "Libérez de l’espace, ou supprimez d’anciennes sauvegardes.",
    link: { tab: "sauvegardes", label: "Ouvrir les sauvegardes" },
  },
  heap_full: {
    title: "La mémoire de Java est presque pleine",
    text: (anomaly) => `Même après un nettoyage, ${formatBytes(anomaly.number ?? 0)} restent occupés.`,
    action: "Donnez plus de mémoire maximale au serveur, ou retirez des plugins.",
    link: { tab: "reglages", label: "Ouvrir les réglages" },
  },
  slowdowns: {
    title: "Le serveur ralentit souvent",
    text: (anomaly) => `${count(anomaly)} ralentissement${several(anomaly)} depuis une heure.`,
    action: "Regardez plus bas ce qui se passait à ces moments-là.",
  },
  long_pauses: {
    title: "Le nettoyage de la mémoire bloque le jeu",
    text: (anomaly) => `Java a arrêté le jeu pendant ${formatMs(anomaly.number ?? 0)} pour nettoyer sa mémoire.`,
    action: "Un peu plus de mémoire maximale espace ces nettoyages.",
    link: { tab: "reglages", label: "Ouvrir les réglages" },
  },
  update_undone: {
    title: "La dernière mise à jour des mini-jeux a été annulée",
    text: (anomaly) => `La version ${count(anomaly)} n’a pas pu être installée : tous les fichiers sont revenus comme avant.`,
    action: "Vous pouvez la relancer depuis la soirée.",
    link: { tab: "soiree", label: "Ouvrir la soirée" },
  },
  minigames_outdated: {
    title: "Une mise à jour des mini-jeux est disponible",
    text: (anomaly) => `MineControl apporte la version ${count(anomaly)}.`,
    action: "Arrêtez le serveur, puis lancez-la depuis la soirée.",
    link: { tab: "soiree", label: "Ouvrir la soirée" },
  },
};
