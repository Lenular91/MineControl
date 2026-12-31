# MineControl – Architecture

Application web locale, mono-utilisateur, pour Windows 11. Un seul processus
backend (FastAPI) sert l'API, les WebSockets et l'interface compilée sur
`http://127.0.0.1:8000`. Les serveurs Minecraft sont des processus Java natifs
pilotés par ce backend.

```text
Navigateur ──HTTP/WS──▶ LocalOnlyMiddleware ─▶ Routes /api/v1 ─▶ Services ─▶ psutil, SQLite, Mojang/Paper/Adoptium (HTTPS),
 (React)                (Host + Origin)        (FastAPI)          (métier)    processus Java des serveurs
                                            └▶ Interface compilée (frontend/dist)
```

Les décisions structurantes sont dans [docs/adr/](adr/README.md).

## Dépôt

```text
backend/                     Python 3.12, géré par uv
  src/minecontrol/
    __main__.py              point d'entrée : 127.0.0.1 uniquement, 1 worker
    tray.py                  point d'entrée de bureau (pythonw, ADR 0029 et 0030)
    desktop/                 instance unique, Démarrer avec Windows, backend
                             dans un fil, icône pystray, journaux, fenêtre
                             pywebview, taille retenue, signal de relance
    main.py                  create_app() + lifespan (démarrage / arrêt)
    core/config.py           Settings (variables MINECONTROL_*)
    core/paths.py            DataLayout, resolve_within (anti-traversée)
    api/security.py          LocalOnlyMiddleware (Host, Origin, nom Tailscale)
    api/remote_auth.py       session exigée pour les requêtes à distance
    api/errors.py            format d'erreur unique
    api/frontend.py          service de frontend/dist (routes React)
    api/v1/                  routes REST
    schemas/                 contrats Pydantic de l'API
    services/                logique métier (indépendante de HTTP)
    db/                      moteur SQLite, Base ORM, migrations Alembic
    openapi.py               export du schéma OpenAPI (types frontend)
  tests/unit/                pytest
frontend/                    React 19, TypeScript 6 strict, Vite 8
  src/api/                   client HTTP, hooks TanStack Query, schema.ts (généré)
  src/components/            ui/ (shadcn), layout/, states/ (vide, erreur),
                             feedback/ (notifications, confirmations), brand/ (bloc)
  src/lib/                   format, libellés, tons, notifications
  src/features/              une page fonctionnelle par dossier
  src/**/*.test.ts           tests Vitest de la logique pure
  e2e/                       tests Playwright
  scripts/                   contrôle des contrastes du thème
installer/                   build_installer.py et MineControl.iss (Inno Setup)
scripts/                     dev.cmd, build-installer.cmd et utilitaires
start.cmd                    lancement utilisateur
```

## Backend

- **Couches** : les routes valident (Pydantic) et délèguent ; les services
  portent la logique et ne connaissent pas HTTP ; les schémas d'API, les modèles
  ORM et les services restent séparés.
- **Démarrage** (`lifespan`) : création de l'arborescence de données, mise à jour
  du schéma de base, ouverture de la base, initialisation des services,
  nettoyage des installations et suppressions interrompues, puis recherche
  des serveurs orphelins. **À l'arrêt**, dans l'ordre :
  1. arrêt propre des serveurs Minecraft en marche, avec 60 s d'attente au
     plus ([ADR 0002](adr/0002-cycle-de-vie-des-serveurs.md)) ;
  2. annulation des installations en cours ;
  3. fermeture du client HTTP et de la base.
- **Un seul worker** : les processus Minecraft actifs sont suivis en mémoire.
- **Format d'erreur unique** pour toute réponse en erreur :
  `{"error": {"code": "not_found", "message": "…", "details": []}}`.
  `code` est stable (utilisé par le frontend), `message` est lisible. Les
  exceptions inattendues renvoient un 500 générique sans détail interne.
- **Erreurs métier** : les services lèvent `ServiceError` (`services/errors.py`)
  sans connaître HTTP ; l'API traduit `NotFoundError` en 404, `ConflictError`
  en 409, `RuleViolationError` en 422 et `UnavailableError` (source externe
  injoignable sans cache) en 503.
- **Routes actuelles** :

