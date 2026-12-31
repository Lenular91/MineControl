import type { components } from "@/api/schema";

type ErrorResponse = components["schemas"]["ErrorResponse"];

const UNREACHABLE = "Le backend MineControl est injoignable.";
const GATEWAY_ERRORS = new Set([502, 503, 504]);

/** An API failure, carrying the backend's stable error code. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

function isErrorResponse(body: unknown): body is ErrorResponse {
  if (typeof body !== "object" || body === null || !("error" in body)) return false;
  const error: unknown = body.error;
  return typeof error === "object" && error !== null && "code" in error && "message" in error;
}

type ApiPath = `/api/${string}`;

async function request(path: ApiPath, init: RequestInit): Promise<Response> {
  try {
    return await fetch(path, init);
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === "AbortError") throw cause;
    throw new ApiError(0, "network_error", UNREACHABLE);
  }
}

/** GET a JSON resource from the backend (same origin, proxied by Vite in development). */
export async function getJson<T>(path: ApiPath, signal?: AbortSignal): Promise<T> {
  const response = await request(path, {
    headers: { Accept: "application/json" },
    signal: signal ?? null,
  });
  return readBody<T>(response);
}

/** POST or DELETE on the backend; resolves to undefined for 204 No Content. */
export async function sendJson<T = undefined>(
  method: "POST" | "PUT" | "PATCH" | "DELETE",
  path: ApiPath,
  payload?: unknown,
): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (payload !== undefined) headers["Content-Type"] = "application/json";
  const response = await request(path, {
    method,
    headers,
    body: payload === undefined ? null : JSON.stringify(payload),
  });
  if (response.status === 204) return undefined as T;
  return readBody<T>(response);
}

/** Sends a picture or any small file as the raw request body. */
export async function putBlob<T>(path: ApiPath, blob: Blob): Promise<T> {
  const response = await request(path, {
    method: "PUT",
    headers: { Accept: "application/json", "Content-Type": blob.type || "application/octet-stream" },
    body: blob,
  });
  return readBody<T>(response);
}

async function readBody<T>(response: Response): Promise<T> {
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    if (isErrorResponse(body)) {
      throw new ApiError(response.status, body.error.code, body.error.message);
    }
    if (GATEWAY_ERRORS.has(response.status)) {
      // The Vite proxy (development) answers by itself when the backend is down.
      throw new ApiError(response.status, "network_error", UNREACHABLE);
    }
    throw new ApiError(response.status, "http_error", `Erreur HTTP ${String(response.status)}`);
  }
  return body as T;
}

