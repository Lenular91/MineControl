# Fallen Kingdom, phase 1 : serveur FK et panneau du maître du jeu

## Intention

L'utilisateur veut organiser de vrais Fallen Kingdom avec son groupe, en étant
maître du jeu, sans taper de commandes : créer le serveur en quelques clics,
répartir les équipes selon le nombre de joueurs annoncé, régler toutes les
règles d'une partie complète, lancer, mettre en pause, rejouer. Une partie
« simplifiée » serait un échec : le jeu doit garder toutes les règles du FK
d'origine (jours, PvP, assauts, Nether et End, salles des coffres).

Le chantier complet a trois phases, chacune utilisable seule :

1. **Ce document** : création d'un serveur FK et panneau du maître du jeu.
2. Bibliothèque de cartes FK (import d'une carte `.zip`, emplacements de bases
   enregistrés, propositions de cartes selon le nombre de joueurs).
3. Finitions en jeu (tableau des scores, annonces).

## Objectifs

- Un troisième type dans « Nouveau serveur » : **Fallen Kingdom**.
- Trois choix de combat : version récente normale, version récente avec le
  combat 1.8 (sans temps de recharge de l'épée), ancienne version 1.8.8.
- Une carte générée à la taille du groupe (bordure du monde), avec des
  emplacements de bases proposés à égale distance du centre.
- Un onglet « Fallen Kingdom » sur ces serveurs : équipes, bases, règles,
  partie (lancer, pause, reprendre, arrêter, rejouer), avec le jour et la
  phase en cours, lus dans la console.

## Hors périmètre (phases suivantes)

- Cartes toutes faites, import de monde, bibliothèque : phase 2.
- Tableau des scores personnalisé, mise en forme des annonces : phase 3.
- Les autres modes de jeu (UHC, etc.).

## Ce qu'il ne faut pas faire

- Modifier, recompiler ou livrer le plugin FallenKingdom : sa licence
  (CC BY-NC-ND 4.0) l'interdit. MineControl le télécharge depuis Modrinth
  (SHA-512 vérifié) et le **pilote** par la console.
- Écrire dans les fichiers du plugin (`plugins/FallenKingdom/save.yml`) :
  leur format est interne au plugin et change avec ses versions. Tout passe
  par les commandes `/fk`, que le plugin enregistre lui-même.
- Afficher un état de partie inventé : le jour et la phase ne viennent que
  des lignes réelles de la console.
- Accepter l'EULA à la place de l'utilisateur, envoyer une commande Windows,
  forcer un arrêt : les règles habituelles s'appliquent.

## Ce que fournit le plugin (vérifié dans ses sources, version 2.24.10)

- Un seul jar pour Spigot/Paper, de 1.8.3 à 26.4 (`fallenkingdom` sur
  Modrinth, chargeurs `paper` et `spigot`).
- Commandes utilisables depuis la console : `fk team create <nom>`,
  `fk team remove <équipe>`, `fk team addPlayer <joueur> <équipe>`,
  `fk team removePlayer <joueur>`, `fk team setColor <équipe> <couleur>`,
  `fk rules <règle> <valeur>`, `fk game start|pause|resume|stop|reset`,
  `fk lang …`.
- Commandes **réservées à un joueur en jeu** : `fk team setBase <équipe>
  <rayon> [bloc]` (la base se pose à la position du joueur),
  `fk team chestsRoom …`, `fk game starterInv save`, l'édition du tableau
  des scores.
- Règles : `pvpCap`, `tntCap`, `netherCap`, `endCap` (jour d'ouverture),
  `dayDuration` (minutes, 20 par défaut), `deepPause`, `friendlyFire`,
  `tntJump`, `enderpearlAssault`, `netherAssault`, `eternalDay`,
  `respawnAtHome`, `privateChests`, `bucketAssault`, `blastProofBase`,
  `healthBelowName`, `chestLimit`, `captureRate`, `deathLimit`,
  `chargedCreepers`, `placeBlockInCave`, `autoPause`, `allowBlock` /
  `denyBlock`, `disabledPotions`, `globalChatPrefix`.
- Annonces (français) : `Jour %day%`, « Le pvp est désormais actif ! »,
  « Les assauts sont désormais actifs ! », « Le nether est désormais
  ouvert ! », « L'end est désormais ouvert ! », « La partie commence… »,
  « L'équipe X a capturé la salle des coffres de l'équipe Y. »,
  « X est éliminé ! ».

## Approches envisagées

1. **Piloter le plugin par la console** (retenue). MineControl garde la
   configuration voulue (équipes, bases, règles) dans sa base et l'applique
   par des commandes `/fk` sur le serveur lancé. Avantages : aucun couplage
   aux fichiers internes du plugin, marche de 1.8.8 à 26.4.
2. Écrire `save.yml` serveur arrêté. Écartée : format interne et versionné,
   le plugin le réécrit à l'arrêt, et la hauteur du sol des bases est
   inconnue sans lire les régions du monde.
3. Écrire notre propre plugin ou datapack FK. Écartée : des mois de travail
   pour refaire un jeu qui existe déjà et marche.

L'utilisateur a laissé le choix technique à Claude ; l'approche 1 est la sienne.

## Conception

### Création

- La page « Nouveau serveur » a une troisième carte **Fallen Kingdom**, à côté
  de « Serveur classique » et « Depuis un modpack ».
- Étape Version : un choix de **combat** en trois options :
  - **Récent** : versions Paper récentes, combat normal ;
  - **Récent, combat 1.8** : versions Paper récentes plus le plugin
    **OldCombatMechanics** (Hangar, SHA-256 vérifié), réglé pour que tout le
    monde ait le combat 1.8 (pas de choix par joueur) ;
  - **Ancien (1.8.8)** : Paper 1.8.8, Java 8 (installé par MineControl comme
    tout autre Java).
  Le logiciel est toujours Paper ; seules les versions que Paper publie sont
  proposées.
- Étape Réglages : les réglages habituels plus **nombre de joueurs prévus**
  (2 à 40). Il fixe la taille de la carte (ci-dessous) et `max-players`.
- Installation : comme un serveur Paper, plus le plugin FallenKingdom et,
  selon le choix, OldCombatMechanics. **Leur échec fait échouer
  l'installation** (sans eux, ce n'est pas un serveur FK), contrairement aux
  mods d'optimisation. Chunky et la pré-génération s'ajoutent quand ils
  existent pour la version (pas en 1.8.8).
- Le serveur garde une ligne `fk_games` (nouvelle table) : combat, joueurs
  prévus, taille de la carte, maître du jeu, configuration voulue.

### Nombre de joueurs prévus

Il se change **à tout moment** dans l'onglet (2 à 40). Le changer recalcule
tout de suite les propositions de répartition, la taille de la carte et les
emplacements de bases proposés (ceux modifiés à la main sont gardés), et
met `max-players` à jour (effet au prochain démarrage, comme tout réglage
de `server.properties`). La bordure et les bases sont appliquées au
prochain « Préparer » ; une fois la partie commencée, « Préparer » est
refusé, donc la carte ne change plus en cours de partie. Si la nouvelle
carte dépasse la zone pré-générée, le rayon de pré-génération est agrandi.

### Carte générée

- Côté de la bordure : `clamp(300 + 100 × joueurs, 500, 2000)` blocs, centrée
  en 0,0. Appliquée par `worldborder center 0 0` puis `worldborder set
  <côté>` au premier démarrage préparé (commandes Minecraft, présentes en
  1.8.8).
- Emplacements de bases proposés : sur un cercle de rayon `0,3 × côté`,
  répartis à angles égaux selon le nombre d'équipes, arrondis au bloc.
  Modifiables à la main (x, z) dans l'onglet.
- Pré-génération : le rayon fixe de MineControl (1 000, 2 000, 3 000,
  5 000) le plus petit qui couvre la moitié du côté.

### Onglet « Fallen Kingdom »

Visible seulement sur un serveur FK. Quatre cartes :

**Joueurs et équipes**
- La liste des joueurs vient de la whitelist du serveur ; on peut en ajouter
  un par son pseudo (il est ajouté à la whitelist).
- **Propositions de répartition** pour N joueurs : pour chaque nombre
  d'équipes t de 2 à min(8, N), des équipes de tailles égales à un près,
  affichées « 5v5 », « 4v3v3 », « 2v2v2v2v2 »… Les répartitions exactement
  égales sont marquées.
- Une proposition choisie crée les équipes avec des noms et couleurs par
  défaut (Rouge, Bleu, Vert, Jaune, Violet, Orange, Cyan, Rose), modifiables ;
  « Répartir au hasard » place les joueurs, puis on déplace un joueur d'une
  équipe à l'autre à la main.
- **Maître du jeu** : un pseudo de la liste, qui n'est dans aucune équipe ;
  il devient opérateur.

- Noms d'équipes : lettres ASCII, chiffres et `_`, 1 à 16 caractères ;
  pseudos : le format Minecraft (3 à 16, lettres, chiffres, `_`). Rien
  d'autre n'entre dans une commande.
- Le serveur FK est créé avec la whitelist activée.

**Bases**
- Pour chaque équipe : x, z, rayon (15 par défaut), bloc du mur (aucun par
  défaut).
- **Aller à la base** (serveur lancé, maître du jeu connecté et
  opérateur), équipe par équipe : MineControl téléporte le maître du jeu au
  sol à l'emplacement (révisé après l'essai : `forceload` puis
  `execute positioned … over motion_blocking run tp` à partir de 1.19.4,
  `spreadplayers` avant ; voir ADR 0042) et lui
  envoie dans le chat un lien cliquable qui exécute `/fk team setBase
  <équipe> <rayon> [bloc]`. Un clic pose la base. L'onglet affiche aussi la
  commande, à copier, au cas où le lien ne s'afficherait pas (voir
  « Résultats de l'essai »).

