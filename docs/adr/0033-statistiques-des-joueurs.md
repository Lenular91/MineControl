# 0033 – Statistiques des joueurs

- **Statut** : acceptée, implémentée (phase 26) — 2026-12-08
- **Précise** : [ADR 0006](0006-sqlite-et-migrations.md) (migration `0015`)
  et [ADR 0017](0017-gestion-des-joueurs.md) (pseudos lus dans
  `usercache.json`)
- **Conception** : [statistiques des joueurs](../superpowers/specs/2026-12-08-statistiques-joueurs-design.md)

## Contexte

L'utilisateur joue sur ses serveurs Java avec des amis. Il veut voir tout ce
que Minecraft compte pour chaque joueur (temps de jeu, morts, blocs minés,
mobs tués, distances…), le comparer, et suivre l'activité récente. Minecraft
écrit ces chiffres dans `<monde>/stats/<uuid>.json`, environ toutes les
5 minutes et à la déconnexion.

## Approches considérées

- **Lecture à la demande seule** : totaux uniquement.
- **Lecture à la demande et photos quotidiennes** (choisie) : en plus, les
  périodes « Ce mois-ci » et « Cette semaine » et la courbe du temps de jeu.
- **Noms tirés des identifiants** : écartée comme source principale ; ce
  n'est qu'un repli.

## Décision

### Lecture (`services/player_stats.py`)

- Seulement dans le dossier du serveur, monde donné par `level-name`.
- Seuls les fichiers nommés par un UUID et de 5 Mo au plus sont lus. Un
  fichier illisible est ignoré et compté (`skipped`), sans faire échouer les
  autres.
- Les formats 1.13+ (`stats` par catégorie) et 1.7.2–1.12 (clés à plat) sont
  ramenés à une forme commune : catégorie → identifiant → valeur.
- Rien n'est envoyé au serveur Minecraft. Aucun chiffre n'est inventé : une
  statistique absente reste absente, un record n'est pas décerné à zéro.

### Historique (`services/stat_history.py`)

- Table `player_stat_snapshots` (migration `0015`) : `server_id` (cascade),
  `uuid`, `taken_at`, `data` (JSON compressé par zlib, quelques Ko).
- Une photo n'est prise que pour un joueur dont le fichier a changé depuis la
  dernière :
  - chaque jour pendant que le serveur tourne (fil vérifiant toutes les
    heures) ;
  - à chaque arrêt du serveur (`exit_listener`) ;
  - au lancement de MineControl et à son arrêt, après celui des serveurs.
- Période (semaine depuis lundi 00:00, mois depuis le 1er, à l'heure du PC) :
  total actuel moins la dernière photo prise au plus tard au début. Un
  nouveau joueur part de zéro ; un historique plus récent que la période part
  de la première photo, et l'interface affiche « historique depuis le … ». Une
  valeur plus petite que sa base (monde recréé) est prise telle quelle.

### Noms français (`services/stat_names.py`)

- Traduction officielle `minecraft/lang/fr_fr.json` de la version du
  serveur : index des ressources donné par le document de la version, puis
  fichier sur `resources.download.minecraft.net`, ajouté à la liste fermée
  des hôtes. sha1 vérifié pour les deux, mis en cache sur disque.
- Téléchargée dans un fil au premier besoin : l'API répond tout de suite avec
  `names_ready: false`, l'interface redemande toutes les 5 s.
- Mods : leurs `assets/<mod>/lang/fr_fr.json` (sinon `en_us.json`) lus dans
  les jars du dossier `mods`.
- Repli : un nom tiré de l'identifiant, signalé discrètement (hors ligne,
  versions avant 1.13, mod sans traduction).

### API et interface

- `GET /api/v1/servers/{id}/stats?period=total|month|week` : records,
  totaux, classement, début de l'historique, fichiers ignorés, raison d'une
  réponse vide (jamais joué, version avant 1.7.2).
- `GET /api/v1/servers/{id}/stats/players/{uuid}` : toutes les statistiques
  par catégorie, avec nom et unité, et le temps de jeu des 30 derniers jours.
- Onglet « Statistiques » : choix de période, records, classement trié par
  colonne, fiche du joueur (chiffres clés, courbe, sections repliables,
  recherche). Période et joueur sont dans l'URL. Rafraîchi toutes les minutes
  pendant que le serveur tourne.

## Conséquences

- Les chiffres ont jusqu'à 5 minutes de retard : c'est le rythme de
  Minecraft.
- L'historique commence avec cette version de MineControl ; le passé n'est
  pas reconstitué.
- Essai réel (dossier de test isolé, version 1.21.4) : traduction téléchargée
  en 1,2 s (« Roche », « Établi », « Squelette »), records calculés, une photo
  enregistrée.
