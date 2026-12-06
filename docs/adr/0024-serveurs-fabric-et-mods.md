# 0024 – Serveurs Fabric et mods

- **Statut** : acceptée, implémentée (phase 17) — 2026-12-06
- **Précise** : [ADR 0014](0014-creation-et-cycle-de-vie-des-serveurs.md)
  (création et installation des serveurs) et
  [ADR 0020](0020-plugins-paper.md) (plugins : catalogue, installation
  vérifiée, mises à jour proposées)

## Contexte

Vanilla et Paper sont en place. Beaucoup de joueurs veulent des mods :
optimisation (Lithium, FerriteCore), chat vocal, nouveaux contenus. Fabric
est le loader le plus léger et suit vite les nouvelles versions ; NeoForge et
Forge viendront peut-être plus tard.

Choix validés au questionnaire :

- créer un serveur Fabric ; onglet Mods avec catalogue, mods installés et
  mises à jour ;
- Modrinth seul comme source ;
- Fabric API proposée à la création, cochée par défaut ;
- mods réservés au jeu des joueurs masqués du catalogue ; ceux que chaque
  joueur doit aussi installer sont signalés.

## Décision

### Versions et installation d'un serveur Fabric

- `services/fabric.py` lit `meta.fabricmc.net/v2/versions` : versions du jeu
  couvertes (`/game`, cache `fabric-game`), dernier loader stable
  (`/loader`), profil serveur
  (`/loader/{jeu}/{loader}/server/json`) : classe principale et
  bibliothèques Maven. Le catalogue des versions indique Fabric pour chaque
  version (`fabric`, `fabric_only`), et le détail donne le loader et le
  nombre de bibliothèques.
- Migration `0009` : `servers.software` accepte `fabric`, et la colonne
  `loader_version` garde le loader installé. SQLite ne sait pas changer une
  contrainte `CHECK` : la table est reconstruite à la main depuis sa propre
  définition, ce qui garde la collation `NOCASE` du nom. Le retour arrière
  est refusé s'il existe un serveur Fabric.
- Installation (`services/server_files.py`) : le jar de Mojang devient
  `minecraft-server.jar`. Chaque bibliothèque vient de `maven.fabricmc.net`,
  vérifiée par l'empreinte du profil, sinon par le `.sha512` publié à côté
  sur Maven. Elle est rangée dans `libraries/`.
- MineControl écrit lui-même `server.jar` en dernier. Ce jar ne contient
  qu'un manifeste (`Main-Class` : le lanceur de Fabric, `Class-Path` : les
  bibliothèques) et `fabric-server-launch.properties`. Il n'y a donc pas
  d'installateur à exécuter, et le lancement reste `java -jar server.jar`,
  comme pour les autres serveurs. Le premier démarrage crée `.fabric/`.
- Les sauvegardes ignorent `minecraft-server.jar` et `.fabric/`. Le
  gestionnaire de fichiers protège `minecraft-server.jar` et
  `fabric-server-launcher.properties`.

### Mods installés

- Le code des plugins est commun : un `AddonKind` précise le dossier
  (`plugins/` ou `mods/`), le logiciel, la lecture d'un jar et les codes
  d'erreur. `FABRIC_MODS` décrit les mods.
- Un mod se décrit dans `fabric.mod.json` (id, nom, version, auteurs,
  dépendances, environnement). Seule cette entrée est lue, en JSON, 256 Kio
  au plus ; le jar n'est jamais exécuté ni extrait.
- Les mods contenus dans un autre mod (jar-in-jar, comme les modules de
  Fabric API) sont lus en mémoire, sur un seul niveau et 32 Mio au plus.
  Leurs ids comptent comme fournis : un mod qui demande un module de Fabric
  API n'est pas signalé comme incomplet. Le jeu, le loader, Java et
  MixinExtras sont fournis par le serveur.
- Sont signalés : dépendance absente, doublon du même id, mod réservé au jeu
  des joueurs (`environment: client`), jar fait pour Forge, NeoForge ou
  Quilt.
- Routes `/servers/{id}/mods` : liste, activation par renommage en
  `.jar.disabled`, suppression confirmée (les réglages restent dans
  `config/`). Un serveur Vanilla ou Paper répond `mods_not_supported`, et un
  serveur Fabric n'accepte pas de plugins.

### Catalogue et mises à jour

- Le catalogue des plugins reçoit une cible (`CatalogTarget`).
  `FABRIC_CATALOG` désigne Modrinth seul, les projets de type `mod` et le
  loader `fabric`.
