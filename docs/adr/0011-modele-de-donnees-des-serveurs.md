# 0011 – Modèle de données des serveurs

- **Statut** : acceptée — 2026-12-04

## Contexte

MineControl doit retrouver ses serveurs après un redémarrage, tenir un journal
des événements récents et reconnaître les processus orphelins
([ADR 0002](0002-cycle-de-vie-des-serveurs.md), [ADR 0010](0010-processus-java-sous-windows.md)).
Créer un serveur suppose aussi le catalogue des versions (phase 5) et Java
(phase 6).

## Décision

- **Trois tables** (migration `0002`) :
  - `servers` : la configuration. L'identifiant (UUID hexadécimal) nomme aussi
    le dossier `servers/<id>`. Le nom est unique sans tenir compte de la casse
    (`NOCASE`, lettres ASCII), le port est unique.
  - `server_runs` : une ligne par exécution (début, fin, PID, heure de création
    du processus, code de sortie, raison de l'arrêt). Une seule exécution
    ouverte par serveur, garantie par un index unique partiel. Une exécution
    restée ouverte au démarrage signale un orphelin possible.
  - `events` : le journal. Une entrée survit à la suppression de son serveur
    (`server_id` passe à NULL).
- **La base garantit ce qu'elle peut** : plages (port 1024–65535, mémoire
  ≥ 512 Mo et min ≤ max, joueurs 1–1000, Java ≥ 8), valeurs d'énumération
  stockées en texte avec contrainte `CHECK`, clés étrangères.
- **Les services vérifient d'abord** les mêmes règles pour renvoyer des erreurs
  claires (`name_taken`, `port_taken`, `server_running`, `invalid_*`…), plus
  celles qui demandent du contexte, comme la mémoire de la machine. Les
  erreurs métier (`ServiceError`) ne connaissent pas HTTP ; l'API les traduit
  en 404, 409 ou 422.
- **Dates en UTC** : stockées sans fuseau, relues en UTC. Une date sans fuseau
  est refusée, pour qu'aucune heure locale ne soit enregistrée par erreur.
- **L'EULA n'est jamais acceptée d'office** : `eula_accepted_at` reste vide
  tant que l'utilisateur ne l'a pas acceptée explicitement.
- **Suppression confirmée** : il faut retaper le nom du serveur, et elle est
  refusée si le serveur tourne.
- **Pas d'API de création en phase 4** : sans catalogue ni installation, elle
  accepterait des versions fictives. Seules les lectures sont exposées
  (`/servers`, `/servers/{id}`, `/events`).
- **Hors de cette migration** : environnements Java, cache du catalogue et
  historique des commandes arriveront avec leurs fonctionnalités
  ([ADR 0006](0006-sqlite-et-migrations.md)).

## Conséquences

- Un test compare la dernière migration aux modèles : un écart fait échouer la
  suite. Il ne compare pas les contraintes `CHECK`, testées à part sur une base
  migrée.
- En phase 4, « en cours d'exécution » signifie seulement « une exécution est
  ouverte en base ». L'état réel du processus viendra en phase 7.
- Le secret MSMP est stocké en clair dans la base locale ; il l'est de toute
  façon dans `server.properties`. L'API ne l'expose jamais.
- `NOCASE` ne compare sans casse que les lettres ASCII : « Été » et « été »
  restent deux noms différents.
- La suppression des fichiers d'un serveur arrivera avec l'installation
  (phase 7).
