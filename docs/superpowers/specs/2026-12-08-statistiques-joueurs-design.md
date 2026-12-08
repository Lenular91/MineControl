# Statistiques des joueurs (phase 26) — conception

- **Date** : 2026-12-08
- **Suite prévue** : phase 27, datapacks depuis Modrinth (conception à part)

## Intention

L'utilisateur joue sur ses serveurs Java avec des amis. Il veut voir, dans
MineControl, tout ce que Minecraft compte pour chaque joueur : temps de jeu,
morts, blocs minés, mobs tués, distances, etc. Il veut « le maximum de choses »
et un résultat de qualité.

Ces statistiques servent à suivre et à comparer ce que chacun fait. Elles
servent aussi à voir l'activité récente, par exemple qui a le plus joué cette
semaine.

## Objectifs

- Un nouvel onglet **« Statistiques »** dans la page du serveur, avec trois
  vues :
  1. **Records** en haut, façon trophées :
     - le plus présent, le plus de morts, le mineur (blocs minés), le chasseur
       (mobs tués), l'explorateur (distance), les diamants minés ;
     - les totaux du serveur.
  2. **Classement** en dessous :
     - un tableau de tous les joueurs : temps de jeu, morts, mobs tués, blocs
       minés, distance ;
     - trié en cliquant sur une colonne.
  3. **Fiche d'un joueur**, au clic sur son nom :
     - ses chiffres clés et sa dernière connexion ;
     - une courbe de son temps de jeu jour après jour ;
     - toutes ses statistiques rangées par thème : blocs minés, objets
       fabriqués, utilisés, cassés, ramassés et jetés, mobs tués, causes de
       mort, déplacements, divers ;
     - une recherche (« diamant »).
- **Choix de période** en haut de l'onglet : **Total**, **Ce mois-ci**,
  **Cette semaine**. Les records, le classement et la fiche suivent la
  période.
- **Noms en français**, tirés de la traduction officielle du jeu.
- Choix de l'utilisateur : les trois vues ensemble, et l'historique (approche
  B, plus bas).

## Non-objectifs

- Des statistiques en temps réel à la seconde : Minecraft n'écrit ses fichiers
  que toutes les 5 minutes environ et à la déconnexion.
- Reconstituer le passé : l'historique commence à l'installation de cette
  version de MineControl.
- Les statistiques des serveurs avant la 1.7.2 : elles n'existent pas côté
  serveur.
- Les succès (advancements), l'inventaire et la position des joueurs : ce
  sont d'autres fichiers, pour plus tard peut-être.
- Envoyer quoi que ce soit au serveur Minecraft : tout est lu dans ses
  fichiers.

## Anti-objectifs

- Des chiffres faux ou inventés (règle du projet) : une statistique absente
  est absente, pas zéro par défaut. Un historique trop court le dit.
- Des identifiants bruts (`minecraft:deepslate_diamond_ore`) là où un nom
  français existe.
- Ralentir le serveur ou MineControl : la lecture se fait seulement à
  l'ouverture de l'onglet et pour les photos de l'historique.

## Approches

- **A. Lecture à la demande** : les fichiers sont lus quand on ouvre
  l'onglet. On a les totaux seulement.
