# Partager les mods avec les joueurs — conception (phase 30)

## Intention

Sur un serveur moddé (Fabric, NeoForge, Forge), l'utilisateur ajoute des mods
au fil du temps. Lui et ses amis doivent ensuite avoir les mêmes mods dans leur
jeu : aujourd'hui il faut les chercher un par un ou les copier depuis le
dossier du serveur. MineControl doit préparer, en un clic, de quoi les envoyer.

Les joueurs n'ont pas tous la même installation : certains utilisent un
launcher qui gère les modpacks (Modrinth App, Prism Launcher…), d'autres le
launcher officiel avec Forge installé à la main. Il faut couvrir les deux. Les
fichiers sont envoyés par l'utilisateur lui-même (Discord, ou un site de gros
fichiers quand c'est trop lourd).

## Objectifs

- Un bouton « Partager avec les joueurs » dans l'onglet Mods des serveurs
  Fabric, NeoForge et Forge.
- Deux fichiers proposés :
  - **Pack pour launcher (`.mrpack`)**, léger : liens Modrinth vérifiés par
    empreinte ;
  - **Mods pour Minecraft officiel (`.zip`)** : les jars et un `LISEZMOI.txt`.
- Seuls les mods utiles aux joueurs y vont ; l'utilisateur voit la liste et
  peut retirer les mods facultatifs.
- Taille de chaque fichier affichée avant le téléchargement, avec un
  avertissement au-delà de 10 Mo (limite de Discord sans abonnement).

## Non-objectifs

- Les réglages des mods côté joueurs (`config/`), les packs de ressources et
  les shaders (sauf ce que contient déjà le pack d'origine d'un serveur
  modpack, voir plus bas).
- L'envoi automatique vers un site d'hébergement (approche 2, écartée).
- Les serveurs Vanilla et Paper : rien à installer côté joueurs.

## Anti-objectifs (échec même si « ça marche »)

- Un pack qui oublie un mod requis : le joueur ne peut pas rejoindre.
- Un pack qui contient des mods réservés au serveur ou désactivés.
- Une page servie par le PC aux amis, ou toute ouverture de MineControl à
  Internet (règles de sécurité, ADR 0031).
- Un fichier téléchargé sans vérification d'empreinte.

## Approches considérées

1. **Deux téléchargements dans l'onglet Mods, l'envoi reste à l'utilisateur**
   (choisie) : couvre les deux types d'installation, simple, aucun service
   extérieur ; le `.mrpack` règle la taille pour ceux qui ont un launcher.
2. **La même chose plus un envoi automatique vers un hébergeur** : écartée,
   dépendance à un service tiers (compte, durée de conservation, conditions)
   et fichiers envoyés à un tiers.
3. **Une page de téléchargement servie par le PC** : écartée, il faudrait
   exposer MineControl à Internet.

## Ce qui existe

- `InstalledPlugin` (ADR 0020, 0024) : pour chaque mod installé depuis le
  catalogue, le projet et la version Modrinth, le fichier, la taille et
  l'empreinte publiée. Un jar ajouté à la main n'a pas de ligne.
- `services/plugin_catalog.py` : lecture groupée des projets Modrinth
  (`/projects?ids=`) et `players_side(client_side, server_side)`
  (`PlayersSide` : requis, facultatif, réservé aux joueurs…).
- `services/mods.py`, `neoforge_mods.py`, `forge_mods.py` : lecture des jars
  (`client_only` pour Fabric via `environment`).
- `ServerModpack` (ADR 0025, 0028) : le `.mrpack` d'origine est gardé dans
  `modpacks/<server id>.mrpack`, `contents` liste ce qu'il a posé.
  `ModpackCard.tsx` propose aujourd'hui ce pack d'origine (« Pour les
  joueurs »), qui ne reflète pas les mods ajoutés ou retirés depuis.
- `services/modpacks.py` : lecture et vérification des `.mrpack` (hôtes
  autorisés `PACK_HOSTS`, sha1 et sha512 obligatoires).
- Export (ADR 0035) : fichiers préparés dans `cache/exports/`, effacés après
  24 h et au lancement suivant.

## Conception

### La liste des mods à partager

Calculée à l'ouverture de la fenêtre, à partir des mods **activés** du
serveur (`mods/*.jar`, jamais `.jar.disabled`) :

- **Mods du catalogue** (ligne `InstalledPlugin`) : `client_side` et
  `server_side` lus sur Modrinth en une requête groupée.
