# 0042 – Fallen Kingdom

- **Statut** : acceptée, implémentée (phase 34), 14 décembre 2026
- **Précise** : [ADR 0038](0038-serveur-optimise.md) (plugins installés par le
  job d'installation), [ADR 0039](0039-pre-generation.md) (pré-génération)
- **Conception** : [Fallen Kingdom](../superpowers/specs/2026-12-14-fallen-kingdom-design.md)

## Contexte

L'utilisateur veut organiser un vrai Fallen Kingdom avec ses amis, en être
le maître du jeu, et le préparer depuis MineControl : une carte à la taille
du groupe, des équipes faciles à former selon le nombre de joueurs, les
règles du jeu, et le choix du combat (récent, ou celui de la 1.8 sans temps
de recharge). Le nombre de joueurs prévus peut changer jusqu'au dernier
moment.

## Approches considérées

- **A. Piloter le plugin FallenKingdom (syldium) par ses commandes de
  console** (choisie) : le plugin fait le jeu, MineControl garde la
  configuration voulue et l'envoie. Le plugin n'est ni modifié ni livré
  (licence CC BY-NC-ND) : il est téléchargé depuis Modrinth et vérifié.
- **B. Écrire les fichiers du plugin** (`save.yml`) : écartée, le plugin
  les réécrit à l'arrêt et le format n'est pas documenté.
- **C. Un mode de jeu propre à MineControl** : écartée, des mois de travail
  pour refaire ce qu'un plugin éprouvé fait déjà.

## Décision

### Création

- Une troisième carte « Fallen Kingdom » dans la page « Nouveau serveur »
  (`/servers/new/fallen-kingdom`). Le logiciel est toujours Paper.
- Trois combats :
  - **Récent** : une version que Paper publie en build stable ;
  - **Récent, combat 1.8** : la même chose plus OldCombatMechanics (Hangar,
    SHA-256), réglé à « Préparer » pour que tout le monde ait le combat 1.8
    (`__default__: [ "old" ]`, puis `ocm reload`) ;
  - **Ancien (1.8.8)** : Paper 1.8.8 avec Java 8.
- « Joueurs prévus » (2 à 40) remplace « Joueurs maximum » :
  `max-players` vaut ce nombre.
- Le plugin FallenKingdom (Modrinth `wKYpobLb`, SHA-512) est installé avec
  le serveur. Son échec fait échouer l'installation
  (`fk_plugin_unavailable`) : sans lui, ce n'est pas un Fallen Kingdom.
- La whitelist est activée. Chunky pré-génère la carte quand il existe pour
  la version.
- Table `fk_games` (migration `0020`), une ligne par serveur FK : combat,
  joueurs prévus, côté de la carte, maître du jeu, équipes voulues (nom,
  couleur, joueurs, base x, z, rayon, bloc du mur, base déplacée à la main),
  règles voulues, règles à envoyer, équipes créées par MineControl,
  sauvegarde « Avant la partie ».

### Carte et équipes

- Côté de la bordure : `300 + 100 × joueurs`, entre 500 et 2 000 blocs,
  centrée sur 0, 0. Bases proposées sur un cercle de rayon `0,3 × côté`, à
  angles égaux.
- Répartitions proposées pour N joueurs : de 2 à min(8, N) équipes de tailles
  égales à un près (« 5v5 », « 4v3v3 »…). Couleurs par défaut, dans
  l'ordre : Rouge, Bleu, Vert, Jaune, Violet, Orange, Cyan, Rose.
- Le nombre de joueurs prévus se change à tout moment : la carte, les
  propositions et les bases non déplacées à la main suivent, `max-players`
  aussi. Le tout est appliqué au prochain « Préparer ».
- Noms d'équipes `^[A-Za-z0-9_]{1,16}$`, pseudos `^[A-Za-z0-9_]{3,16}$`,
  couleurs et règles dans une liste connue : rien d'autre n'entre dans une
  commande (422 sinon).

### Commandes envoyées

Toutes passent par `Lifecycle.send_internal`, construites par
`services/fk_commands.py` :

- **Préparer** (serveur en marche, partie non commencée) : `fk lang set fr`,
  bordure, maître du jeu dans la whitelist et opérateur, joueurs dans la
  whitelist, retrait des équipes créées la fois d'avant par MineControl (pas
  celles créées à la main en jeu), création des équipes, couleurs, joueurs,
  règles. Chaque étape rend son résultat.
