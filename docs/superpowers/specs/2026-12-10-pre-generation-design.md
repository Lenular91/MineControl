# Pré-génération du monde — conception (phase 32)

## Intention

Quand un joueur explore une zone jamais visitée, le serveur doit la créer sur
le moment : c'est ce qui le fait le plus ramer. L'utilisateur veut que ses
amis rejoignent et jouent sans attente ni lag, dès le premier lancement, sans
que la création d'un serveur devienne longue.

Ses deux exigences, dans ses mots :

- à la création, « quelques secondes en plus, voire une grosse minute, mais
  pas plusieurs » ;
- « quand je lance le serveur, mes potes, dès qu'ils joinent, c'est
  instantané ».

## Objectifs

- À la création : une courte pré-génération autour du spawn, bornée dans le
  temps (environ une minute en tout).
- Sur la page du serveur : une zone cible (rayon) à pré-générer, une
  progression visible, pause et reprise.
- Pendant que le serveur tourne **sans joueur**, MineControl continue
  d'agrandir la zone prête ; il met en pause dès qu'un joueur se connecte et
  reprend quand le serveur est de nouveau vide.

## Non-objectifs

- Pré-générer un serveur Vanilla pur (sans loader) : impossible sans mod, et
  les commandes `forceload` sont trop lentes. L'interface l'explique.
- Le Nether et l'End : seulement le monde principal.
- Une bordure du monde (world border) : non posée.

## Anti-objectifs

- Une création de serveur qui dure plusieurs minutes.
- Des joueurs ralentis par la génération (elle ne tourne jamais pendant
  qu'ils jouent).
- Un serveur démarré sans que l'utilisateur ait accepté le CLUF.

## Approches

- **A. Courte génération à la création + bouton sur la page** : simple, mais
  une grande génération lancée avec des joueurs connectés fait ramer.
- **B. Comme A, plus génération automatique quand le serveur est vide**
  (choisie par l'utilisateur) : la zone prête grandit toute seule, jamais au
  détriment des joueurs.
- Écartée : génération sans mod par `forceload` (très lente, pas de
  progression).

## Outil : Chunky

- Mod/plugin Modrinth `fALzjamp`, côté serveur seulement (facultatif chez les
  joueurs). Versions pour Paper (plugins `bukkit`/`paper`), Fabric (requiert
  Fabric API, installée comme dépendance), NeoForge et Forge, de la 1.13 à
  la 26.3.
- Installé comme les mods de performance (phase 31) : version la plus
  récente pour le loader et le jeu, SHA-512 vérifié, enregistré comme un
  mod/plugin du catalogue. Dans `mods/` (loaders) ou `plugins/` (Paper).
- Piloté par la console (commandes que MineControl envoie déjà, jamais
  venues du frontend) : `chunky world`, `chunky center`, `chunky radius`,
  `chunky start`, `chunky pause`, `chunky continue`. Le centre est le spawn
  du monde (`chunky spawn`), choix du constructeur. Sa progression est lue
  dans les lignes de la console (« Processed: N chunks (P %) … »).

## Comportement

### À la création

- Nouvelle option « Pré-générer le monde » dans l'assistant, cochée par
  défaut pour Paper, Fabric, NeoForge, Forge et Vanilla optimisé (absente
  pour Vanilla pur, avec la raison).
- Chunky est installé avec le serveur.
- **Si le CLUF est accepté** : après l'installation, MineControl démarre le
  serveur, lance la génération vers la zone cible, la laisse tourner au plus
  **45 secondes**, la met en pause, puis arrête le serveur proprement. Le
  démarrage et l'arrêt prennent eux-mêmes quelques dizaines de secondes :
  environ une minute en tout. L'écran d'installation montre l'étape
  (« Préparation du monde… ») et un bouton « Passer ».
- **Si le CLUF n'est pas accepté, ou si le Java du serveur n'est pas encore
  installé** : rien n'est démarré ; la génération se fera automatiquement au
  premier lancement, tant que le serveur est vide.
- Serveurs créés depuis un modpack : pas d'option à la création (choix du
  constructeur) ; « Activer la pré-génération » sur la page du serveur.

### Pendant que le serveur tourne

- Serveur prêt, aucun joueur, zone cible pas finie : MineControl envoie
  `chunky continue` (ou `start` la première fois).
- Un joueur se connecte : `chunky pause` immédiatement.
- Le serveur redevient vide : reprise après **1 minute** sans joueur (évite
  les va-et-vient d'un joueur qui se reconnecte).
- Le nombre de joueurs vient du service existant (MSMP ou console).
- Zone cible atteinte : événement INFO « monde pré-généré jusqu'à N
  blocs ».

### Sur la page du serveur

- Une carte « Pré-génération du monde » :
  - zone cible : 1 000, 2 000 (par défaut), 3 000 ou 5 000 blocs autour du
    spawn, avec la place disque estimée ;
  - progression (pourcentage, chunks), état : « en cours », « en pause
    (joueurs connectés) », « en attente du lancement », « terminée » ;
  - « Mettre en pause » / « Reprendre » (la pause manuelle désactive la
    reprise automatique jusqu'à « Reprendre ») ;
  - agrandir la zone cible relance la génération sur la nouvelle zone.
- Serveur existant sans Chunky : « Activer la pré-génération » l'installe
  (serveur arrêté, comme une installation de mod).

## Données

- Une table par serveur (migration) : zone cible, chunks traités, pourcentage,
  état (en attente, en cours, en pause manuelle, terminée), mise à jour.
- Le dernier pourcentage lu reste affiché serveur arrêté.

## Contraintes

- CLUF jamais accepté d'office ; un serveur n'est démarré à la création que
  si l'utilisateur l'a accepté.
- Arrêt toujours gracieux.
- Hôtes de téléchargement et SHA-512 existants.
- Textes en français, ADR 0039, ROADMAP phase 32.

## Laissé au constructeur

- L'expression exacte des lignes de progression de Chunky, à vérifier sur
  un vrai serveur (essai réel dans un dossier isolé, avec l'accord de
  l'utilisateur puisqu'il faut démarrer un serveur de test).
- L'estimation de la place disque (environ 8 Ko par chunk, à ajuster
  d'après l'essai).
- Le cas d'un serveur démarré hors de MineControl (orphelin) : pas de
  pilotage.
