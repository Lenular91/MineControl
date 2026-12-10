# 0025 – Modpacks Modrinth

- **Statut** : acceptée, implémentée (phase 18) — 2026-12-06
- **Précise** : [ADR 0024](0024-serveurs-fabric-et-mods.md) (serveurs Fabric
  et mods), [ADR 0014](0014-creation-et-cycle-de-vie-des-serveurs.md)
  (création et installation) et [ADR 0018](0018-sauvegardes.md) (sauvegardes)
- **Précisée par** : [ADR 0028](0028-modpacks-neoforge-et-forge.md) (modpacks
  NeoForge et Forge), [ADR 0037](0037-partage-des-mods.md) (le pack des
  joueurs devient le partage des mods actuels)

## Contexte

Les serveurs Fabric et leurs mods sont en place. Beaucoup de joueurs jouent
avec un modpack : une liste de mods et de réglages, publiée sous une version
précise, que tous les joueurs installent dans leur launcher. Monter le
serveur correspondant à la main est long : version du jeu, loader exact,
mods qui tournent côté serveur seulement, fichiers de réglages.

Choix validés :

- format `.mrpack` de Modrinth seulement, pour Fabric seulement ;
- créer un serveur depuis le catalogue Modrinth des modpacks, ou depuis un
  fichier `.mrpack` du disque ;
- mettre à jour le modpack d'un serveur : sauvegarde d'abord, changements de
  l'utilisateur gardés et signalés ;
- donner aux joueurs le pack exact du serveur.

## Décision

### Lire et vérifier un `.mrpack`

`services/modpacks.py` lit l'archive sans rien télécharger ni écrire :

- `modrinth.index.json` (8 Mio au plus) : format 1, jeu `minecraft`,
  dépendances `minecraft` et `fabric-loader` seulement. Un pack Forge,
  NeoForge ou Quilt est refusé en nommant son loader
  (`modpack_loader_unsupported`).
- Chaque fichier à télécharger a un sha512, une taille et des adresses
  HTTPS sur les hôtes que le format autorise : `cdn.modrinth.com`,
  `github.com`, `raw.githubusercontent.com`, `gitlab.com`
  (`modpack_untrusted_host` sinon). Une redirection de GitHub vers son
  stockage (`release-assets.githubusercontent.com`,
  `objects.githubusercontent.com`) est acceptée au téléchargement.
- Chaque chemin est un chemin relatif sûr dans le dossier du serveur
  (`modpack_unsafe_path`). Les fichiers de MineControl (`eula.txt`, les jars
  du serveur, `fabric-server-launcher.properties`, `libraries/`, `.fabric/`)
  ne sont jamais écrits par un pack : ils sont ignorés et signalés.
- Les fichiers marqués « non pris en charge » côté serveur (mods des joueurs)
  et `client-overrides/` sont ignorés. `overrides/` puis
  `server-overrides/` sont appliqués.
- Tailles bornées : archive 1 Gio, 20 000 entrées, 2 000 téléchargements,
  256 Mio par fichier, 4 Gio de téléchargements, 2 Gio de fichiers du pack
  (`modpack_too_large`). Liens symboliques et fichiers chiffrés refusés.

### Recevoir un pack

- **Catalogue** (`services/modpack_catalog.py`) : projets Modrinth de type
  `modpack` pour `fabric`, sans ceux marqués `server_side: unsupported`.
  Versions Fabric, de la plus récente à la plus ancienne ; une version sans
  `.mrpack` sur `cdn.modrinth.com` avec sha512 est listée mais pas
  installable. La version choisie est relue chez Modrinth par son id et doit
  appartenir au projet choisi. Rien n'est mis en cache.
- **Fichier** : envoyé en corps brut, comme les envois du gestionnaire de
  fichiers.
- Dans les deux cas le pack est rangé dans `cache/uploads/<id>.mrpack`, avec
  une note `<id>.json` de sa provenance (projet et version Modrinth, ou
  fichier). L'interface montre ce qu'il contient avant toute création. Un
  pack abandonné est supprimé à la demande, et `cache/uploads` est vidé au
  démarrage.

### Créer un serveur depuis un pack

- `POST /servers/modpack` : le serveur est un serveur Fabric de la version
  du jeu du pack, avec **le loader exact du pack**. Fabric doit le publier
  (`fabric_loader_not_found`). Fabric API n'est pas ajoutée : le pack décide
  de ses mods. L'EULA reste une case explicite, jamais cochée par défaut.
- Migration `0010` : table `server_modpacks`, une ligne par serveur :
  origine (`modrinth` ou `file`), projet et version Modrinth, nom, version,
  Minecraft, loader, nom du fichier, `contents`, dates.