- **B. A + historique** (choisie par l'utilisateur) : en plus, une photo des
  statistiques est prise chaque jour. Elle permet les périodes « cette
  semaine » et « ce mois-ci » et la courbe du temps de jeu. Les totaux restent
  disponibles comme en A.
- **Noms bricolés depuis les identifiants** (écartée) : la qualité demandée
  exige les vrais noms français.

## Conception

### Où sont les statistiques

- **Fichiers :**
  - un fichier par joueur : `<dossier du serveur>/<level-name>/stats/<uuid>.json` ;
  - `level-name` est lu dans `server.properties` (`world` par défaut), comme
    `file_manager.py` le fait déjà.
- **Formats :**
  - depuis la 1.13 : `{"stats": {"minecraft:mined": {"minecraft:stone": 12, …},
    "minecraft:custom": {…}}, "DataVersion": …}` ;
  - de 1.7.2 à 1.12 : clés à plat (`"stat.mineBlock.minecraft.stone": 12`,
    `"stat.playOneMinute": …`).
  - Les deux formats sont lus et ramenés à une forme commune :
    catégorie → identifiant → valeur.
- **Catégories 1.13+ :** `mined`, `crafted`, `used`, `broken`, `picked_up`,
  `dropped`, `killed`, `killed_by`, `custom`. Les mods ajoutent leurs propres
  identifiants (`create:…`), affichés dans les mêmes catégories.
- **Pseudos :**
  - lus dans `usercache.json` à la racine du serveur ;
  - un joueur absent de ce fichier est montré par le début de son UUID.
- **Dernière connexion :** date de modification de son fichier de stats.
- **Unités :**
  - le temps est compté en ticks (20 par seconde) : `play_time`, ou
    `play_one_minute` avant la 1.17 malgré son nom ;
  - les distances sont en centimètres (`walk_one_cm`, `fly_one_cm`, …) ;
  - l'affichage les convertit en heures et minutes, en mètres ou en km.
- **Sécurité :**
  - lecture seulement dans le dossier du serveur (`resolve_within`) ;
  - fichiers de plus de 5 Mo ignorés ;
  - un fichier illisible est ignoré sans faire échouer les autres, et un
    compteur dit combien l'ont été ;
  - seuls les fichiers nommés par un UUID sont lus.

### Noms en français

- **Source :** la traduction française officielle de la version du serveur.
  - Le document de la version, déjà lu par le catalogue
    (`piston-meta.mojang.com`), donne son `assetIndex` (URL et sha1).
  - L'index donne l'empreinte de `minecraft/lang/fr_fr.json`.
  - Le fichier se télécharge sur
    `resources.download.minecraft.net/<2 premiers caractères>/<empreinte>`.
- **Vérifications :**
  - sha1 vérifié pour l'index et pour le fichier ;
  - hôte ajouté à la liste fermée des hôtes de confiance ;
  - mis en cache sur disque, par version.
- **Correspondance des clés (1.13+) :**
  - bloc → `block.minecraft.<id>` ;
  - objet → `item.minecraft.<id>` ;
  - mob → `entity.minecraft.<id>` ;
  - statistique de `custom` → `stat.minecraft.<id>`.
- **Mods :** leurs traductions sont lues dans leurs propres jars, dans le
  dossier `mods` du serveur (`assets/<mod>/lang/fr_fr.json`, sinon
  `en_us.json`).
- **Repli :**
  - sans traduction (hors ligne, version 1.7.2–1.12 au format `.lang`
    différent, mod sans traduction), le nom est tiré de l'identifiant
    (`deepslate_diamond_ore` → « Deepslate diamond ore ») ;
  - l'interface le montre discrètement.
- **Disponibilité :** la page ne bloque jamais sur ce téléchargement. Les noms
  arrivent quand ils sont prêts.

### Historique

- **Table `player_stat_snapshots`** (migration `0015`) :
  - colonnes : `server_id` (suppression en cascade avec le serveur), `uuid`,
    `taken_at` (`UTCDateTime`) et `data` ;
  - `data` contient les statistiques sous la forme commune, en JSON compressé
    (zlib), soit quelques Ko ;
  - contrainte d'unicité sur `(server_id, uuid, taken_at)`.
- **Quand une photo est prise :**
  - une fois par jour pendant que le serveur tourne, par un fil qui se réveille
    régulièrement ;
  - à chaque arrêt du serveur, par un `exit_listener` ;
  - au lancement de MineControl, pour les serveurs arrêtés dont les fichiers
    ont changé depuis la dernière photo.
- **Pour qui :** seulement les joueurs dont le fichier a changé depuis leur
  dernière photo.
- **Calcul d'une période** (début : lundi 00:00 pour la semaine, le 1er à
  00:00 pour le mois, à l'heure du PC) :
  - valeur de la période = total actuel − base ;
  - **base** = la dernière photo du joueur prise au plus tard au début de la
    période ;
  - si le joueur n'a aucune photo avant le début, mais que l'historique du
    serveur existait déjà, c'est un nouveau joueur : base à zéro ;
  - si l'historique du serveur a commencé après le début de la période, la
    base est la première photo du joueur. L'interface indique alors
    « historique depuis le <date> ».
  - Si une valeur actuelle est plus petite que sa base (monde recréé), la
    valeur actuelle est prise telle quelle.
- **Courbe du temps de jeu :** une valeur par jour, tirée des photos.
- Les photos sont supprimées avec le serveur. Pas de limite de durée : la
  place reste minime.

### API

- `GET /api/v1/servers/{id}/stats?period=total|month|week` :
  - les joueurs : uuid, pseudo, dernière connexion, et les 5 chiffres du
    classement ;
  - les records et les totaux du serveur ;
  - la date du début de l'historique ;
  - le nombre de fichiers ignorés ;
  - si les noms français sont prêts.
- `GET /api/v1/servers/{id}/stats/players/{uuid}?period=…` :
  - toutes les statistiques du joueur, par catégorie, avec leur nom affiché et
    leur unité ;
  - la courbe de son temps de jeu.
- Serveur sans statistiques : une réponse vide qui en donne la raison (jamais
  joué, ou version avant 1.7.2).

### Interface

- Onglet « Statistiques » après « Joueurs ».
- En haut, le choix de période ; puis les records, en tuiles.
- Le classement en tableau, trié par colonne et lisible sur petit écran.
- La fiche s'ouvre dans l'onglet, avec un retour au classement :
  - tuiles des chiffres clés ;
  - courbe du temps de jeu (Recharts) ;
  - sections repliables par thème, avec barres proportionnelles et
    recherche.
- États :
  - chargement ;
  - aucune statistique (le serveur n'a jamais accueilli de joueur) ;
  - version trop ancienne ;
  - historique trop court pour la période ;
  - erreur.

## Laissé au constructeur

- Les seuils exacts des records : un record n'est pas décerné à zéro.
- La liste précise des « divers » mis en avant dans la fiche (sauts, coffres
  ouverts, échanges avec les villageois…).
- Le rythme du fil des photos quotidiennes.
- La forme exacte des réponses de l'API.