**Règles**
- Un formulaire avec toutes les règles listées plus haut, regroupées
  (Calendrier, Assauts, Combat, Divers).
- Modèles : **Classique** (pvpCap 2, netherCap 3, tntCap 4, endCap 5,
  dayDuration 20) et **Rapide** (pvpCap 1, netherCap 2, tntCap 2, endCap 3,
  dayDuration 10) ; les valeurs non citées gardent celles du plugin.
- « Appliquer » envoie une commande `fk rules` par règle modifiée, serveur
  lancé. Serveur arrêté, les règles sont marquées « à appliquer » et
  MineControl les envoie dès que le serveur est prêt.

**Partie**
- **Préparer** (serveur lancé, partie non commencée) : langue du plugin en
  français, bordure, maître du jeu opérateur, équipes et joueurs (les
  équipes créées auparavant par MineControl sont retirées puis recréées ;
  celles créées à la main en jeu ne sont pas touchées), règles, puis bases
  (automatique ou guidé). Chaque
  étape montre son résultat ; une erreur du plugin (ligne de console) est
  affichée telle quelle.
- **Lancer** : une sauvegarde « Avant la partie » d'abord (sauvegarde à
  chaud existante), puis `fk game start`.
- **Pause / Reprendre / Arrêter la partie** : `fk game pause`,
  `fk game resume`, `fk game stop` (avec confirmation).