- **Bases** : `fk team setBase` n'accepte qu'un joueur (essai du 14 décembre
  2026 ; `execute as … run fk …` est refusé). « Aller à la base » téléporte
  le maître du jeu au sol et lui envoie
  un lien cliquable (`tellraw`, `click_event` et `clickEvent`) qui lance
  `/fk team setBase <équipe> <rayon> [bloc]`. La commande est aussi affichée,
  à copier. Le maître du jeu doit être connecté (`game_master_offline`) et
  opérateur. Téléportation au sol : à partir de 1.19.4, `forceload add x z`,
  `execute positioned x 0 z positioned over motion_blocking run tp <MJ> ~ ~ ~`
  puis `forceload remove x z` (essai : `spreadplayers` échoue au-dessus de
  l'eau, et `execute … over` demande un chunk chargé) ; avant 1.19.4,
  `spreadplayers x z 0 1 false <MJ>`.
- **Règles** : `fk rules <règle> <valeur>`, envoyées tout de suite serveur en
  marche ; sinon marquées « à appliquer » et envoyées quand la console dit
  `Done (…)!`.
- **Partie** : « Lancer » fait d'abord une sauvegarde manuelle « Avant la
  partie » puis `fk game start` ; pause, reprise et arrêt (`fk game …`).
- **Rejouer sur la même carte** : restauration de la sauvegarde « Avant la
  partie », serveur arrêté, nom du serveur tapé pour confirmer.

### État de la partie

Essai du 14 décembre 2026 : les annonces du plugin pendant la partie
(compte à rebours, jour N, PvP, éliminations) ne vont qu'aux joueurs
connectés, jamais à la console (`Fk.broadcast`). Le plugin ne désigne pas
non plus de gagnant : c'est le maître du jeu. L'état vient donc de deux
sources (`FkTracker`) :

- le fichier `plugins/FallenKingdom/save.yml`, lu sans être modifié : phase
  (`BEFORE_STARTING`, `STARTING`, `STARTED`, `PAUSE`) et jour, que le plugin
  écrit toutes les 5 minutes et à l'arrêt du serveur. L'onglet dit à quelle
  heure le jour a été enregistré ;
- la console, tout de suite : les réponses à la pause et à la reprise (qui
  vont aussi à la console, quel que soit l'auteur), les erreurs du plugin
  aux commandes de MineControl, et le lancement ou l'arrêt envoyés par
  MineControl.

[L'ADR 0068](0068-bilan-fallen-kingdom.md) complète ces deux points : après
l'arrêt d'une partie, le plugin n'écrit plus son fichier avant l'arrêt du
serveur, et un lancement est désormais confirmé aussitôt.

La phase 39 remplace la déduction initiale après une minute. Un ordre
envoyé reste distinct d’un état observé. La gestion des confirmations
et les contrôles sont précisés dans [ADR 0047](0047-fallen-kingdom.md).

### Interface

Un onglet « Fallen Kingdom », seulement sur ces serveurs : Partie (état,
calendrier des règles, Préparer, Lancer, Pause, Reprendre, Arrêter,
Rejouer), Joueurs et équipes, Bases, Règles (modèles Classique et Rapide).

## Conséquences

- Le jeu dépend du plugin, de son fichier `save.yml` et de ses messages en
  français ; une nouvelle version qui les changerait laisserait l'état
  « inconnu » ou en retard, sans rien casser.
- Le jour affiché peut avoir jusqu'à 5 minutes de retard ; les phases du
  calendrier se lisent sur la frise des règles.
- Les sauvegardes à chaud attendaient « Saved the game » : Minecraft 26.x
  écrit « System chat: Saved the game », d'où des sauvegardes jamais
  confirmées (`save_not_confirmed`) en 26.x. Corrigé dans `backup_live.py`.
- Les réponses du plugin à « Préparer » restent dans la console : une étape
  n'est en échec que si l'envoi échoue.
- Paper n'a pas toujours de build stable pour la dernière version de
  Minecraft : le FK récent se crée alors sur la version précédente.
- Phases suivantes : bibliothèque de cartes FK (import, bases proposées
  selon le nombre de joueurs), puis finitions en jeu.
