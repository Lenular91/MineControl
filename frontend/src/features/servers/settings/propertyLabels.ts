import type { PropertyCategory } from "@/api/queries";

export const CATEGORY_LABELS: Record<PropertyCategory, string> = {
  game: "Jeu",
  world: "Monde",
  players: "Joueurs",
  network: "Réseau",
  advanced: "Avancé",
};

export const CATEGORIES = Object.keys(CATEGORY_LABELS) as PropertyCategory[];

interface PropertyText {
  label: string;
  help?: string;
  /** Shown in the destructive color when the value weakens the server's security. */
  warning?: { when: string; text: string };
}

/** French names of the keys the backend knows; any other key shows its own name. */
export const PROPERTY_TEXT: Readonly<Record<string, PropertyText>> = {
  pvp: { label: "Combats entre joueurs" },
  hardcore: { label: "Mode hardcore", help: "Difficulté difficile, et un joueur mort ne peut plus jouer." },
  "force-gamemode": { label: "Imposer le mode de jeu", help: "Chaque joueur reprend le mode du serveur en se connectant." },
  "allow-flight": { label: "Autoriser le vol", help: "Sinon, un joueur qui vole sans mode créatif est expulsé." },
  "spawn-monsters": { label: "Monstres" },
  "spawn-animals": { label: "Animaux" },
  "spawn-npcs": { label: "Villageois" },
  "allow-nether": { label: "Nether" },
  "enable-command-block": { label: "Blocs de commande" },
  "spawn-protection": { label: "Protection du point d'apparition", help: "Rayon en blocs ; 0 pour aucune protection." },
  "player-idle-timeout": { label: "Expulsion des inactifs", help: "En minutes ; 0 pour jamais." },
  "level-name": { label: "Dossier du monde", help: "Arrêtez le serveur pour changer de dossier. Un nouveau nom crée un monde. Utilisez l’onglet Mondes pour choisir une carte existante." },
  "level-seed": { label: "Graine", help: "Utilisée seulement à la création du monde." },
  "level-type": { label: "Type de monde", help: "Utilisé seulement à la création du monde." },
  "generate-structures": { label: "Structures", help: "Villages, temples… À la création du monde." },
  "generator-settings": { label: "Réglages du générateur", help: "Pour un monde plat ou personnalisé." },
  "max-world-size": { label: "Taille maximale du monde", help: "Rayon de la bordure, en blocs." },
  "max-build-height": { label: "Hauteur de construction maximale" },
  "view-distance": { label: "Distance d'affichage", help: "En tronçons (chunks) ; plus haut demande plus de mémoire." },
  "simulation-distance": { label: "Distance de simulation", help: "En tronçons, autour de chaque joueur." },
  "white-list": { label: "Liste blanche", help: "Seuls les joueurs de la liste peuvent se connecter." },
  "enforce-whitelist": { label: "Appliquer la liste blanche aux connectés", help: "Expulse ceux qui en sont retirés." },
  "online-mode": {
    label: "Vérifier les comptes",
    help: "Vérifie chaque compte auprès de Mojang.",
    warning: { when: "false", text: "Désactivé, n'importe qui peut se connecter sous le nom d'un autre joueur." },
  },
  "op-permission-level": { label: "Niveau des opérateurs", help: "De 1 à 4 (4 : toutes les commandes)." },
  "function-permission-level": { label: "Niveau des fonctions", help: "De 1 à 4." },
  "broadcast-console-to-ops": { label: "Commandes de la console visibles par les opérateurs" },
  "hide-online-players": { label: "Cacher les joueurs connectés", help: "Dans la liste des serveurs du jeu." },
  "enforce-secure-profile": { label: "Exiger les messages signés" },
  "resource-pack": { label: "Pack de ressources", help: "Adresse de téléchargement." },
  "resource-pack-sha1": { label: "Empreinte SHA-1 du pack" },
  "resource-pack-prompt": { label: "Message du pack" },
  "require-resource-pack": { label: "Pack de ressources obligatoire" },
  "server-ip": { label: "Adresse d'écoute", help: "Vide : toutes les adresses de la machine." },
  "enable-status": { label: "Visible dans la liste des serveurs" },
  "enable-query": { label: "Protocole Query", help: "Permet à des sites d'interroger le serveur." },
  "query.port": { label: "Port Query" },
  "enable-rcon": {
    label: "Console à distance (RCON)",
    warning: { when: "true", text: "Ouvre la console du serveur sur le réseau : à protéger par un mot de passe solide." },
  },
  "rcon.port": { label: "Port RCON" },
  "rcon.password": { label: "Mot de passe RCON" },
  "broadcast-rcon-to-ops": { label: "Commandes RCON visibles par les opérateurs" },
  "prevent-proxy-connections": { label: "Refuser les connexions par proxy" },
  "accepts-transfers": { label: "Accepter les transferts", help: "Depuis un autre serveur." },
  "network-compression-threshold": { label: "Seuil de compression", help: "En octets ; -1 pour ne pas compresser." },
  "rate-limit": { label: "Limite de paquets par seconde", help: "0 pour aucune limite." },
  "max-tick-time": { label: "Durée maximale d'un tick", help: "En millisecondes avant d'arrêter le serveur bloqué ; -1 pour jamais." },
  "pause-when-empty-seconds": { label: "Pause sans joueur", help: "En secondes ; 0 pour jamais." },
  "entity-broadcast-range-percentage": { label: "Distance d'envoi des entités", help: "En pourcentage, de 10 à 1000." },
  "sync-chunk-writes": { label: "Écriture synchrone des tronçons" },
  "use-native-transport": { label: "Transport réseau natif" },
  "enable-jmx-monitoring": { label: "Surveillance JMX" },
  "log-ips": { label: "Adresses IP dans les journaux" },
};

export function propertyLabel(key: string): string {
  return PROPERTY_TEXT[key]?.label ?? key;
}