- **Rejouer sur la même carte** : restaure la sauvegarde « Avant la partie »
  (restauration existante, serveur arrêté, confirmation).
- **État de la partie** (révisé après l'essai réel : les annonces du
  plugin ne vont qu'aux joueurs) : pas lancée, démarrage, en cours, en
  pause, et le jour, lus dans `plugins/FallenKingdom/save.yml` (toutes les
  5 minutes) et dans la console (pause, reprise, lancement, arrêt). Une
  frise des jours montre les phases prévues par les règles. Sans source,
  l'état est « inconnu ». Détail dans l'ADR 0042.

### Ce qui est laissé au constructeur

- Le détail de l'API REST et des schémas, dans le style des routes
  existantes (`api/v1`).
- Le réglage exact d'OldCombatMechanics (fichier de configuration à écrire
  avant le premier démarrage), à vérifier sur sa version courante.
- La reconnaissance des lignes de console : motifs tirés des messages
  français du plugin, codes couleur `§`/`&` retirés.

## Risques

- Le lien cliquable n'est pas essayé en 1.8.8 : la commande à copier reste
  affichée dans l'onglet.
- Paper 1.8.8 et Java 8 : jamais testés dans MineControl. L'essai crée un
  serveur 1.8.8 de test isolé.
- La langue des annonces : si l'utilisateur change la langue du plugin,
  l'état en direct devient « inconnu » (pas d'état faux).