/** French messages for backend error codes whose message is meant for developers. */
const MESSAGES: Readonly<Record<string, string>> = {
  remote_login_required: "Connectez-vous pour utiliser MineControl à distance.",
  remote_bad_password: "Mot de passe incorrect.",
  remote_local_only: "Ce réglage ne se change que depuis le PC où MineControl est installé.",
  tailscale_not_ready: "Tailscale doit être installé, lancé et connecté sur ce PC.",
  tailscale_operator:
    "Tailscale n'obéit pas encore à MineControl. Une seule fois, dans un terminal de cette machine : sudo tailscale set --operator=minecontrol",
  firewall_not_managed: "MineControl ne gère que le pare-feu de Windows.",
  tailscale_timeout: "Tailscale ne répond pas. Réessayez.",
  source_unreachable: "La source distante (Mojang, Paper, Adoptium, Modrinth ou Hangar) est injoignable. Vérifiez la connexion.",
  source_invalid: "Une source distante a envoyé une réponse inattendue.",
  version_not_found: "Cette version de Minecraft n'existe pas ou n'a pas de serveur.",
  java_not_lts: "MineControl n'installe que les versions LTS de Java.",
  java_not_available: "Aucune version de Java compatible n'est disponible pour cette machine.",
  install_not_found: "Cette installation n'existe plus (le backend a peut-être redémarré).",
  install_failed: "L'installation a échoué de façon inattendue.",
  checksum_mismatch: "Le fichier téléchargé ne correspond pas à l'empreinte publiée par la source : il n'a pas été installé.",
  package_invalid: "L'archive téléchargée est invalide.",
  not_enough_space: "Espace disque insuffisant.",
  system_java_not_found:
    "Ce Java n'est pas dans les paquets de Linux : installez-le d'abord avec la commande affichée sur la page Java.",
  runtime_not_found: "Ce Java n'est plus installé.",
  runtime_in_use: "Ce Java est en cours d'utilisation : arrêtez d'abord les serveurs qui l'utilisent.",
  confirmation_mismatch: "La confirmation ne correspond pas.",
  name_taken: "Un autre serveur porte déjà ce nom.",
  port_taken: "Un autre serveur utilise déjà ce port.",
  memory_exceeds_system: "La mémoire maximale dépasse la mémoire de cette machine.",
  invalid_memory: "La mémoire demandée est invalide (512 Mo minimum, et le maximum doit dépasser le minimum).",
  invalid_port: "Le port doit être compris entre 1024 et 65535.",
  invalid_max_players: "Le nombre de joueurs doit être compris entre 1 et 1000.",
  server_jar_not_available: "Aucun serveur n'est publié pour cette version et ce logiciel.",
  paper_version_not_found: "Paper ne couvre pas cette version de Minecraft.",
  paper_build_not_available: "Paper n'a pas de build stable pour cette version.",
  server_files_in_use: "Les fichiers du serveur sont utilisés par un autre programme.",
  install_running: "Une installation de ce serveur est déjà en cours.",
  server_running: "Arrêtez d'abord le serveur.",
  server_not_found: "Ce serveur n'existe plus.",
  server_not_running: "Ce serveur n'est pas en marche.",
  server_not_installed: "Les fichiers du serveur ne sont pas installés : réinstallez-le.",
  server_orphaned: "Ce serveur tourne encore depuis un arrêt inattendu de MineControl : arrêtez-le d'abord.",
  eula_not_accepted: "Acceptez d'abord l'EULA de Minecraft pour ce serveur.",
  java_not_installed: "Le Java de ce serveur n'est pas installé : installez-le depuis la page Java.",
  not_enough_memory: "Pas assez de mémoire libre sur la machine pour démarrer ce serveur.",
  port_unavailable: "Le port de ce serveur est déjà utilisé par un autre programme.",
  start_failed: "Java n'a pas pu être lancé.",
  shutting_down: "MineControl est en train de s'arrêter.",
  graceful_stop_pending: "Demandez d'abord un arrêt normal, et attendez qu'il échoue.",
  graceful_stop_unavailable: "Ce serveur ne peut pas être arrêté normalement : utilisez l'arrêt forcé.",
  invalid_command: "Une commande tient sur une ligne, sans caractères de contrôle, et fait au plus 1000 caractères.",
  server_stopping: "Le serveur est en train de s'arrêter.",
  tps_unsupported: "Cette version de Minecraft ne sait pas donner son TPS : la commande /tick est arrivée avec la 1.20.3.",
  tps_no_answer: "Le serveur n'a pas répondu à temps : regardez sa console.",
  invalid_player_name: "Un nom de joueur compte 1 à 16 lettres, chiffres ou tirets bas (_).",
  invalid_ip_address: "Saisissez une adresse IPv4, par exemple 203.0.113.7.",
  invalid_reason: "La raison tient sur une ligne et fait au plus 200 caractères.",
  invalid_player_action: "Cette action ne prend pas ce paramètre.",
  update_running: "Une mise à jour des mini-jeux est en cours sur ce serveur : attendez qu’elle finisse.",
  update_unfinished:
    "La dernière mise à jour des mini-jeux n’est pas terminée : un fichier du serveur est encore utilisé. Fermez les programmes qui l’utilisent, puis redémarrez MineControl.",
  update_damaged: "Un fichier n’a pas été écrit correctement : rien n’a changé. Vérifiez le disque, puis réessayez.",
  no_previous_version: "Il n’y a pas de version précédente à remettre.",
  other_revision: "Ce serveur a une autre version des mini-jeux que MineControl : mettez-les à jour pour pouvoir comparer.",
  backup_running: "Une sauvegarde ou une restauration de ce serveur est déjà en cours.",
  backup_not_found: "Cette sauvegarde n'existe plus.",
  backup_file_missing: "L'archive de cette sauvegarde est introuvable.",
  backup_in_use: "L'archive est utilisée par un autre programme : réessayez plus tard.",
  backup_corrupted: "L'archive est abîmée ou a été modifiée : elle ne peut pas être restaurée.",
  backup_version_mismatch: "Cette sauvegarde vient d'une autre version de Minecraft.",
  backup_write_failed: "L'archive n'a pas pu être écrite sur le disque.",
  backup_failed: "La sauvegarde a échoué.",
  restore_failed: "La restauration a échoué.",
  restore_write_failed: "Les fichiers restaurés n'ont pas pu être écrits.",
  insufficient_disk_space: "Pas assez d'espace libre sur le disque.",
  export_running: "Ce serveur est déjà en cours d'export.",
  export_not_ready: "Le fichier n'est plus disponible : exportez à nouveau le serveur.",
  share_running: "Les mods de ce serveur sont déjà en préparation.",
  share_not_ready: "Le fichier n'est plus disponible : préparez-le à nouveau.",
  share_locked_mod: "Ce mod est obligatoire chez les joueurs : il ne peut pas être retiré.",
  share_invalid: "Le fichier préparé n'est pas valide : un mod a un nom de fichier inutilisable.",
  share_failed: "Les mods n'ont pas pu être préparés.",
  export_cancelled: "L'export a été interrompu par la fermeture de MineControl.",
  export_failed: "L'export a échoué de façon inattendue.",
  whitelist_required: "Activez la liste blanche pour ouvrir le serveur à vos amis.",
  close_port_first: "Fermez d’abord l’accès Internet du serveur pour désactiver la liste blanche.",
  map_unavailable: "Aucune carte compatible à exporter. Générez d’abord le monde du serveur.",
  export_file_invalid: "Ce fichier n'est pas un serveur exporté par MineControl.",
  export_file_too_new:
    "Ce fichier vient d'une version plus récente de MineControl : mettez MineControl à jour pour l'importer.",
  import_not_found: "Cet import n'est plus suivi (MineControl a peut-être redémarré).",
  import_cancelled: "L'import a été interrompu par la fermeture de MineControl : rien n'a été gardé.",
  import_failed: "L'import a échoué de façon inattendue : rien n'a été gardé.",
  backup_source_unreadable: "Sauvegarde annulée. Vérifiez le dossier du serveur, ses droits de lecture et server.properties.",
  backup_source_empty: "Le dossier du serveur ne contient aucun fichier à sauvegarder.",
  server_files_changed: "Un fichier du serveur a changé pendant la sauvegarde : réessayez.",
  save_not_confirmed: "Le serveur n'a pas confirmé l'enregistrement de ses mondes : voir sa console.",
  server_stopped: "Le serveur s'est arrêté pendant la sauvegarde : réessayez.",
  invalid_backup_interval: "Choisissez un intervalle de 1, 6, 12 ou 24 heures.",
  invalid_backup_keep: "Gardez entre 1 et 50 sauvegardes.",
  invalid_property_key:
    "Un nom de réglage ne contient que des lettres, des chiffres, des points, des tirets et des tirets bas.",
  invalid_property_value: "Une valeur est refusée : vérifiez les champs signalés.",
  protected_property: "Ce réglage est géré par MineControl : modifiez-le dans la configuration du serveur.",
  too_many_property_changes: "Trop de changements à la fois (200 au plus).",
  properties_unreadable: "Le fichier server.properties ne peut pas être lu pour l'instant : réessayez.",
  server_starting: "Le serveur démarre et réécrit ses réglages : attendez qu'il soit prêt.",
  invalid_path: "Ce chemin n'est pas valide sous Windows ou sort du dossier du serveur.",
  link_not_followed: "Ce chemin passe par un lien : MineControl ne le suit pas.",
  file_not_found: "Ce fichier ou dossier n'existe plus.",
  not_a_directory: "C'est un fichier, pas un dossier.",
  not_a_file: "C'est un dossier, pas un fichier.",
  file_too_large: "Fichier trop gros : 1 Mo au plus pour l'éditeur, 4 Go pour un envoi. Téléchargez-le plutôt.",
  file_not_text: "Ce fichier n'est pas un fichier texte : téléchargez-le plutôt.",
  file_not_encodable:
    "Ce fichier est enregistré en Latin-1 : certains caractères (accents rares, emoji) ne peuvent pas y être écrits.",
  file_changed: "Le fichier a changé depuis son ouverture : rechargez-le avant d'enregistrer.",
  file_exists: "Un fichier ou dossier porte déjà ce nom.",
  protected_file: "server.jar, eula.txt et server.properties sont gérés par MineControl : ils ne se modifient pas ici.",
  invalid_world_name: "Choisissez un autre nom de dossier, sans caractères spéciaux ni suffixe réservé aux dimensions.",
  invalid_world_zip: "Choisissez un ZIP de monde Java valide, avec un seul monde et son fichier level.dat. Vérifiez aussi les limites de l’archive.",
  world_requires_paper: "Cette carte contient des dimensions séparées. Importez-la sur un serveur Paper.",
  invalid_dimension: "Un dossier de dimension Paper est incomplet. Vérifiez son fichier level.dat.",
  world_changed: "Le monde sélectionné a changé. Vérifiez la liste avant de recommencer.",
  world_exists: "Ce nom est déjà utilisé par un fichier, un monde ou une dimension. Choisissez un autre nom.",
  world_not_found: "Ce monde n’est plus disponible. Actualisez la liste.",
  world_unreadable: "Certains fichiers du monde sont illisibles. Vérifiez leurs autorisations.",
  world_busy: "Une opération sur les mondes est en cours. Attendez la fin de la copie ou de l’import.",
  world_pregen_pending: "Terminez la pré-génération avant de changer de monde.",
  world_in_use: "Le serveur est en marche et écrit ses mondes : arrêtez-le d'abord.",
  console_unavailable:
    "La console n'est pas accessible : ce serveur tourne depuis un arrêt inattendu de MineControl.",
  plugins_not_supported: "Les plugins demandent un serveur Paper : un serveur Vanilla n'en a pas.",
  not_a_plugin: "Ce fichier n'est pas un plugin (.jar).",
  plugin_not_found: "Ce plugin n'est plus dans le dossier plugins.",
  plugin_project_not_found: "Ce plugin n'existe pas dans cette source.",
  plugin_version_not_found: "Cette version n'est pas disponible pour la version de Minecraft du serveur.",
  plugin_not_installable:
    "Cette version est hébergée ailleurs, sans empreinte vérifiable : MineControl ne l'installe pas. Installez-la à la main si vous lui faites confiance.",
  plugin_too_large: "Ce plugin dépasse 256 Mo.",
  plugin_already_installed: "Ce plugin est déjà installé (peut-être désactivé).",
  plugin_already_present: "Un plugin du même nom est déjà dans le dossier plugins.",
  plugin_up_to_date: "Cette version est déjà installée.",
  plugin_mismatch: "Le fichier de la nouvelle version est un autre plugin : rien n'a été changé.",
  plugin_not_from_catalogue: "Ce plugin a été ajouté à la main : mettez-le à jour à la main.",
  msmp_unreachable: "Le serveur ne répond pas à la demande d'arrêt : l'arrêt forcé est maintenant possible.",
  fabric_version_not_found: "Fabric ne couvre pas cette version de Minecraft.",
  fabric_loader_not_found: "Fabric ne publie pas la version du loader que demande ce modpack.",
  neoforge_version_not_found: "NeoForge ne couvre pas cette version de Minecraft.",
  neoforge_build_not_available: "NeoForge n'a que des versions bêta pour cette version de Minecraft : elles ne sont pas installées.",
  neoforge_installer_not_found: "NeoForge ne publie pas d'installateur pour cette version.",
  neoforge_build_not_found: "NeoForge ne publie pas la version que demande ce modpack.",
  neoforge_install_failed: "L'installateur de NeoForge a échoué : son journal est dans le dossier du serveur.",
  forge_version_not_found: "MineControl n'installe pas Forge pour cette version de Minecraft (Forge 1.13 et plus seulement).",
  forge_build_not_available: "Forge n'a pas encore de version recommandée pour cette version de Minecraft.",
  forge_installer_not_found: "Forge ne publie pas d'installateur pour cette version.",
  forge_build_not_found: "Forge ne publie pas la version que demande ce modpack.",
  forge_install_failed: "L'installateur de Forge a échoué : son journal est dans le dossier du serveur.",
  modpack_invalid: "Ce fichier n'est pas un modpack Modrinth (.mrpack) valide.",
  modpack_unsafe_path: "Ce modpack veut écrire hors du dossier du serveur : il est refusé.",
  modpack_untrusted_host:
    "Ce modpack télécharge depuis un site que le format Modrinth n'autorise pas : il est refusé.",
  modpack_too_large: "Ce modpack est trop gros (1 Go pour le fichier, 4 Go de téléchargements au plus).",
  modpack_loader_unsupported:
    "MineControl n'installe pas le loader de ce modpack : seulement Fabric, NeoForge et Forge (1.13 et plus), pas Quilt.",
  modpack_upload_not_found: "Ce modpack n'est plus disponible (MineControl a peut-être redémarré) : choisissez-le à nouveau.",
  modpack_not_found: "Ce modpack n'existe pas sur Modrinth.",
  modpack_not_installable: "Cette version n'a pas de fichier de modpack vérifiable : choisissez-en une autre.",
  modpack_target_is_folder: "Le modpack veut écrire un fichier là où le serveur a un dossier.",
  modpack_missing: "Le fichier du modpack de ce serveur est introuvable.",
  modpack_minecraft_change:
    "Cette version du modpack est pour une autre version de Minecraft : créez un nouveau serveur pour elle.",
  modpack_loader_change: "Cette version du modpack tourne sur un autre loader que le serveur : créez un nouveau serveur pour elle.",
  modpack_other_pack: "C'est un autre modpack : créez un nouveau serveur pour lui.",
  server_has_no_modpack: "Ce serveur n'a pas été créé depuis un modpack.",
  modpack_not_installed: "Installez d'abord le serveur : son modpack n'y est pas encore.",
  modpack_file_missing: "Le fichier du modpack de ce serveur est introuvable.",
  update_failed: "La mise à jour a échoué de façon inattendue.",
  chunky_not_released:
    "Chunky n'existe pas encore pour cette version de Minecraft : réessayez quand une version sera publiée.",
  chunky_unavailable: "Chunky n'a pas pu être installé : réessayez plus tard.",
  pregen_not_supported: "La pré-génération demande Fabric, NeoForge, Forge ou Paper.",
  pregen_not_enabled: "La pré-génération n'est pas activée sur ce serveur.",
  invalid_radius: "Choisissez une zone de 1 000, 2 000, 3 000 ou 5 000 blocs.",
  // Fallen Kingdom (ADR 0042)
  fk_map_download: "Téléchargement indisponible. Passez par le site de l’auteur puis importez le ZIP du monde.",
  fk_chest_unloaded: "La zone est déchargée : aucun joueur n’est près du coffre. Utilisez « Se téléporter » puis rouvrez-le.",
  fk_chest_timeout: "Le serveur n’a pas répondu. Réessayez dans quelques secondes.",
  fk_chest_busy: "Une lecture de coffre est déjà en cours. Patientez un instant.",
  fk_chest_version: "Lire et remplir un coffre depuis l’application demande Minecraft 1.17 ou plus récent.",
  fk_chest_unreadable: "Le contenu de ce coffre n’a pas pu être lu.",
  fk_item_missing: "Icône indisponible pour cet objet.",
  fk_chest_changed: "Le contenu a changé. Rouvrez le coffre pour relire les objets.",
  fk_chest_unconfirmed: "Le serveur n’a pas appliqué toutes les modifications. Cliquez sur Relire pour vérifier les cases avant de continuer.",
  fk_chest_protected: "Les objets personnalisés ou enchantés doivent rester dans leur case.",
  fk_chest_missing: "Ce coffre n’existe plus : vérifiez-le en jeu ou dans la liste du plugin.",
  fk_needs_paper: "Un Fallen Kingdom tourne sur Paper.",
  fk_legacy_version: "Le combat ancien va avec Minecraft 1.8.8, et seulement lui.",
  fk_plugin_unavailable: "Le plugin FallenKingdom (ou OldCombatMechanics) n'a pas pu être installé : réessayez plus tard.",
  minigames_needs_paper: "Un serveur de mini-jeux tourne sur Paper.",
  minigames_version: "Les mini-jeux n'existent que pour une version de Minecraft : rechargez la page.",
  minigames_world: "Ce monde ne contient pas les mini-jeux : le hub et les jeux disparaîtraient. Créez plutôt un autre serveur.",
  minigames_exclusive: "Un serveur est soit un Fallen Kingdom, soit un serveur de mini-jeux.",
  discord_link_invalid: "Ce n'est pas un lien de webhook Discord : copiez-le depuis les paramètres du salon.",
  discord_webhook_gone: "Discord ne connaît pas ce webhook : il a été supprimé, ou le lien est incomplet.",
  discord_refused: "Discord a refusé le message.",
  discord_unreachable: "Discord ne répond pas : réessayez dans un moment.",
  discord_not_connected: "Aucun salon Discord n'est relié à ce serveur.",
  discord_nothing_to_publish: "Aucune nouvelle manche à publier.",
  not_minigames: "Ce serveur n'est pas un serveur de mini-jeux.",
  minigames_update_needed: "Mettez d’abord à jour les mini-jeux de ce serveur.",
  minigames_plugin_missing: "Un plugin des mini-jeux manque ou est désactivé : remettez-le dans l’onglet Plugins.",
  unknown_minigame: "Ce jeu n'existe plus : rechargez la page.",
  minigame_running: "Une manche est en cours : attendez sa fin ou rappelez tout le monde.",
  nobody_online: "Personne n'est connecté au serveur.",
  no_scores: "Aucune manche n'a encore été jouée.",
  minigames_plugin_unavailable: "Un plugin des mini-jeux n'a pas pu être téléchargé : réessayez plus tard.",
  not_fallen_kingdom: "Ce serveur n'est pas un Fallen Kingdom.",
  invalid_team_name: "Un nom d'équipe compte 1 à 16 lettres (sans accent), chiffres ou tirets bas (_).",
  invalid_team_color: "Cette couleur n'existe pas dans le plugin.",
  invalid_base_radius: "Le rayon d'une base va de 4 à 200 blocs.",
  invalid_wall_block: "Le bloc du mur est un identifiant Minecraft, par exemple cobblestone. Les variantes comme stained_clay:14 vont avec Minecraft 1.12 ou plus ancien.",
  invalid_rule: "Cette règle n'existe pas.",
  invalid_rule_value: "Une valeur de règle est hors limites.",
  invalid_preset: "Ce modèle de règles n'existe pas.",
  invalid_split: "Une partie compte de 2 à 8 équipes.",
  duplicate_team: "Deux équipes portent le même nom.",
  duplicate_player: "Un joueur est dans deux équipes.",
  too_many_teams: "Une partie compte au plus 8 équipes.",
  no_teams: "Choisissez d'abord une répartition des équipes.",
  no_game_master: "Choisissez d'abord le maître du jeu.",
  game_master_offline: "Le maître du jeu doit être connecté au serveur.",
  fk_target_unavailable: "Ce joueur n’est plus disponible. Choisissez un autre joueur connecté.",
  fk_team_not_found: "Cette équipe n'existe plus.",
  fk_phase: "Attendez la confirmation du plugin avant de changer la phase de la partie.",
  fk_run_changed: "Le serveur ou la partie a changé pendant la préparation. Vérifiez la situation avant de relancer.",
  fk_centres: "Vérifiez et enregistrez chaque centre dans Carte et bases.",
  fk_no_terrain: "Aucun terrain sauvegardé. Choisissez un monde importé ou générez le monde en démarrant le serveur.",
  fk_bad_terrain: "Aucune région lisible dans ce monde. Vérifiez le format de la carte.",
  fk_region_limit: "Cette carte dépasse la limite de lecture. Utilisez les réglages manuels.",
  fk_scan_busy: "Une analyse est déjà en cours. Réessayez dans quelques instants.",
  fk_scan_mismatch: "Le nombre de bases détectées ne correspond pas à la carte choisie. Vérifiez le monde actif et sa capacité.",
  fk_scan_changed: "Le monde ou les équipes ont changé. Relancez l’analyse.",
  fk_tour_active: "Terminez ou arrêtez le parcours des bases.",
  fk_visit: "Le parcours nécessite au moins deux équipes et des bases sans mur.",
  fk_capacity: "Cette carte ne comporte pas assez de bases pour toutes les équipes.",
  fk_map_version: "La carte Oldschool demande Minecraft 26.3 ou plus récent.",
  fk_hanami_version: "La carte Hanami existe pour Minecraft 1.8.8 et pour Minecraft 1.20 ou plus récent.",
  fk_map_damaged: "Le fichier de la carte Hanami est abîmé. Réinstallez MineControl.",
  fk_spot_missing: "Cet emplacement n’existe pas sur la carte active.",
  fk_map_pending: "Confirmez votre carte dans Carte et bases avant de préparer la partie.",
  fk_wall: "Laissez les murs vides sur une carte aménagée.",
  fk_setup_pending: "Cliquez sur Préparer pour envoyer les derniers changements.",
  fk_roster: "Prévoyez au moins deux équipes avec un joueur dans chacune.",
  fk_border: "Une base touche ou dépasse la bordure. Rapprochez-la du centre ou réduisez son rayon.",
  fk_overlap: "Deux bases se touchent. Éloignez-les ou réduisez leur rayon.",
  fk_world_in_use: "Le plugin a enregistré une partie non terminée. Terminez-la sur la carte actuelle avant de changer de monde.",
  fk_scoreboard: "Le plugin n’a pas répondu : le tableau des scores n’a pas été remplacé. Vérifiez la console puis réessayez.",
  fk_score_length: "Ce texte est trop long pour le tableau des scores.",
  invalid_fk_tool: "Vérifiez les caractères et les valeurs de cette action en jeu.",
  fk_report_missing: "Ce bilan n’existe plus. Actualisez la page.",
  fk_report_team: "Cette équipe n’a pas joué cette partie.",
  fk_no_scores: "Le plugin n’a sauvegardé aucune partie en cours : il n’y a pas de scores à garder.",
  game_started: "La partie a déjà commencé : « Préparer » n'est plus possible.",
  game_launching: "La partie est en cours de lancement.",
  fk_preload_failed: "Le serveur n'a pas répondu pendant le chargement des bases. Réessayez, ou choisissez « Lancer sans attendre ».",
  fk_generation_failed: "La génération autour des bases s'est interrompue. Vérifiez la console puis réessayez.",
  fk_preload_version: "Les bases ne peuvent pas être préparées à l'avance sur les versions 1.11 à 1.13.",
  fk_no_preload: "Le chargement des bases est déjà terminé.",
  no_pregame_backup: "Aucune sauvegarde « Avant la partie » : lancez d'abord une partie depuis MineControl.",
  pregame_backup_failed: "La sauvegarde « Avant la partie » a échoué : la partie n'a pas été lancée.",
};