- **Mods ajoutés à la main** : sha1 du jar calculé, puis recherche groupée sur
  Modrinth (`POST /version_files` par sha1). Trouvé : traité comme un mod du
  catalogue (lien Modrinth). Pas trouvé : « ajouté à la main », le jar sera
  joint ; côté inconnu, donc inclus par défaut (Fabric : `environment:
  server` l'exclut, `client` ne peut pas être sur le serveur).
- **Serveur créé depuis un modpack** : on part des fichiers `mods/` du
  `.mrpack` gardé, **y compris ceux réservés aux joueurs** que le serveur n'a
  pas installés (minicarte…) ; on retire ceux que l'utilisateur a supprimés
  ou désactivés du serveur (présents dans `contents` mais plus dans `mods/`),
  et on ajoute les mods installés depuis. Les `overrides/` et
  `client-overrides/` du pack d'origine sont repris tels quels dans le
  `.mrpack` et le `.zip`.

Classement de chaque mod :

| Côté joueurs (Modrinth)          | Dans la fenêtre                         |
|----------------------------------|-----------------------------------------|
| requis                           | coché, verrouillé                       |
| facultatif                       | coché, décochable                       |
| non pris en charge (serveur seul)| exclu, affiché grisé « serveur seulement » |
| inconnu (ajouté à la main)       | coché, décochable, « ajouté à la main » |

Si Modrinth ne répond pas : la fenêtre le dit, les mods du catalogue sont
tous cochés et décochables (rien n'est exclu sans information), les
téléchargements restent possibles.

### Le `.mrpack`

- Format Modrinth `formatVersion: 1`, `game: minecraft`, nom
  « <serveur> — mods des joueurs », `versionId` = date.
- `dependencies` : `minecraft` et le loader du serveur (`fabric-loader`,
  `neoforge` ou `forge`) dans la version installée.
- Chaque mod Modrinth : `path: mods/<fichier>`, `hashes` sha1 et sha512,
  `downloads` sur `cdn.modrinth.com`, `fileSize`, `env` (client requis ou
  facultatif selon le classement ; `server: unsupported`).
- Les jars inconnus de Modrinth vont dans `overrides/mods/`.
- Le fichier est relu par `services/modpacks.py` avant d'être proposé : un
  pack que MineControl refuserait à l'import n'est jamais donné.

### Le `.zip`

- `mods/<fichier>.jar` pour chaque mod coché. Les jars présents sur le
  serveur sont copiés ; les autres (mods réservés aux joueurs d'un modpack)
  sont téléchargés depuis Modrinth et vérifiés par sha512.
- Les `overrides/` d'un pack d'origine sont posés à la racine (`config/…`).
- `LISEZMOI.txt` en français : version du jeu, loader et sa version exacte,
  lien vers l'installateur officiel (Fabric : fabricmc.net/use/installer ;
  NeoForge : neoforged.net ; Forge : files.minecraftforge.net), et les étapes
  (installer le loader, lancer une fois, déposer `mods/` dans
  `%APPDATA%\.minecraft`).

### Préparation et téléchargement

- Les deux fichiers sont préparés à la demande dans `cache/shares/`, comme
  les exports : effacés après 24 h et au lancement suivant ; une préparation
  par serveur à la fois.
- La taille est connue avant la préparation (tailles Modrinth et des jars) et
  affichée sur chaque bouton ; au-delà de 10 Mo, un avertissement propose un
  site d'envoi de gros fichiers (WeTransfer, Swisstransfer), sans lien
  automatique.
- Le `.zip` peut demander des téléchargements : l'avancement est affiché.
- Accessible aussi depuis l'accès à distance (le téléchargement se fait sur
  l'appareil de l'utilisateur).

### Interface

- Onglet Mods : bouton « Partager avec les joueurs » (Fabric, NeoForge,
  Forge, serveur installé).
- Fenêtre : version du jeu et du loader, liste classée comme ci-dessus, deux
  boutons de téléchargement avec leur taille, avertissement > 10 Mo, une ligne
  d'aide par format (« pour Modrinth App, Prism Launcher… » / « pour le
  launcher officiel »).
- `ModpackCard` : « Pour les joueurs » ouvre cette même fenêtre au lieu de
  donner le pack d'origine. La route `GET /servers/{id}/modpack/file` reste
  (compatibilité), mais l'interface ne l'utilise plus.
- États : chargement, Modrinth injoignable, aucun mod à partager (« Les
  joueurs n'ont rien à installer »), erreur de préparation.

## Contraintes

- Ne jamais télécharger hors des hôtes autorisés ni sans vérifier sha512.
- Noms de fichiers validés (`validate_component`) ; aucun chemin hors de
  `cache/shares/`.
- Aucune requête à un service autre que Modrinth ; rien n'est envoyé à des
  tiers.
- Textes en français, ADR 0037, ROADMAP phase 30.

## Laissé au constructeur

- Le découpage des services et routes (un `services/mod_share.py` paraît
  naturel), le format exact des réponses de l'API.
- Le mécanisme d'avancement (réutiliser celui de l'export si possible).
- Le texte exact du `LISEZMOI.txt` et les liens précis des installateurs.