## Tests

- Unitaires : taille de carte et emplacements, propositions de répartition,
  construction des commandes (aucune injection : pseudos et noms d'équipes
  validés), lecture des lignes de console, modèles de règles.
- Intégration : création d'un serveur FK (catalogue simulé), onglet absent
  sur un serveur classique.
- Playwright : création FK avec les trois choix de combat, répartition 5v5
  et 2v2v2v2 pour 10 joueurs, règles, boutons de partie.
- Essai réel (serveur de test isolé, `MINECONTROL_DATA_DIR`) : plugin chargé
  en 26.4 et en 1.8.8, commandes console acceptées, test de `execute as`.

## Résultats de l'essai (14 décembre 2026)

Essai sur un MineControl isolé, serveurs de test Paper 26.3 et Paper 1.8.8
(EULA acceptée par l'utilisateur pour ces deux serveurs), supprimés ensuite.

- **Paper n'a pas de version stable pour la 26.4** (builds expérimentaux
  seulement) : MineControl ne l'installe pas, le FK récent est en 26.3 pour
  l'instant. Aucun changement : la règle existante (stable seulement)
  s'applique et la 26.4 apparaîtra quand Paper la publiera.
- FallenKingdom 2.24.10 se charge en 26.3 et en 1.8.8 (Java 8). Depuis la
  console : `fk team create`, `fk team setColor Rouge red`, `fk rules pvpCap 2`,
  `fk rules dayDuration 10`, `fk team list`, `worldborder set 1300` passent
  sur les deux. Le plugin répond en français ; la langue se fixe par
  `fk lang set fr`.
- **`execute as <joueur> … run fk team setBase` ne marche pas** : le plugin
  reçoit la console et répond « Commande inconnue ». Pas de placement
  entièrement automatique.
- **Ce qui marche : le lien cliquable.** MineControl téléporte le maître du
  jeu (`spreadplayers <x> <z> 0 1 false <MJ>`), puis lui envoie un
  `tellraw` avec un lien qui exécute `/fk team setBase <équipe> <rayon>` ; un
  clic pose la base (« La base de l'équipe Rouge a été définie en : x > 100 ;
  z > 100 », drapeau construit). Le maître du jeu **doit être opérateur**,
  sinon le jeu répond « Argument incorrect ». Le JSON porte `click_event`
  (1.21.5 et plus) et `clickEvent` (anciennes versions).
- Le lien n'a pas été essayé en 1.8.8 (il faut un client 1.8.9) : l'onglet
  affiche toujours la commande à taper, à copier, en plus du lien.
- OldCombatMechanics 2.8.2 (Hangar) se charge en 26.3. Son `config.yml` est
  créé au premier démarrage ; `worlds.__default__: [ "old", "new" ]` laisse
  chaque joueur choisir. MineControl écrit `__default__: [ "old" ]` puis
  envoie `ocm reload` (accepté) : tout le monde a le combat 1.8.

**Conséquence sur la conception** : la partie « Placer les bases » devient,
pour chaque équipe, « Aller à la base » : téléportation du maître du jeu et
lien cliquable dans son chat, plus la commande affichée dans l'onglet.
