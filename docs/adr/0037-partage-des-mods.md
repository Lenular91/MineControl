# 0037 – Partager les mods avec les joueurs

- **Statut** : acceptée, implémentée (phase 30) — 2026-12-10
- **Précise** : [ADR 0024](0024-serveurs-fabric-et-mods.md) (mods),
  [ADR 0025](0025-modpacks-modrinth.md) (pack des joueurs d'un serveur
  modpack) et [ADR 0035](0035-export-import-serveur.md) (fichiers préparés
  en arrière-plan)
- **Conception** : [partage des mods](../superpowers/specs/2026-12-10-partage-mods-design.md)

## Contexte

Sur un serveur moddé, les joueurs doivent avoir les mêmes mods dans leur jeu.
Les chercher un par un ou les copier depuis le dossier du serveur est
fastidieux. Certains joueurs ont un launcher qui gère les modpacks (Modrinth
App, Prism Launcher…), d'autres le launcher officiel avec un loader installé
à la main. Le fichier est envoyé par l'utilisateur lui-même (Discord, site
d'envoi de gros fichiers).

## Approches considérées

- **Deux fichiers à télécharger, l'envoi reste à l'utilisateur** (choisie) :
  couvre les deux installations, aucun service extérieur.
- **Envoi automatique vers un hébergeur** : écartée, dépendance à un tiers et
  fichiers confiés à un tiers.
- **Page de téléchargement servie par le PC** : écartée, MineControl ne doit
  jamais être ouvert à Internet ([ADR 0031](0031-acces-a-distance.md)).

## Décision

### La liste (`services/mod_share.py`, `share_view`)

- Les jars **activés** de `mods/` sont reconnus sur Modrinth par leur sha512
  en une requête (`POST /v2/version_files`), qu'ils viennent du catalogue ou
  aient été copiés à la main ; le côté joueurs vient des projets
  (`/v2/projects?ids=`) :
  - requis ou surtout chez les joueurs : coché, verrouillé ;
  - facultatif ou inconnu : coché, décochable ;
  - serveur seulement : exclu.
- Un jar inconnu de Modrinth est joint tel quel (« ajouté à la main ») ; un
  mod Fabric `environment: server` est exclu.
- Serveur créé depuis un modpack : les fichiers du pack gardé que le serveur
  n'utilise pas (`env.server: unsupported`, mods réservés aux joueurs) sont
  ajoutés, ainsi que `overrides/` et `client-overrides/` (hors `mods/`),
  lus par `modpacks.players_files`.
- Modrinth injoignable : rien n'est exclu ni verrouillé, tout est joint.

### Les fichiers (`ModSharer`)

- `.mrpack` (`<serveur>-mods.mrpack`) : format Modrinth 1, Minecraft et le
  loader du serveur, liens `cdn.modrinth.com` avec sha1, sha512 et taille,
  `env.server: unsupported` ; les jars inconnus dans `overrides/mods/`. Relu
  par `read_modpack` avant d'être proposé (`share_invalid` sinon).
- `.zip` (`<serveur>-mods.zip`) : `mods/` (jars du serveur copiés, mods du
  pack téléchargés par `download_verified` et vérifiés par sha512), les
  fichiers du pack à la racine et un `LISEZMOI.txt` (loader, version, lien de
  l'installateur officiel, où copier les mods).
- Préparés en arrière-plan dans `cache/shares/`, un par serveur, gardés 24 h,
  supprimés au lancement suivant ; un échec ne laisse aucun fichier ; les
  téléchargements s'arrêtent à la fermeture de MineControl.

### API

- `GET /servers/{id}/share` : la liste (sans empreintes ni liens).
- `POST /servers/{id}/share` `{format, excluded}` : 202 ; 409
  `share_running`, 422 `share_locked_mod`, `mods_not_supported`,
  `server_not_installed`.
- `GET /servers/{id}/share/job` : dernière préparation ou `null`.
- `GET /servers/{id}/share/file` : le fichier (409 `share_not_ready`).

### Interface

- Onglet Mods : « Partager avec les joueurs » ouvre le panneau
  (`ShareModsDialog`) : liste avec cases, deux boutons avec la taille du
  fichier, avertissement au-delà de 10 Mo (« Discord le refusera », sites
  d'envoi de gros fichiers suggérés), puis « Télécharger ».
- Carte Modpack : « Pour les joueurs » ouvre le même panneau ; le pack
  d'origine n'est plus proposé (il ignore les mods ajoutés ou retirés), sa
  route reste.

## Conséquences

- Les joueurs reçoivent toujours les mods actuels du serveur.
- Un mod copié à la main et absent de Modrinth alourdit le `.mrpack`.
- Les réglages des mods côté joueurs, packs de ressources et shaders ne sont
  pas partagés (sauf ceux du modpack d'origine).