- Le pack est déplacé dans `modpacks/<id du serveur>.mrpack`. Il est
  supprimé avec le serveur.
- L'installeur met le jar du serveur en place, puis les fichiers du pack :
  chaque téléchargement vérifié par son sha512, puis les fichiers du pack.
  Le `server.properties` du pack est fusionné dans celui du serveur, sans
  les clés gérées par MineControl ni celles qui l'ouvrent au réseau
  (`server-ip`, RCON, requêtes…).
- `contents` garde ce qui a été écrit, avec les empreintes : c'est ce qui
  permet, à la mise à jour, de reconnaître les changements de l'utilisateur.

### Mettre à jour le modpack d'un serveur

- **Le plan** (`POST /servers/{id}/modpack/plan`) compare trois états de
  chaque chemin : ce que le pack installé a écrit, ce qu'apporte le nouveau,
  ce qui est sur le disque. Un fichier n'est remplacé ou retiré que s'il est
  encore exactement celui du pack. Un fichier modifié, supprimé ou ajouté par
  l'utilisateur à un chemin du nouveau pack est gardé tel quel et signalé
  (`modified`, `deleted`, `yours`). Un mod désactivé (`.jar.disabled`) est
  mis à jour sous ce nom et reste désactivé.
- Le plan donne aussi le changement de loader, les clés de
  `server.properties` que le nouveau pack fixe (seules celles qui ont changé
  entre les deux packs sont écrites) et la taille à télécharger. Rien n'est
  écrit.
- Refusés : un autre modpack (`modpack_other_pack`), une autre version de
  Minecraft (`modpack_minecraft_change` : ce ne serait plus une mise à jour,
  les mondes seraient convertis), un serveur en marche, une installation ou
  une sauvegarde en cours.
- **L'application** (`POST /servers/{id}/modpack/update`) est un travail de
  l'installeur, suivi comme une installation. Phases : `backing_up` (une
  sauvegarde manuelle étiquetée « Avant la mise à jour de … »), puis
  téléchargement et vérification de **tous** les nouveaux fichiers, puis
  écriture. Un échec avant l'écriture laisse le serveur tel quel ; la
  sauvegarde permet de revenir en arrière dans tous les cas.

### Pack des joueurs

- `GET /servers/{id}/modpack` : nom, version, Minecraft, loader, nombre de
  fichiers, liens vers la page Modrinth et la version exacte.
- `GET /servers/{id}/modpack/file` : le `.mrpack` du serveur, à importer
  par les joueurs dans leur launcher (Modrinth App, Prism Launcher…). Ils ont
  ainsi exactement les mêmes mods que le serveur.
- La liste des mods marque `from_modpack` les jars posés par le pack.

### Interface

- **Assistant** `/servers/new/modpack` (« Depuis un modpack ») : recherche
  dans le catalogue ou import d'un `.mrpack`, choix de la version, résumé du
  pack (mods, fichiers ignorés, réglages), puis réglages et confirmation
  avec l'EULA, comme une création normale.
- **Onglet Mods** d'un serveur créé depuis un pack : carte « Modpack » avec
  la version, les liens Modrinth, le téléchargement du pack des joueurs et
  « Mettre à jour le modpack… ». La mise à jour montre le plan dans une
  boîte de dialogue (ajoutés, mis à jour, retirés, changements gardés) et ne
  démarre qu'après « Sauvegarder puis mettre à jour ». Les mods du pack
  portent le badge « Du modpack ».

## Options écartées

- **CurseForge** : clé d'API obligatoire, et beaucoup de fichiers ne sont
  pas téléchargeables par un outil tiers.
- **Forge, NeoForge, Quilt** : MineControl ne sait pas encore installer ces
  serveurs.
- **Écraser les fichiers à la mise à jour** : l'utilisateur perdrait ses
  réglages sans le savoir.
- **Changer de version de Minecraft par une mise à jour** : c'est une
  migration des mondes, pas une mise à jour ; un nouveau serveur est plus
  sûr.
- **Écrire tout le `server.properties` du pack** : il pourrait ouvrir le
  serveur au réseau ou effacer les réglages de MineControl.

## Conséquences

- Un serveur de modpack est un serveur Fabric comme les autres : même
  lancement, mêmes onglets. Ses mods peuvent être gérés à la main, et la
  mise à jour suivante respecte ces changements.
- Le `.mrpack` gardé occupe un peu de place dans `modpacks/` ; il est
  supprimé avec le serveur.
- Les mods hébergés hors des hôtes autorisés rendent un pack inutilisable.
- NeoForge et Forge restent à faire.
