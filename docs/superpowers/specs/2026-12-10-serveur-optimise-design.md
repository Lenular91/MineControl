# Serveur optimisé dès la création — conception (phase 31)

## Intention

L'utilisateur veut qu'un serveur créé dans MineControl soit le plus fluide et
le moins gourmand en mémoire possible dès le départ, sans réglage à faire
lui-même. Pour un serveur « Vanilla », la règle est que ses amis n'installent
rien et se connectent avec le launcher officiel de Minecraft.

## Ce qui existe déjà

- Options Java optimisées (G1 réglé pour Minecraft, « Aikar's flags »), par
  défaut à la création (ADR 0021, `services/jvm_options.py`).
- Recommandations après coup (mémoire, distances) dans l'onglet Réglages.
- Fabric API proposée et cochée pour un serveur Fabric, installée par le job
  d'installation (`services/fabric_api.py`, `server_installs.py`) : un échec
  ne fait jamais échouer l'installation.

## Objectifs

- Une case **« Serveur optimisé »**, cochée par défaut, à la création d'un
  serveur Vanilla, Fabric, NeoForge ou Forge.
- **Vanilla optimisé** : le serveur tourne sur Fabric avec des mods de
  performance qui ne servent qu'au serveur ; le jeu reste celui de Vanilla et
  les joueurs se connectent avec le launcher officiel sans rien installer.
- **Fabric, NeoForge, Forge** : les mêmes mods de performance, selon ce qui
  existe pour le loader et la version.
- L'assistant dit, avant la création, quels mods seront installés pour la
  version choisie, ou qu'aucun n'existe.

## Non-objectifs

- La pré-génération du monde (phase suivante, validée par l'utilisateur).
- Paper : déjà optimisé ; ses réglages qui accélèrent encore changent le jeu
  (redstone, apparition des créatures) : rien n'est ajouté.
- Les serveurs créés depuis un modpack (l'auteur du pack choisit ses mods) et
  les serveurs déjà créés (leurs mods restent installables depuis l'onglet
  Mods).
- Les mods des joueurs (Sodium…) : plus tard, dans le partage des mods.

## Anti-objectifs

- Un serveur « Vanilla optimisé » qui obligerait les joueurs à installer
  quoi que ce soit, ou qui changerait les mécaniques du jeu.
- Un mod qui empêche le serveur de démarrer : rien n'est installé sans
  version publiée pour ce loader et cette version du jeu.
- Une création qui échoue parce qu'un mod de performance manque.

## Approches considérées

1. **Case « Serveur optimisé » à la création, Vanilla sur Fabric avec mods
   serveur** (choisie) : le gain maximal sans rien demander aux joueurs.
2. **Vanilla reste pur, seuls les serveurs moddés sont optimisés** : écartée,
   les serveurs Vanilla n'y gagneraient rien.
3. **Conseiller Paper à la place de Vanilla** : écartée, Paper change
   certaines mécaniques (redstone, duplications).

## Conception

### Les mods de performance

| Mod | Rôle | Fabric | NeoForge | Forge | Modrinth |
|---|---|---|---|---|---|
| Lithium | calculs du jeu, sans changer le comportement | oui | oui | — | `gvQqBUqZ` |
| FerriteCore | mémoire | oui | oui | oui | `uXXizFIs` |
| Krypton | réseau | oui | — | — | `fQEb0iXm` |
| ModernFix | démarrage, mémoire | oui | oui | oui | `nmDcB62a` |

- Tous sont « facultatifs » chez les joueurs sur Modrinth : un client sans
  ces mods se connecte. C2ME (génération du monde) est écarté : il demande
  plus de mémoire et s'éloigne davantage du comportement de Vanilla.
- La liste est écrite dans le code (une table), pas cherchée : ce sont des
  choix vérifiés.
- Pour chaque mod : la version la plus récente publiée pour le loader et la
  version du jeu (release, puis beta, puis alpha, comme Fabric API),
  téléchargée depuis le CDN de Modrinth et vérifiée par SHA-512, puis
  enregistrée comme un mod du catalogue (ses mises à jour sont proposées).
- Une dépendance requise par un de ces mods (Fabric API par exemple) est
  installée aussi.
- Un mod sans version pour cette version du jeu est sauté ; un échec de
  téléchargement est noté. Dans les deux cas l'installation du serveur
  réussit, et le résultat (installés, sautés) est enregistré dans les
  événements et affiché sur la page du serveur.

### Vanilla optimisé

- Choisir Vanilla avec « Serveur optimisé » crée un serveur **Fabric**
  (loader stable actuel) marqué **Vanilla optimisé** (nouvelle colonne,
  migration).
- Affichage : logo Vanilla, « Vanilla optimisé » comme logiciel, avec la
  mention « tourne sur Fabric, les joueurs n'ont rien à installer ».
- Fabric API n'est pas installée (sauf si un mod de performance la demande) ;
  l'onglet Mods reste disponible. Si l'utilisateur y ajoute un mod requis chez
  les joueurs, le badge « Obligatoire chez les joueurs » existant le signale.
- Version sans Fabric ou sans aucun mod de performance (snapshots récents,
  très vieilles versions) : la case est grisée avec l'explication, le serveur
  est créé en Vanilla pur.

### Réglages communs (`server.properties`)

- `sync-chunk-writes=false` : les chunks sont écrits sans bloquer le tick
  (réglage de Paper par défaut). Contrepartie : en cas de coupure de courant,
  les toutes dernières secondes peuvent être perdues ; les sauvegardes de
  MineControl couvrent ce risque. Validé par l'utilisateur.
- `view-distance=12` (au lieu de 10) : les joueurs voient plus loin, coût
  surtout en mémoire et réseau, absorbé par les mods de performance.
  `simulation-distance` reste à 10 (valeur de Vanilla) : les fermes et les
  cultures se comportent comme d'habitude. Choix de l'utilisateur
  (2026-12-10). Si le serveur rame, les recommandations existantes proposent
  de baisser la simulation à 6–8.

### Assistant de création

- Étape Version : case « Serveur optimisé (recommandé) », cochée, avec la
  liste des mods qui seront installés pour la version et le logiciel choisis
  (« Lithium, FerriteCore, Krypton, ModernFix ») ou la raison de son absence.
- Récapitulatif : une ligne « Optimisation : … ».
- La liste vient d'une route qui interroge Modrinth (une requête par mod,
  mise en cache comme le catalogue) ; Modrinth injoignable : la case reste
  cochée, « liste vérifiée à l'installation ».

## Contraintes

- Hôtes de téléchargement et vérification SHA-512 existants ; aucun jar
  exécuté avant le démarrage voulu par l'utilisateur ; CLUF jamais accepté
  d'office.
- Textes en français, ADR 0038, ROADMAP phase 31.

## Laissé au constructeur

- Le nom de la colonne et de la route, le découpage entre `fabric_api.py`
  (à généraliser) et un nouveau module.
- La présentation exacte du résultat sur la page du serveur.