- Le filtre `server_side!=unsupported` masque les mods qui ne tournent que
  chez les joueurs ; les résultats sont aussi filtrés côté MineControl.
- Ce que le mod demande aux joueurs (`players`) se lit sur les deux côtés
  déclarés sur Modrinth. `client_side: required` seul ne veut pas dire
  « obligatoire pour se connecter » : une minimap est déclarée ainsi, avec un
  serveur facultatif. D'où quatre cas :

  | Cas | Modrinth | Badge |
  |---|---|---|
  | `server_only` | joueurs : non pris en charge | « Serveur seulement » |
  | `optional` | joueurs : facultatif | « Facultatif chez les joueurs » |
  | `required` | joueurs et serveur : requis | « Obligatoire chez les joueurs » |
  | `players_first` | joueurs : requis, serveur : facultatif | « Surtout chez les joueurs » |

  Le badge figure dans le catalogue, dans la fenêtre des versions (avec son
  explication) et dans la liste des mods installés.
  `GET /servers/{id}/mods/players` interroge Modrinth une seule fois pour
  les mods venus du catalogue ; un mod marqué `environment: server` dans son
  `fabric.mod.json` est « serveur seulement » sans réseau. Ces informations
  viennent des auteurs des mods : beaucoup déclarent « facultatif » des deux
  côtés.
- L'installation et les mises à jour réutilisent `PluginInstaller` :
  - fichier depuis `cdn.modrinth.com`, vérifié par son sha512 ;
  - le jar doit être un mod Fabric qui tourne sur un serveur
    (`mod_client_only` sinon) ;
  - un mod est reconnu par son id ; il est enregistré dans
    `installed_plugins` (un serveur n'est jamais à la fois Paper et Fabric) ;
  - les codes d'erreur utilisent le mot « mod » (`mod_already_installed`,
    `mod_mismatch`…).
- Comme pour les plugins, les dépendances manquantes sont signalées et
  jamais installées seules, et les mises à jour sont seulement proposées.

### Fabric API à la création

- `fabric_api` (vrai par défaut, ignoré hors Fabric) dans la demande de
  création. Le travail d'installation du serveur ajoute Fabric API après les
  fichiers du serveur et avant de le marquer installé ; aucune autre
  modification n'est possible pendant ce temps.
- La version choisie est la plus récente pour la version du jeu, de
  préférence stable, sinon bêta, sinon alpha. Le fichier est vérifié par son
  sha512, puis on contrôle que c'est bien le mod `fabric-api`. Il est
  enregistré comme un mod du catalogue, ses mises à jour seront donc
  proposées.
- **Un échec ne bloque jamais le serveur** : il est installé quand même,
  avec l'avertissement `mods.fabric_api_failed`, qui invite à installer
  Fabric API depuis l'onglet Mods.

### Interface

- L'assistant propose Fabric à côté de Vanilla et Paper, grisé pour les
  versions que Fabric ne couvre pas. La case « Installer Fabric API
  (recommandé) » est cochée par défaut, et le récapitulatif la reprend.
- Un serveur Fabric a un onglet **Mods** à la place de Plugins. C'est la
  même interface, paramétrée par `addons.ts` : Modrinth seul, sans la
  catégorie « Protection », qui n'existe pas sur Modrinth. Chaque mod porte
  le badge de ce qu'il demande aux joueurs.

## Options écartées

- **Exécuter l'installateur de Fabric** : c'est un programme Java de plus à
  lancer, qui télécharge sans que MineControl vérifie chaque fichier.
- **Le jar « serveur » tout fait de `meta.fabricmc.net`** : il n'a pas
  d'empreinte publiée et télécharge ses bibliothèques au premier démarrage.
- **CurseForge** : il faut une clé d'API, et beaucoup de fichiers ne sont pas
  téléchargeables par un outil tiers.
- **Installer les dépendances toutes seules** : l'utilisateur voit ce qui
  manque et choisit, comme pour les plugins.
- **Bloquer la création si Fabric API échoue** : le serveur fonctionne sans
  elle ; seuls certains mods la demandent.
- **Une table `installed_mods`** : `installed_plugins` suffit, puisqu'un
  serveur est soit Paper soit Fabric.

## Conséquences

- Un serveur Fabric démarre comme les autres (`java -jar server.jar`) ; tout
  ce qu'il charge a été vérifié par MineControl.
- Les mods de contenu doivent aussi être installés par les joueurs.
  MineControl ne gère pas leur jeu ; il le signale seulement.
- Fabric doit encore être disponible pour la version choisie. Sinon,
  l'assistant propose Vanilla.
- NeoForge, Forge et les modpacks restent à faire.