| Route | Rôle |
|---|---|
| `GET /api/v1/health` | état du backend, version, durée de fonctionnement, état et révision de la base ; `status` vaut `degraded` si un composant échoue |
| `GET /api/v1/system` | OS, CPU, mémoire, disque du dossier de données (mesures psutil) |
| `GET /api/v1/servers` | serveurs configurés avec leur état réel (`status`, `process` avec sa dernière mesure), leur nombre et combien tournent |
| `GET /api/v1/servers/{id}` | un serveur (404 `server_not_found`) ; le secret MSMP n'est jamais exposé |
| `POST /api/v1/servers` | crée un serveur (201) puis installe ses fichiers en arrière-plan ; `accept_eula` n'est jamais vrai par défaut ; `optimized` ajoute les mods de performance et fait d'un Vanilla un Vanilla optimisé sur Fabric ([ADR 0038](adr/0038-serveur-optimise.md)) ; `pregen` installe Chunky et, CLUF accepté, prépare le monde ([ADR 0039](adr/0039-pre-generation.md)) |
| `GET`, `POST /api/v1/servers/{id}/install` | progression de l'installation ; nouvelle installation après un échec (202) |
| `PATCH /api/v1/servers/{id}` | modifie les réglages d'un serveur arrêté, options Java (`jvm_profile`) comprises |
| `PUT /api/v1/servers/{id}/reliability` | `{restart_on_crash, daily_restart_time, start_with_app}` : relance après un plantage, redémarrage quotidien (`HH:MM` ou `null`), démarrage avec MineControl ; arrêté ou en marche ([ADR 0023](adr/0023-fiabilite-en-marche.md)) |
| `POST /api/v1/servers/{id}/eula` | enregistre l'acceptation explicite de l'EULA (`{"accept": true}`) |
| `DELETE /api/v1/servers/{id}?confirm={nom}` | supprime un serveur arrêté et son dossier, monde compris (204 ; 422 `confirmation_mismatch`) |
| `POST /api/v1/servers/{id}/start`, `/stop`, `/restart` | démarre, arrête proprement (`stop`, ou MSMP pour un orphelin), redémarre |
| `POST /api/v1/servers/{id}/force-stop?confirm={nom}` | tue le processus, seulement si le backend le permet (`process.can_force_stop`) |
| `POST /api/v1/servers/{id}/console/commands` | écrit une commande sur la console d'un serveur en marche ; `stop` l'arrête proprement (409 `server_not_running`, `server_stopping`, `console_unavailable` ; 422 `invalid_command`) |
| `GET /api/v1/servers/{id}/console/commands` | historique des commandes, de la plus ancienne à la plus récente (200 au plus) |
| `GET /api/v1/servers/{id}/metrics` | CPU, mémoire, joueurs (nombre, noms, exact ou estimé), durée de fonctionnement, maximum de Java, dernière mesure du TPS de l'exécution en cours et dernière heure de mesures |
| `POST /api/v1/servers/{id}/metrics/tps` | mesure le TPS par `tps` (Paper) ou `tick query` (Vanilla 1.20.3+) ([ADR 0021](adr/0021-diagnostic-et-performances.md)) (409 `server_not_running`, `console_unavailable` ; 422 `tps_unsupported` ; 503 `tps_no_answer`) |
| `GET /api/v1/servers/{id}/diagnostics` | dernière exécution, source lue (mémoire ou `logs/latest.log`), causes probables avec la ligne trouvée, rapport de plantage de cette exécution |
| `GET /api/v1/servers/{id}/recommendations` | réglages qui gagneraient à changer, avec la raison, les valeurs actuelles et proposées ; rien n'est modifié |
| `GET /api/v1/servers/{id}/players` | joueurs connectés, état de la whitelist, whitelist, opérateurs, joueurs et adresses IP bannis, fichiers illisibles |
| `POST /api/v1/servers/{id}/players/actions` | `{action, target, reason}` : whitelist, opérateurs, bannissements, expulsion, sur un serveur en marche ; `applied` dit si le changement apparaît dans les fichiers (409 `server_not_running`, `server_stopping`, `console_unavailable` ; 422 `invalid_player_name`, `invalid_ip_address`, `invalid_reason`, `invalid_player_action`) |
| `GET /api/v1/servers/{id}/backups` | sauvegardes (de la plus récente à la plus ancienne), taille totale, opération en cours ou dernière opération, réglage automatique |
| `POST /api/v1/servers/{id}/backups` | `{label}` : sauvegarde en arrière-plan (202) ; serveur en marche : `save-off` et `save-all flush` d'abord (409 `backup_running`, `server_not_installed`, `server_not_running`, `server_stopping`, `console_unavailable`) |
| `GET /api/v1/servers/{id}/backups/{backup}/download` | l'archive `.zip` |
| `POST /api/v1/servers/{id}/backups/{backup}/restore?confirm={nom}` | restauration d'un serveur arrêté, après une sauvegarde du dossier actuel (202 ; 409 `server_running`, `backup_version_mismatch` ; 422 `confirmation_mismatch`) |
| `DELETE /api/v1/servers/{id}/backups/{backup}?confirm={id}` | supprime une sauvegarde et son archive (204) |
| `PUT /api/v1/servers/{id}/backups/schedule` | `{interval_hours, keep}` : sauvegardes automatiques (1, 6, 12 ou 24 h ; 1 à 50 gardées ; `null` les désactive) |
| `GET /api/v1/servers/{id}/properties` | clés de `server.properties` dans l'ordre du fichier : type, catégorie, limites, verrou (`managed`) ; secret jamais renvoyé ([ADR 0019](adr/0019-configuration-et-fichiers.md)) |
| `PUT /api/v1/servers/{id}/properties` | `{changes, remove}` : écrit les clés changées, prises en compte au prochain démarrage (409 `server_starting`, `backup_running` ; 422 `invalid_property_value`, `protected_property`) |
| `GET /api/v1/servers/{id}/files?path=` | éléments d'un dossier du serveur, dossiers d'abord (2 000 au plus) |
| `GET`, `PUT /api/v1/servers/{id}/files/content` | fichier texte (1 Mio au plus) ; enregistrement sur la version lue (409 `file_changed`, `world_in_use` ; 422 `protected_file`, `file_not_text`) |
| `GET /api/v1/servers/{id}/files/download?path=` | un fichier, toujours en pièce jointe |
| `POST /api/v1/servers/{id}/files/folders`, `/files/rename` | crée un dossier ; renomme dans le même dossier (409 `file_exists`) |
| `DELETE /api/v1/servers/{id}/files?path=&confirm={nom}` | supprime un fichier ou un dossier (422 `confirmation_mismatch`) |
| `POST /api/v1/servers/{id}/files/upload?folder=&name=&overwrite=` | envoi (corps brut, 4 Gio au plus), via `cache/uploads` |
| `GET /api/v1/servers/{id}/plugins` | plugins d'un serveur Paper : descripteur, état, dépendances manquantes, doublons, origine ([ADR 0020](adr/0020-plugins-paper.md)) |
| `PUT /api/v1/servers/{id}/plugins/state` | `{file_name, enabled}` : renomme en `.jar` ou `.jar.disabled` (409 `file_exists`, `server_files_in_use` ; 422 `plugins_not_supported`, `not_a_plugin`) |
| `DELETE /api/v1/servers/{id}/plugins?file=&confirm={nom}` | supprime un jar, pas son dossier de réglages (422 `confirmation_mismatch`) |
| `GET /api/v1/servers/{id}/plugins/catalog?query=&source=&offset=&category=&sort=` | recherche Modrinth et Hangar pour la version du serveur, par catégorie et triée ; un plugin des deux sources n'apparaît qu'une fois ; une erreur par source |
| `GET /api/v1/servers/{id}/plugins/catalog/{source}/{projet}/versions` | versions compatibles, de la plus récente à la plus ancienne (404 `plugin_project_not_found`) |
| `POST /api/v1/servers/{id}/plugins/install` | `{source, project_id, version_id}` : téléchargement vérifié par l'empreinte publiée (409 `plugin_already_installed`, `plugin_already_present` ; 422 `plugin_not_installable` ; 503 `checksum_mismatch`) |
| `GET /api/v1/servers/{id}/plugins/updates` | versions plus récentes des plugins installés par MineControl, sans rien changer |
| `POST /api/v1/servers/{id}/plugins/update` | `{file_name, version_id}` : remplace le jar, garde son état (409 `plugin_up_to_date`, `plugin_mismatch` ; 422 `plugin_not_from_catalogue`) |
| `GET`, `PUT /state`, `DELETE /api/v1/servers/{id}/mods` | mods d'un serveur Fabric, NeoForge ou Forge, lus dans `fabric.mod.json`, `neoforge.mods.toml` ou `mods.toml` ([ADR 0026](adr/0026-serveurs-neoforge.md), [ADR 0027](adr/0027-serveurs-forge.md)) : comme les plugins, dans `mods/` (422 `mods_not_supported`, `not_a_mod`) ([ADR 0024](adr/0024-serveurs-fabric-et-mods.md)) |
| `GET /api/v1/servers/{id}/mods/catalog?query=&offset=&category=&sort=` | mods de Modrinth pour le loader (Fabric, NeoForge ou Forge) et la version du serveur, sans ceux qui ne tournent que chez les joueurs ; `players` : serveur seulement, facultatif, obligatoire ou surtout chez les joueurs |
| `GET /api/v1/servers/{id}/mods/players` | ce que chaque mod installé demande aux joueurs (Modrinth interrogé une fois, `environment: server` du jar) ; `error_code` si Modrinth ne répond pas |
| `GET /api/v1/servers/{id}/mods/catalog/{projet}/versions` | versions compatibles avec le loader du serveur (404 `mod_project_not_found`) |
| `POST /api/v1/servers/{id}/mods/install`, `GET /mods/updates`, `POST /mods/update` | comme les plugins, codes `mod_*` ; un mod réservé aux joueurs est refusé (422 `mod_client_only`) |
| `GET`, `PUT /state`, `DELETE /api/v1/servers/{id}/datapacks` | datapacks du monde (`.zip` et dossiers, actifs ou non), `world_exists`, `pending` (changements à appliquer) ; 422 `datapacks_not_supported` avant la 1.13 ([ADR 0034](adr/0034-datapacks.md)) |
| `GET /datapacks/catalog`, `GET /datapacks/catalog/{projet}/versions`, `POST /datapacks/install`, `GET /datapacks/updates`, `POST /datapacks/update` | comme les mods, chargeur Modrinth `datapack`, fichier `.zip` ; `worldgen` sur chaque projet |
| `POST /api/v1/servers/{id}/datapacks/reload` | envoie `reload` au serveur lancé ; 409 `datapacks_need_restart` si la génération du monde a changé |
| `POST`, `GET /api/v1/servers/{id}/export` | export en arrière-plan (202) : sauvegarde fraîche puis fichier ; dernier export ou `null` (409 `export_running`, `backup_running`) ([ADR 0035](adr/0035-export-import-serveur.md)) |
| `GET /api/v1/servers/{id}/export/file` | transfert privé par défaut, ZIP de terrain avec `?world_only=true` à la création et au téléchargement, 409 si le format diffère |
| `GET`, `PUT /api/v1/servers/{id}/friends` | état du port et liste blanche, `open` et accord explicite `allow_public` pour une ouverture publique (migration `0021`) |
| `GET`, `POST /api/v1/servers/{id}/share` | mods utiles aux joueurs ; préparation d'un `.mrpack` ou d'un `.zip` en arrière-plan (202 ; 409 `share_running`, 422 `share_locked_mod`) ([ADR 0037](adr/0037-partage-des-mods.md)) |
| `GET /api/v1/servers/{id}/share/job`, `/share/file` | dernière préparation ou `null` ; le fichier (409 `share_not_ready`) |
| `POST /api/v1/servers/import?size=` | envoi du fichier (corps brut, via `cache/uploads`), import en arrière-plan (202 ; 422 `insufficient_disk_space`) |
| `GET /api/v1/servers/import/{import}` | avancement : `checking`, `installing`, `restoring`, `done` ou `failed`, ajustements, nouveau serveur (404 `import_not_found`) |
| `GET /api/v1/modpacks/catalog?query=&loader=&offset=&sort=` | modpacks Fabric, NeoForge et Forge de Modrinth (ou d'un `loader`), sans ceux réservés aux joueurs ; `loaders` de chaque projet ([ADR 0025](adr/0025-modpacks-modrinth.md), [ADR 0028](adr/0028-modpacks-neoforge-et-forge.md)) |
| `GET /api/v1/modpacks/catalog/{projet}/versions?loader=` | versions d'un modpack, avec leurs `loaders` ; `installable` : `.mrpack` vérifiable sur `cdn.modrinth.com` |
| `POST /api/v1/modpacks/catalog/{projet}/versions/{version}/download` | télécharge la version (sha512), la lit et montre ce qu'elle contient |
| `POST /api/v1/modpacks/uploads?name=`, `DELETE /modpacks/uploads/{id}` | envoi d'un `.mrpack` (corps brut) lu et vérifié, version du loader publiée (404 `*_build_not_found`) ; oubli d'un pack non utilisé |
| `POST /api/v1/servers/modpack` | crée un serveur Fabric, NeoForge ou Forge depuis un pack reçu, à la version exacte du loader du pack ; `accept_eula` jamais vrai par défaut |
| `GET /api/v1/servers/{id}/modpack`, `GET /modpack/file` | le modpack du serveur (404 `server_has_no_modpack`) et son `.mrpack` pour les joueurs |
| `POST /api/v1/servers/{id}/modpack/plan`, `POST /modpack/update` | ce que changerait une mise à jour, sans rien écrire ; mise à jour en arrière-plan après une sauvegarde, suivie comme une installation (422 `modpack_other_pack`, `modpack_minecraft_change`, `modpack_loader_change`, `java_not_installed` ; 409 `server_running`) |
| `WS /ws/servers/{id}/console?run=&after=` | sortie du serveur en direct, en lecture seule ; `run` et `after` pour reprendre après une coupure |
| `GET /api/v1/events?limit=&server_id=` | événements récents, du plus récent au plus ancien (20 par défaut, 200 au plus) |
| `GET /api/v1/catalog/versions` | versions Minecraft avec serveur ; filtres `channel`, `historical`, `paper_only`, `fabric_only`, `neoforge_only`, `forge_only`, `search` ; `refresh` ignore le cache |
| `GET /api/v1/catalog/versions/{id}` | Java requis et Java utilisé (installé ou non), serveurs Vanilla, Paper (dernier build stable), Fabric (dernier loader stable), NeoForge (dernier build stable, dernière bêta) et Forge (build recommandé, dernier build), avertissements |
| `POST /api/v1/servers/{id}/install/skip-world` | écourte la préparation du monde en fin d'installation (204) ([ADR 0039](adr/0039-pre-generation.md)) |
| `GET`, `PUT /api/v1/servers/{id}/pregen` | état de la pré-génération ; `PUT` choisit la zone (1 000 à 5 000 blocs) et installe Chunky si besoin, serveur arrêté ([ADR 0039](adr/0039-pre-generation.md)) |
| `POST /api/v1/servers/{id}/pregen/pause`, `/resume` | pause manuelle (plus de reprise automatique) et reprise ([ADR 0039](adr/0039-pre-generation.md)) |
| `GET /api/v1/servers/{id}/fk` | configuration du Fallen Kingdom, répartitions proposées, état de la partie lu en console (404 `not_fallen_kingdom` sur un autre serveur) ([ADR 0042](adr/0042-fallen-kingdom.md)) |
| `PUT /api/v1/servers/{id}/fk/teams`, `/players`, `/rules` ; `POST /teams/split`, `/teams/shuffle`, `/rules/preset` | équipes, maître du jeu et bases ; joueurs prévus (2 à 40, carte et `max-players` suivent) ; règles (envoyées tout de suite, ou au démarrage) ; noms vérifiés (422) |
| `POST /api/v1/servers/{id}/fk/prepare`, `/bases/{team}/go`, `/game/{action}`, `/replay` | envoie la configuration au plugin (étapes rendues) ; téléporte le maître du jeu et lui envoie le lien de la base ; `start` (après la sauvegarde « Avant la partie »), `pause`, `resume`, `stop` ; restaure la sauvegarde, serveur arrêté et nom confirmé |
| `GET`, `PUT`, `DELETE /api/v1/servers/{id}/icon` | icône `server-icon.png` : `PUT` reçoit une image brute (5 Mo au plus) refaite en PNG 64 × 64, `icon_version` dans la réponse du serveur ([ADR 0040](adr/0040-identite-du-serveur.md)) |
| `GET /api/v1/catalog/performance` | mods de performance qu'aurait un serveur optimisé (`software`, `minecraft_version`) : loader utilisé, disponibilité de chaque mod, `reachable` ([ADR 0038](adr/0038-serveur-optimise.md)) |
| `POST /api/v1/java/system` | utiliser le Java des paquets Linux, par sa version (ADR 0066) |
| `GET /api/v1/java` | Java des serveurs, LTS installables, Java détectés sur la machine, installations récentes |
| `POST /api/v1/java/installs` | installe en arrière-plan le JRE Temurin d'une LTS (202 ; 422 `java_not_lts`) |
| `GET`, `DELETE /api/v1/java/installs/{id}` | progression d'une installation ; annulation |
| `DELETE /api/v1/java/runtimes/{id}?confirm={id}` | supprime un Java géré (204 ; 422 `confirmation_mismatch`, 409 `runtime_in_use`) |
| `GET /docs`, `/openapi.json` | documentation de l'API |
| `GET /*` | interface compilée (si `frontend/dist` existe) |

## Base de données

SQLite via SQLAlchemy 2.1 en mode synchrone (pool de threads), migrations
Alembic appliquées au démarrage avec copie préalable
([ADR 0006](adr/0006-sqlite-et-migrations.md)). Réglages de chaque connexion :
WAL, `foreign_keys`, `busy_timeout` 5 s, transactions réelles (y compris pour
les créations et modifications de tables).

Tables (révision `0010`, [ADR 0011](adr/0011-modele-de-donnees-des-serveurs.md)) :

| Table | Contenu |
|---|---|
| `servers` | configuration d'un serveur ; nom unique sans casse, port unique ; options Java (`jvm_profile`, révision `0007`) ; fiabilité (`restart_on_crash`, `daily_restart_minute`, `start_with_app`, révision `0008`) ; logiciel `fabric` et `loader_version` (révision `0009`) ; logiciel `neoforge`, `loader_version` = build NeoForge (révision `0011`) ; logiciel `forge`, `loader_version` = build Forge (révision `0012`) ; `motd` de 256 caractères sur deux lignes (révision `0019`, [ADR 0040](adr/0040-identite-du-serveur.md)) |
| `fk_games` | un serveur Fallen Kingdom : combat, joueurs prévus (2 à 40), côté de la carte (500 à 2 000), maître du jeu, équipes et règles voulues, équipes créées par MineControl, sauvegarde « Avant la partie » ; supprimée avec le serveur (révision `0020`, [ADR 0042](adr/0042-fallen-kingdom.md)) |
| `server_runs` | une ligne par exécution (PID, heure de création du processus, fin, raison) ; une seule ouverte par serveur |
| `events` | journal des événements ; conservé quand le serveur est supprimé |
| `console_commands` | commandes tapées dans la console (200 dernières par serveur, [ADR 0015](adr/0015-console-temps-reel.md)) |
| `backups` | sauvegardes terminées : type, libellé, version, taille, nombre de fichiers, sha256 ([ADR 0018](adr/0018-sauvegardes.md)) |
| `backup_schedules` | sauvegardes automatiques d'un serveur : intervalle et nombre gardé ; pas de ligne = désactivées |
| `installed_plugins` | plugins (Paper) ou mods (Fabric, NeoForge, Forge) installés depuis Modrinth ou Hangar : projet, version, fichier, taille, empreinte ([ADR 0020](adr/0020-plugins-paper.md), [ADR 0024](adr/0024-serveurs-fabric-et-mods.md)) |
| `installed_datapacks` | datapacks installés depuis Modrinth (révision `0016`) : projet, version, fichier, taille, SHA-512 ([ADR 0034](adr/0034-datapacks.md)) |
| `server_modpacks` | modpack d'un serveur (révision `0010`) : origine, projet et version Modrinth, Minecraft, loader, fichier, `contents` (fichiers écrits avec leurs empreintes) ([ADR 0025](adr/0025-modpacks-modrinth.md)) |

Les dates sont stockées en UTC (`db/types.py`). Les contraintes de la base
doublent les règles vérifiées par `ServerService` et `EventService`.

## Catalogue des versions

([ADR 0009](adr/0009-catalogue-des-versions.md), [ADR 0012](adr/0012-sources-et-cache-du-catalogue.md))

| Module | Rôle |
|---|---|
| `services/remote.py` | téléchargement JSON : HTTPS vers les hôtes officiels, `User-Agent` identifié, limite de taille, sha1, cache disque, repli hors ligne |
| `services/catalog.py` | manifeste Mojang : versions avec serveur, release ou snapshot, historique, Log4Shell, Java requis |
| `services/paper.py` | Paper (Fill v3) : versions couvertes, support, dernier build stable et son sha256 |
| `services/fabric.py` | Fabric (`meta.fabricmc.net`) : versions couvertes, dernier loader stable, profil serveur (classe principale, bibliothèques Maven) ([ADR 0024](adr/0024-serveurs-fabric-et-mods.md)) |
| `services/neoforge.py` | NeoForge (`maven.neoforged.net`) : builds publiés, version de Minecraft lue dans le numéro, dernier build stable ([ADR 0026](adr/0026-serveurs-neoforge.md)) |
| `services/loader_install.py` | installateur officiel d'un loader (NeoForge, Forge) : téléchargé et vérifié (sha512), exécuté avec un Java géré, arguments fixes, sans shell, 15 min au plus ; réussite vérifiée sur le disque |
| `services/neoforge_install.py` | NeoForge : installateur de `maven.neoforged.net`, réussite vérifiée par `win_args.txt` |
| `services/forge.py` | Forge (`files.minecraftforge.net`) : builds recommandés et derniers par version, à partir de 1.13 ([ADR 0027](adr/0027-serveurs-forge.md)) |
| `services/forge_install.py` | Forge : installateur de `maven.minecraftforge.net` ; lancement par `win_args.txt` (1.17+) ou `forge-<mc>-<build>.jar` (1.13 à 1.16.5) |

Le client HTTP est créé au démarrage et fermé à l'arrêt. Les routes du
catalogue sont synchrones (pool de threads) car elles peuvent attendre le
réseau. Si Paper échoue, le catalogue Mojang reste servi avec une
disponibilité Paper « inconnue ».

## Java

([ADR 0008](adr/0008-java-adoptium.md), [ADR 0013](adr/0013-environnements-java-geres.md))

| Module | Rôle |
|---|---|
| `services/java_detection.py` | Java déjà installés (`JAVA_HOME`, `PATH`, registre, dossiers d'installation), lus dans leur fichier `release` sans les exécuter ; pour information |
| `services/adoptium.py` | API Adoptium : LTS disponibles, dernier JRE Temurin Windows `.zip` et son sha256 |
| `services/java_runtimes.py` | `RuntimeStore` : Java gérés dans `runtimes/<id>/` (+ `minecontrol-runtime.json`) ; installation vérifiée et atomique, suppression, nettoyage au démarrage |
| `services/java_installs.py` | `JavaInstaller` : installations en arrière-plan (2 au plus), progression en mémoire, annulation |
| `services/java_selection.py` | `JavaSelector` : plus petite LTS ≥ Java requis, et le Java installé correspondant |

Seuls les Java de `runtimes/` servent aux serveurs. L'installateur est créé
au démarrage ; à l'arrêt, les installations en cours sont annulées avant la
fermeture du client HTTP.

## Serveurs

([ADR 0002](adr/0002-cycle-de-vie-des-serveurs.md), [ADR 0010](adr/0010-processus-java-sous-windows.md), [ADR 0014](adr/0014-creation-et-cycle-de-vie-des-serveurs.md))

| Module | Rôle |
|---|---|
| `services/downloads.py` | téléchargement vérifié commun (hôtes autorisés, taille, sha1/sha256/sha512, annulation) et renommage avec reprise |
| `services/server_files.py` | jar à installer (Mojang, dernier build stable de Paper, ou Fabric : jar de Mojang, bibliothèques et `server.jar` de lancement écrit par MineControl ; NeoForge : build stable, Forge : build recommandé, installés par leur installateur) et son installation atomique dans le dossier du serveur |
| `services/server_creation.py` | vérifie une création auprès du catalogue et choisit la LTS Java |
| `services/server_installs.py` | `ServerInstaller` : installations en arrière-plan (2 au plus), progression en mémoire ; Fabric API pour un nouveau serveur Fabric ; installateur de NeoForge ou de Forge (phase `running_installer`) |
| `services/fabric_api.py` | Fabric API depuis Modrinth, vérifiée, pendant l'installation d'un serveur Fabric ; un échec ne bloque pas le serveur |
| `services/modpacks.py` | lecture et vérification d'un `.mrpack` sans rien écrire : loader (Fabric, NeoForge, Forge 1.13+) et sa version, hôtes autorisés, chemins sûrs, fichiers de MineControl et des installateurs protégés, tailles bornées ([ADR 0025](adr/0025-modpacks-modrinth.md), [ADR 0028](adr/0028-modpacks-neoforge-et-forge.md)) |
| `services/modpack_catalog.py` | `ModpackCatalog` : modpacks Fabric, NeoForge et Forge de Modrinth (filtre par loader), versions, `.mrpack` vérifiable ; rien en cache |
| `services/modpack_installs.py` | packs reçus (`cache/uploads`, provenance notée), version du loader publiée (`check_pack_loader`), création d'un serveur depuis un pack, pose des fichiers vérifiés, fusion prudente de `server.properties` |
| `services/modpack_updates.py` | plan de mise à jour (pack installé, nouveau pack, disque), même loader exigé, et application après vérification de tous les nouveaux fichiers ; changements de l'utilisateur gardés |
| `services/server_properties.py` | `server.properties` (clés de MineControl seulement, ASCII) et `eula.txt` |
| `services/server_management.py` | modification, acceptation de l'EULA, suppression confirmée |
| `services/log4shell.py` | protections Log4Shell de Mojang pour les versions Vanilla vulnérables |
| `services/processes.py` | `ProcessManager` : lancement isolé, lecture de la sortie, `Done (…)!`, commandes sur l'entrée standard, arrêt, redémarrage, arrêt forcé, fermeture ; NeoForge et Forge 1.17+ lancés par `@libraries/…/win_args.txt`, Forge 1.13 à 1.16.5 par son jar |
| `services/console.py` | `ConsoleHub` : 2 000 dernières lignes nettoyées et numérotées par serveur, réveil des lecteurs ; `ConsoleReader` : sortie en mémoire, sinon fin de `logs/latest.log` |
| `services/console_commands.py` | validation d'une commande (une ligne, 1 000 caractères) et historique (200 par serveur) |
| `services/orphans.py` | `OrphanManager` : orphelins trouvés au démarrage (PID + heure de création + `server.jar`, fichier d'arguments NeoForge ou Forge, ou jar Forge + dossier), arrêt par MSMP ou forcé |
| `services/msmp.py` | client MSMP : adresse et secret lus dans `server.properties`, vérification que le processus du serveur écoute bien sur le port, connexion gardée ouverte (`MsmpSession`), arrêt, liste des joueurs |
| `services/metrics.py` | `MetricsSampler` : CPU et mémoire de chaque processus en marche toutes les 5 s, dernière heure en mémoire ([ADR 0016](adr/0016-monitoring-des-serveurs.md)) |
| `services/players.py` | joueurs connectés : MSMP (1.21.9+), sinon estimés d'après les lignes « joined/left the game » de la console |
| `services/player_lists.py` | whitelist, opérateurs et bannissements lus dans les fichiers de Minecraft (JSON, ou `.txt` avant 1.7.6), sans jamais les écrire ([ADR 0017](adr/0017-gestion-des-joueurs.md)) |
| `services/player_actions.py` | `PlayerActions` : commande console construite à partir de parties vérifiées, puis relecture des listes pendant 3 s |
| `services/backup_archive.py` | fichiers à sauvegarder (sans `server.jar`, journaux, caches ni liens) et écriture du `.zip` via `.partial` ([ADR 0018](adr/0018-sauvegardes.md)) |
| `services/backup_live.py` | `ConsoleSaver` : `save-off`, `save-all flush` et attente de la confirmation du serveur, puis `save-on` |
| `services/backup_restore.py` | contrôle du SHA-256 et des chemins, extraction, reprise des échanges interrompus avant nettoyage ([ADR 0043](adr/0043-stabilisation.md)) |
| `services/backups.py` | `BackupManager` : une opération à la fois par serveur, en arrière-plan, progression en mémoire, verrou partagé avec le démarrage ; restauration ; rétention |
| `services/backup_schedule.py` | réglage des sauvegardes automatiques et `BackupScheduler` (chaque minute) |
| `services/property_editor.py` | `PropertyEditor` : clés connues de `server.properties` (type, limites, catégorie), validation, clés gérées verrouillées ([ADR 0019](adr/0019-configuration-et-fichiers.md)) |
| `services/file_browser.py` | chemins vérifiés (`locate` : noms, liens, confinement), liste d'un dossier, lecture d'un fichier texte avec son encodage |
| `services/file_manager.py` | `FileManager` : écriture sur la version lue, envoi, dossiers, renommage, suppression sans suivre les liens ; fichiers protégés, mondes en lecture seule serveur en marche |
| `services/plugins.py` | `PluginManager` : jars de `plugins/` (ou de `mods/`, selon l'`AddonKind`), descripteur lu en YAML `BaseLoader`, activation par renommage, suppression confirmée ([ADR 0020](adr/0020-plugins-paper.md)) |
| `services/mods.py` | `FABRIC_MODS` : lecture de `fabric.mod.json` et des jars imbriqués, mods réservés aux joueurs, jars d'un autre loader ([ADR 0024](adr/0024-serveurs-fabric-et-mods.md)) |
| `services/toml_mods.py` | lecture commune des mods décrits en TOML (`neoforge.mods.toml`, `mods.toml`) et de leurs jars imbriqués, dépendances côté serveur, jars d'un autre loader ([ADR 0026](adr/0026-serveurs-neoforge.md), [ADR 0027](adr/0027-serveurs-forge.md)) |
| `services/neoforge_mods.py` | `NEOFORGE_MODS` : `neoforge.mods.toml`, ou `mods.toml` de NeoForge 20.2 à 20.4 |
| `services/forge_mods.py` | `FORGE_MODS` : `mods.toml` ; un jar NeoForge seul est d'un autre loader |
| `services/plugin_catalog.py` | `PluginCatalog` : recherche Modrinth et Hangar (catégories traduites, tri, fusion des doublons), versions compatibles, adresses de téléchargement et d'icônes vérifiées ; rien en cache ; cibles `FABRIC_CATALOG`, `NEOFORGE_CATALOG` et `FORGE_CATALOG` pour les mods (Modrinth, `server_side!=unsupported`) |
| `services/plugin_installer.py` | `PluginInstaller` : installation et mise à jour vérifiées par l'empreinte publiée, vérification des mises à jour, table `installed_plugins` |
| `services/diagnostics.py` | `Diagnostics` : causes probables lues dans la sortie de la dernière exécution et son rapport de plantage, règles écrites à la main ([ADR 0021](adr/0021-diagnostic-et-performances.md)) |
| `services/tps.py` | `TpsProbe` : commande `tps` ou `tick query`, lecture de la réponse du serveur seulement ; `TpsReadings` : dernière mesure en mémoire |
| `services/jvm_options.py` | options Java du profil « Optimisé » (G1), communes à Java 8 à 25, selon la mémoire maximale |
| `services/recommendations.py` | règles des recommandations (mémoire, options Java, distances), à partir de faits seulement |
| `services/lifecycle.py` | `Lifecycle` : état réel d'un serveur (relance ou redémarrage prévu compris) et routage de chaque action (commandes comprises) vers le bon gestionnaire |
| `services/crash_restarts.py` | `CrashRestarter` : relance d'un serveur planté, 3 fois en 10 min au plus, puis abandon signalé ([ADR 0023](adr/0023-fiabilite-en-marche.md)) |
| `services/daily_restarts.py` | `DailyRestarts` : redémarrage quotidien à l'heure du PC, joueurs prévenus par `say` 5 min, 1 min, 30 s et 10 s avant |
| `services/autostart.py` | `AutoStart` : au lancement, les serveurs choisis démarrent un par un, jamais sans EULA acceptée |
| `services/upnp.py` | client UPnP IGD minimal : recherche SSDP sur chaque carte du réseau local, adresse publique, redirections TCP ([ADR 0032](adr/0032-jouer-avec-des-amis.md)) |
| `services/friends.py` | contrôle de la liste blanche ou de l’accord public, renouvellement du bail et nouvelle tentative après un échec de fermeture |
| `services/firewall.py` | règle du pare-feu Windows par `netsh`, après la confirmation de Windows |
| `services/player_stats.py` | lecture des statistiques des joueurs (`<monde>/stats/<uuid>.json`, formats 1.7.2 à aujourd'hui, 5 Mo au plus) ([ADR 0033](adr/0033-statistiques-des-joueurs.md)) |
| `services/stat_history.py` | `StatHistory` : photos quotidiennes, à l'arrêt et au lancement (table `player_stat_snapshots`), base d'une période |
| `services/stat_names.py` | `StatNames` : noms français de la traduction officielle (sha1 vérifié, en cache) et des jars de mods |
| `services/stats_report.py` | `StatsReport` : records, totaux, classement et fiche d'un joueur pour une période |
| `services/datapacks.py` | `DatapackManager` : datapacks du monde, désactivation (`.zip.disabled` ou `datapacks-disabled/`), suppression, génération repérée ([ADR 0034](adr/0034-datapacks.md)) |
| `services/datapack_installer.py` | `DatapackInstaller` : installation et mise à jour vérifiées depuis Modrinth, table `installed_datapacks` |
| `services/datapack_changes.py` | `DatapackChanges` : changements à appliquer par `reload`, effacés au démarrage |
| `services/server_package.py` | format `.minecontrol.zip` : écriture, lecture vérifiée (noms attendus seulement), extraction d'une sauvegarde avec son sha256 ([ADR 0035](adr/0035-export-import-serveur.md)) |
| `services/server_export.py` | sauvegarde fraîche puis transfert privé incluant la configuration Fallen Kingdom ou export de carte, conservé au maximum 24 h |
| `services/map_export.py` | sélection des fichiers de terrain et de niveau à partir de la sauvegarde vérifiée |
| `services/mod_share.py` | `share_view` (mods activés reconnus sur Modrinth par sha512, côté joueurs, mods des joueurs d'un modpack) et `ModSharer` (`.mrpack` relu, `.zip` avec LISEZMOI, dans `cache/shares`, gardés 24 h) ([ADR 0037](adr/0037-partage-des-mods.md)) |
| `services/pregen.py` | Chunky : lecture de sa progression dans la console, `PregenController` (génération quand le serveur est vide, pause dès qu'un joueur arrive, préparation à la création), installation de Chunky ([ADR 0039](adr/0039-pre-generation.md)) |
| `services/fk_layout.py`, `fk_commands.py`, `fk_console.py` | Fallen Kingdom sans base ni réseau : taille de la carte, bases, répartitions ; commandes `/fk` construites de parts vérifiées, règles et modèles ; `FkTracker`, état de la partie lu en console ([ADR 0042](adr/0042-fallen-kingdom.md)) |
| `services/fk_hanami.py`, `nbt.py` | carte livrée avec MineControl : lit `assets/hanami.xz` (dessiné par `tools/fkmap`), écrit un monde 1.8 ou 1.20, donne le camp de chaque équipe et les emplacements de coffres ([ADR 0067](adr/0067-carte-fk-hanami.md)) |
| `services/fk_setup.py`, `fallen_kingdom.py` | plugins d'un serveur FK à la création ; `FallenKingdom` : équipes, joueurs prévus, règles en attente, « Préparer », bases, partie et sauvegarde « Avant la partie » |
| `services/server_icon.py` | icône du serveur : décodage sûr par Pillow (limite de pixels, bombes refusées), recadrage et mise à 64 × 64, écriture atomique de `server-icon.png` ([ADR 0040](adr/0040-identite-du-serveur.md)) |
| `services/performance_mods.py` | table des mods de performance par loader, `install_performance_mods` (version la plus récente, SHA-512, dépendances requises, échecs notés), disponibilité pour l'assistant ([ADR 0038](adr/0038-serveur-optimise.md)) |
| `services/server_import.py` | `ServerImporter` : vérifications, création ajustée (nom, port, mémoire), installation, sauvegardes et restauration ; rien ne reste après un échec |
| `api/console_ws.py` | WebSocket de la console : instantané, lignes regroupées (100 ms, 500 au plus), reprise ([ADR 0015](adr/0015-console-temps-reel.md)) |

Les processus en marche ne sont connus que du backend, en mémoire (un seul
worker). Chaque exécution est inscrite dans `server_runs`, avec sa raison de
fin : demandée, plantage, forcée, fermeture de MineControl, orphelin arrêté
ou perdue. Les événements `server.*` alimentent le journal.

La console ([ADR 0015](adr/0015-console-temps-reel.md)) ne garde la sortie
qu'en mémoire : pour un serveur qui n'a pas tourné depuis le lancement de
MineControl, elle montre la fin de `logs/latest.log`. Les commandes passent
par l'API REST, jamais par la WebSocket.

Le monitoring ([ADR 0016](adr/0016-monitoring-des-serveurs.md)) mesure les
processus en marche toutes les 5 s et garde la dernière heure en mémoire. Rien
n'est envoyé à la console pour compter les joueurs ; le TPS n'est pas mesuré.

La gestion des joueurs ([ADR 0017](adr/0017-gestion-des-joueurs.md)) lit les
listes dans les fichiers de Minecraft et ne les écrit jamais : chaque
modification est une commande console envoyée à un serveur en marche, puis
les fichiers sont relus pour savoir si elle a été appliquée.

Les sauvegardes ([ADR 0018](adr/0018-sauvegardes.md)) sont des `.zip` du
dossier du serveur dans `backups/<id>/`. Un serveur en marche enregistre
d'abord ses mondes et cesse de les écrire pendant la copie. Une restauration
sauvegarde d'abord le dossier actuel, puis l'échange par renommages.

La configuration et les fichiers ([ADR 0019](adr/0019-configuration-et-fichiers.md))
se modifient depuis la page du serveur, y compris quand il tourne : les
changements sont pris en compte au prochain démarrage, sauf pour les mondes,
en lecture seule tant que le serveur n'est pas arrêté. Chaque écriture prend
le verrou des sauvegardes.

Les plugins ([ADR 0020](adr/0020-plugins-paper.md)) ne concernent que Paper.
Ils viennent de Modrinth ou de Hangar, sont téléchargés dans `cache/uploads`
puis vérifiés par l'empreinte publiée avant d'entrer dans `plugins/`. Les
mises à jour sont seulement proposées : l'utilisateur choisit de les
appliquer.

Les mods ([ADR 0024](adr/0024-serveurs-fabric-et-mods.md),
[ADR 0026](adr/0026-serveurs-neoforge.md), [ADR 0027](adr/0027-serveurs-forge.md))
concernent Fabric, NeoForge et Forge. Ils passent par le même code, sur
`mods/`, avec Modrinth pour seule source ; seule la lecture des jars change
(`FABRIC_MODS`, `NEOFORGE_MODS`, `FORGE_MODS`). Un serveur avec un de ces
loaders a l'onglet Mods à la place de l'onglet Plugins.

Un serveur peut aussi être créé depuis un modpack Modrinth
([ADR 0025](adr/0025-modpacks-modrinth.md)) : le `.mrpack` est lu et vérifié
avant tout, puis gardé dans `modpacks/`. Le pack donne le loader du serveur
(Fabric, NeoForge ou Forge) et sa version exacte
([ADR 0028](adr/0028-modpacks-neoforge-et-forge.md)). Sa mise à jour passe par
l'installeur : sauvegarde, téléchargement vérifié de tout le nouveau pack,
nouvelle version du loader si besoin (installateur officiel relancé pour
NeoForge et Forge), puis écriture des seuls fichiers que l'utilisateur n'a pas
changés.

## Données utilisateur

Hors du dépôt, dans `%LOCALAPPDATA%\MineControl` par défaut
([ADR 0003](adr/0003-dossier-de-donnees.md)) :

```text
MineControl/
  database/minecontrol.db     (+ pre-migration/ : 5 dernières copies)
  servers/<id>/               un dossier par serveur, nommé par son identifiant :
                              server.jar, server.properties, eula.txt (si acceptée),
                              Fabric : minecraft-server.jar, libraries/, mods/,
                              NeoForge, Forge : libraries/ (dont win_args.txt), mods/,
                              journal de l'installateur ; Forge 1.13 à 1.16.5 :
                              forge-<mc>-<build>.jar,
                              monde et fichiers créés par Minecraft
  cache/                      catalogue Mojang, Paper et Adoptium (JSON, régénérable)
  cache/uploads/              envois, plugins et modpacks en cours de téléchargement (vidé au démarrage)
  cache/exports/              serveurs exportés, gardés 24 h (vidé au démarrage)
  cache/shares/               mods préparés pour les joueurs, gardés 24 h (vidé au démarrage)
  cache/imports/              sauvegardes d'un import vérifiées, avant leur serveur (vidé au démarrage)
  cache/installers/           installateur NeoForge ou Forge, le temps de son exécution
  runtimes/<id>/              Java Temurin installés par MineControl, ou fiche d'un Java de Linux
  backups/<id>/<backup>.zip   sauvegardes d'un serveur (supprimées avec lui)
  modpacks/<id>.mrpack        modpack d'un serveur, donné aux joueurs (supprimé avec lui)
  logs/
```

Tout chemin construit à partir d'une donnée externe passe par
`resolve_within()`. Sont refusés : `..`, les chemins absolus ou UNC, les flux
NTFS (`fichier:flux`), les noms réservés (`CON`, `NUL`…) et les jonctions qui
pointent hors du dossier autorisé.

## Sécurité

- Écoute sur 127.0.0.1 uniquement ; l'adresse n'est pas configurable.
- `LocalOnlyMiddleware` ([ADR 0005](adr/0005-protection-api-locale.md)) :
  - en-tête `Host` hors adresses locales → 400 (contre le DNS rebinding) ;
  - `Origin` différente de MineControl ou de Vite → 403 (contre les requêtes
    d'autres sites, WebSockets compris).
- Accès à distance ([ADR 0031](adr/0031-acces-a-distance.md)) : désactivé par
  défaut. Une fois activé, Tailscale Serve transmet les appareils du réseau
  privé à 127.0.0.1 :
  - leur `Host` (le nom Tailscale) est accepté seulement tant que l'accès est
    activé ;
  - `RemoteSessionMiddleware` exige une session, ouverte par mot de passe
    (`scrypt`, essais limités, cookie `HttpOnly`, `Secure`, `SameSite=Strict`) ;
  - les consoles ouvertes sont fermées à l’expiration ou à la révocation de leur session,
  - les réglages de l’accès ne se changent que depuis le PC.
- Jouer avec des amis ([ADR 0032](adr/0032-jouer-avec-des-amis.md)) : seul le
  port Minecraft d'un serveur avec l'option « Ouvrir sur Internet » est ouvert sur
  la box, par UPnP, tant qu'il tourne (`services/upnp.py`,
  `services/friends.py`). Sans liste blanche, un accord explicite est requis.
  Un échec de fermeture reste visible tant que la box ne confirme pas le retrait.
  La box n'est contactée que sur le réseau local
  (XML limité à 64 Kio). Le bouton pare-feu lance `netsh` avec des arguments
  fixes, après la confirmation de Windows, et seulement depuis le PC
  (`services/firewall.py`).
- Requêtes sortantes : HTTPS seulement, vers Mojang (traductions comprises, `resources.download.minecraft.net`), Paper, Fabric, NeoForge, Forge, Adoptium, Modrinth et Hangar (liste
  fermée, redirections comprises), réponses limitées à 16 Mo et validées par
  Pydantic. Les paquets Java ne sont téléchargés que depuis GitHub, avec
  vérification de la taille et du sha256 ; leur extraction est protégée contre
  la traversée de chemin et les archives démesurées. Les jars des serveurs ne
  viennent que de `piston-data.mojang.com`, `launcher.mojang.com` et
  `fill-data.papermc.io`, vérifiés par sha1 ou sha256 ; ceux de Fabric de
  `meta.fabricmc.net` (profil) et `maven.fabricmc.net`, vérifiés par
  l'empreinte du profil ou le `.sha512` de Maven. L'installateur de NeoForge
  ne vient que de `maven.neoforged.net`, vérifié par son `.sha512` ; il
  télécharge lui-même, en les vérifiant, le jar de Mojang et les
  bibliothèques (`libraries.minecraft.net`, `maven.neoforged.net`). Celui de
  Forge, de même, ne vient que de `maven.minecraftforge.net`, et ses builds
  sont lus sur `files.minecraftforge.net`.
- Plugins : recherche sur `api.modrinth.com` et `hangar.papermc.io` ; fichiers
  seulement depuis `cdn.modrinth.com` et `hangarcdn.papermc.io`, vérifiés par
  le sha512 ou le sha256 publié. Une version sans empreinte (hébergée
  ailleurs) n'est jamais installée. Le descripteur d'un jar est lu sans rien
  exécuter (YAML `BaseLoader`, JSON pour `fabric.mod.json`, TOML pour `neoforge.mods.toml` et `mods.toml`, 256 Kio au
  plus). Les mods suivent les mêmes règles, avec Modrinth seul. Un modpack
  ne télécharge que depuis les hôtes du format `.mrpack` (`cdn.modrinth.com`,
  GitHub, GitLab), chaque fichier vérifié par son sha512 ; il n'écrit jamais
  les fichiers de MineControl, ni ceux des installateurs (`run.bat`,
  `user_jvm_args.txt`, jars de Forge et NeoForge), ni les clés réseau de
  `server.properties`. L'interface
  ne charge d'images que depuis ces CDN, sans dire quelle page les demande.
- Rien de ce qui est téléchargé ou détecté n'est exécuté par MineControl à
  l'installation, sauf l'installateur officiel de NeoForge ou de Forge :
  vérifié par sha512, lancé avec un Java géré, des arguments fixes, sans
  shell et 15 min au plus ([ADR 0026](adr/0026-serveurs-neoforge.md),
  [ADR 0027](adr/0027-serveurs-forge.md)). Les serveurs ne sont lancés qu'à la demande de
  l'utilisateur, avec un Java géré, et seulement après qu'il a accepté l'EULA.
- MSMP (gestion des serveurs 1.21.9+) n'écoute que sur 127.0.0.1, avec un
  secret aléatoire par serveur. Ce secret n'est envoyé que si c'est bien le
  processus du serveur qui écoute sur le port.
- MineControl n'active RCON que pour son diagnostic, sur un Paper qui sait le limiter
  à 127.0.0.1, avec un mot de passe aléatoire refait à chaque démarrage et retiré des
  sauvegardes ([ADR 0104](adr/0104-diagnostic-d-un-serveur.md)). L'utilisateur peut
  régler le sien, avec un avertissement : MineControl n'y touche pas, et le mot de
  passe n'est jamais renvoyé à l'interface.
- MineControl ne modifie jamais le pare-feu : il l'explique et donne les
  commandes ([ADR 0014](adr/0014-creation-et-cycle-de-vie-des-serveurs.md)).
- Actions destructrices (suppression, arrêt forcé, restauration) confirmées en
  répétant le nom du serveur ; suppression d'une sauvegarde confirmée.
- Restauration : sha256 de l'archive et chaque nom de fichier vérifiés avant
  d'écrire quoi que ce soit ; les sauvegardes ne suivent ni liens ni
  jonctions ; l'EULA n'est jamais acceptée par une restauration.
- Validation Pydantic de toutes les entrées ; aucune commande système reçue du
  frontend ; processus lancés sans shell.
- Les commandes de la console vont sur l'entrée standard du serveur
  Minecraft, sur une seule ligne, sans caractère de contrôle. La sortie des
  serveurs est affichée comme du texte, jamais comme du HTML.
- Les actions sur les joueurs ne reprennent jamais le texte saisi tel quel :
  nom (1 à 16 lettres, chiffres ou `_`), adresse IPv4 et raison sur une ligne
  sont vérifiés avant de construire la commande. Bannir et expulser sont
  confirmés dans l'interface.
- Gestionnaire de fichiers : chaque nom du chemin est vérifié, aucun lien ni
  jonction n'est suivi, et le chemin résolu doit rester dans le dossier du
  serveur. `server.jar`, `eula.txt` et `server.properties` ne s'y modifient
  jamais. Les téléchargements sont des pièces jointes `nosniff`, jamais
  affichées. Une suppression est confirmée par le nom.
- `server.properties` : valeurs vérifiées selon leur type, une ligne sans
  caractère de contrôle ; les clés écrites par MineControl (port, MSMP…) ne
  se modifient pas depuis l'éditeur.

## Frontend

- **Données** : TanStack Query, avec un rafraîchissement régulier (`/system`
  toutes les 3 s, `/servers` toutes les 5 s, `/health` et `/events` toutes
  les 10 s ; le catalogue est chargé une fois puis filtré dans le navigateur ;
  une installation (Java ou serveur) en cours est suivie chaque seconde, et
  `/servers` aussi tant qu'un serveur démarre, s'arrête ou s'installe ; les
  mesures d'un serveur, toutes les 5 s comme le backend).
- **Serveurs** : assistant de création en trois étapes (`/servers/new` :
  version, réglages, confirmation avec l'EULA), ou depuis un modpack
  (`/servers/new/modpack` : catalogue ou fichier `.mrpack`), puis suivi de
  l'installation ; pour un pack NeoForge ou Forge, l'assistant attend le Java
  du serveur. L'onglet Mods d'un serveur de modpack (Fabric, NeoForge ou Forge)
  commence par sa carte Modpack (pack des joueurs, mise à jour avec son plan).
  Chaque carte de `/servers` montre l'état réel et les seules actions possibles
  à ce moment. La page d'un serveur (`/servers/{id}`) montre sa console en
  direct (WebSocket avec reconnexion et reprise), colorée par niveau, avec une
  recherche, un défilement qui se met en pause quand on remonte, et la saisie
  des commandes avec l'historique ↑/↓. Elle montre aussi ses mesures : tuiles
  (processeur, mémoire, joueurs, durée, TPS en direct, ou mesuré sur clic) et graphiques de
  la dernière heure, un par mesure. Ses sections sont des onglets (Console,
  Joueurs, Sauvegardes, Réglages, Plugins ou Mods selon le logiciel, Fichiers, Diagnostic) ; l'onglet
  ouvert est dans l'adresse (`?onglet=`) et seul lui charge ses données. Un
  encadré de diagnostic s'affiche au-dessus quand la dernière exécution a
  planté ou ralenti. L'onglet Réglages commence par les recommandations
  (appliquées sur clic) et la configuration du serveur arrêté. Le tableau de bord additionne ce qu'utilisent les
  serveurs en marche et donne l'état de chacun ; un serveur pas encore mesuré
  est signalé, jamais compté pour zéro. Les types viennent du schéma
  OpenAPI (`npm run api:types`) : pas de type d'API écrit à la main.
- **États** : chacun est explicite (chargement, vide, erreur avec bouton
  Réessayer, données non actualisées). Aucune valeur simulée : le graphique ne
  montre que les mesures prises depuis l'ouverture de la page.
- **Design** ([ADR 0022](adr/0022-design-system.md)) : interface sombre, avec
  quatre thèmes et huit accents définis par des variables CSS dans
  `src/index.css`, et les composants shadcn/ui et Radix. Hanami est le thème
  par défaut ([ADR 0057](adr/0057-theme-hanami.md)). Les contrastes de chaque
  combinaison sont calculés par `npm run check:contrast` (texte 4,5:1, contours et
  focus 3:1) ; les couleurs des graphiques sont validées (contraste,
  daltonisme) ; ajouter une série demande de relancer la validation.
  Composants communs : `PageHeader`, `Notice`, `ConfirmDialog` (toute action
  destructrice), `Toaster` et `notify` (ce qui se termine en arrière-plan,
  jamais les erreurs), `ServerLogo` ([ADR 0036](adr/0036-logos.md)) et `MineControlLogo` (ADR 0057).
  Sur un téléphone, la navigation est un tiroir. La vitrine `/design` n'existe qu'en développement.
- **Production** : une seule origine, car le backend sert `frontend/dist`
  ([ADR 0007](adr/0007-origine-unique-en-production.md)). En développement,
  Vite (`127.0.0.1:5173`) relaie `/api` et `/ws` vers le backend.

## Points de vigilance Windows (appliqués par `services/processes.py`)

- `Popen.terminate()` tue brutalement le processus (TerminateProcess) : on arrête
  un serveur en envoyant `stop` sur son entrée standard.
- Java doit être lancé avec `CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW`,
  sinon le Ctrl+C de la console (ou un rechargement de uvicorn) l'atteint aussi.
- Préférer `subprocess.Popen` et des threads de lecture à
  `asyncio.create_subprocess_exec` : uvicorn `--reload` utilise une boucle
  d'événements qui ne gère pas les sous-processus sur Windows.
- Processus orphelins : on les identifie par le couple PID + heure de création.
- Forcer l'encodage UTF-8 de la JVM ; gérer les fichiers verrouillés (WinError 32).
- Pare-feu : Windows demande d'autoriser chaque `java.exe` au premier
  lancement ; MineControl l'explique sans créer de règle. Plages de ports
  exclues par Windows : `netsh int ipv4 show excludedportrange protocol=tcp`.
