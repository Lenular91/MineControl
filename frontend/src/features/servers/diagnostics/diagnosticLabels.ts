import type { DiagnosticFinding, FindingCode } from "@/api/queries";
import type { TabId } from "@/features/servers/serverTabs";

/** Where the user can act: a section of this server's page, or another page. */
export type FixLink = { kind: "tab"; tab: TabId; label: string } | { kind: "page"; to: string; label: string };

export interface Explanation {
  title: string;
  /** What happened, in plain words; ``subjects`` are what the server named. */
  text: (finding: DiagnosticFinding) => string;
  action: string;
  link?: FixLink;
}

function names(subjects: string[]): string {
  return subjects.length > 0 ? subjects.join(", ") : "un plugin";
}

export const EXPLANATIONS: Record<FindingCode, Explanation> = {
  out_of_memory: {
    title: "Mémoire insuffisante",
    text: (finding) =>
      `Java a manqué de mémoire${finding.subjects[0] ? ` (${finding.subjects[0]})` : ""} : le serveur ne peut pas continuer.`,
    action:
      "Donnez plus de mémoire maximale au serveur, ou baissez les distances d'affichage et de simulation.",
    link: { kind: "tab", tab: "reglages", label: "Ouvrir les réglages" },
  },
  port_in_use: {
    title: "Port déjà utilisé",
    text: () => "Un autre programme, ou un autre serveur Minecraft, utilise déjà le port de ce serveur.",
    action: "Arrêtez l'autre programme, ou donnez un autre port à ce serveur.",
  },
  java_too_old: {
    title: "Java trop ancien",
    text: () => "Cette version de Minecraft demande un Java plus récent que celui utilisé.",
    action: "Installez le Java demandé depuis la page Java, puis redémarrez.",
    link: { kind: "page", to: "/java", label: "Ouvrir la page Java" },
  },
  eula_not_accepted: {
    title: "EULA non acceptée",
    text: () => "Minecraft refuse de démarrer tant que son EULA n'est pas acceptée.",
    action: "Lisez et acceptez l'EULA sur la carte du serveur.",
  },
  world_locked: {
    title: "Monde déjà ouvert",
    text: () =>
      "Le dossier du monde est verrouillé par un autre programme : un autre serveur Minecraft ou une copie de celui-ci.",
    action: "Fermez le programme qui utilise ce monde, puis redémarrez.",
  },
  world_unreadable: {
    title: "Monde illisible",
    text: () => "Minecraft n'arrive pas à lire les données du monde (level.dat) : elles sont peut-être abîmées.",
    action: "Restaurez une sauvegarde récente du serveur.",
    link: { kind: "tab", tab: "sauvegardes", label: "Ouvrir les sauvegardes" },
  },
  plugin_dependency_missing: {
    title: "Dépendance manquante",
    text: (finding) => `Un plugin a besoin de ${names(finding.subjects)}, absent ou désactivé.`,
    action: "Installez-le depuis le catalogue, ou désactivez le plugin qui le demande.",
    link: { kind: "tab", tab: "plugins", label: "Ouvrir les plugins" },
  },
  plugin_failed: {
    title: "Plugin en échec",
    text: (finding) =>
      `${names(finding.subjects)} n'a pas pu se charger ou démarrer : souvent une version faite pour une autre version de Minecraft.`,
    action: "Mettez-le à jour, ou désactivez-le.",
    link: { kind: "tab", tab: "plugins", label: "Ouvrir les plugins" },
  },
  server_frozen: {
    title: "Serveur figé",
    text: (finding) =>
      `Le serveur est resté bloqué${finding.subjects[0] ? ` ${finding.subjects[0]} s` : ""} sur une seule étape de jeu : il a été arrêté par sécurité.`,
    action:
      "Regardez la console juste avant l'arrêt : un plugin, une grosse machine de redstone ou la génération du monde peut en être la cause.",
  },
  server_crashed: {
    title: "Plantage",
    text: () => "Le serveur a rencontré une erreur imprévue et s'est arrêté.",
    action: "Le rapport de plantage et la fin de la console donnent le détail.",
    link: { kind: "tab", tab: "fichiers", label: "Ouvrir les fichiers" },
  },
  chunk_errors: {
    title: "Morceaux du monde abîmés",
    text: (finding) =>
      `Des chunks n'ont pas pu être lus (${String(finding.count)} fois) : des zones peuvent être régénérées ou manquer.`,
    action: "Faites une sauvegarde maintenant ; si des zones ont disparu, restaurez une sauvegarde plus ancienne.",
    link: { kind: "tab", tab: "sauvegardes", label: "Ouvrir les sauvegardes" },
  },
  overloaded: {
    title: "Serveur surchargé",
    text: (finding) =>
      `Le serveur a pris jusqu'à ${finding.subjects[0] ?? "?"} ms de retard (${String(finding.count)} alerte${finding.count > 1 ? "s" : ""}) : le jeu saccade.`,
    action: "Baissez les distances d'affichage et de simulation, ou donnez-lui plus de mémoire.",
    link: { kind: "tab", tab: "reglages", label: "Ouvrir les réglages" },
  },
};