/** French message for a backend error code, or the backend's own message. */
export function codeMessage(code: string, fallback: string): string {
  return MESSAGES[code] ?? fallback;
}

/** User-facing message for any error thrown by a query. */
export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return codeMessage(error.code, error.message);
  return "Une erreur inattendue est survenue.";
}

/** Sends a file as the raw request body, reporting progress (fetch cannot). */
export function uploadFile(
  path: ApiPath,
  file: Blob,
  onProgress: (sent: number, total: number) => void,
): Promise<unknown> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", path);
    xhr.setRequestHeader("Accept", "application/json");
    xhr.setRequestHeader("Content-Type", "application/octet-stream");
    xhr.upload.onprogress = (event) => {
      onProgress(event.loaded, event.lengthComputable ? event.total : file.size);
    };
    xhr.onerror = () => {
      reject(new ApiError(0, "network_error", UNREACHABLE));
    };
    xhr.onload = () => {
      let body: unknown;
      try {
        body = JSON.parse(xhr.responseText) as unknown;
      } catch {
        body = null;
      }
      if (xhr.status >= 200 && xhr.status < 300) resolve(body);
      else if (isErrorResponse(body)) reject(new ApiError(xhr.status, body.error.code, body.error.message));
      else if (GATEWAY_ERRORS.has(xhr.status)) reject(new ApiError(xhr.status, "network_error", UNREACHABLE));
      else reject(new ApiError(xhr.status, "http_error", `Erreur HTTP ${String(xhr.status)}`));
    };
    xhr.send(file);
  });
}
