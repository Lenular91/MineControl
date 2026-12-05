# 0017 – Gestion des joueurs

- **Statut** : acceptée, implémentée (phase 10) — 2026-12-05
- **Précise** : [ADR 0015](0015-console-temps-reel.md) (commandes sur
  l'entrée standard) et [ADR 0016](0016-monitoring-des-serveurs.md) (joueurs
  connectés)

## Contexte

Les spécifications (P1) demandent de gérer les joueurs : la whitelist, les
opérateurs et les bannissements. Minecraft garde ces listes dans des fichiers
du dossier du serveur. Leur format dépend de la version :

- en JSON depuis la 1.7.6 : `whitelist.json`, `ops.json`,
  `banned-players.json` et `banned-ips.json` ;
- avant, dans des fichiers texte : `white-list.txt` et `ops.txt` (un nom par
  ligne), `banned-players.txt` et `banned-ips.txt`
  (`nom|date|source|expiration|raison`).

Un serveur en marche garde ces listes en mémoire et réécrit ses fichiers à
chaque changement. Un fichier modifié par un autre programme pendant que le
serveur tourne est donc écrasé.

La phase 10 devait trancher :

- s'il fallait modifier ces listes avec le serveur arrêté ;
- comment les modifier avec le serveur en marche ;
- comment savoir si un changement a réellement eu lieu.

## Décision

### Lecture : les fichiers de Minecraft

- `read_player_lists` (`services/player_lists.py`) lit les quatre listes, en
  JSON ou dans l'ancien format texte. Le JSON est préféré quand les deux
  existent.
- L'état de la whitelist vient de la propriété `white-list` de
  `server.properties`.
- Un fichier absent donne une liste vide. Un fichier illisible (JSON invalide,
  encodage incorrect, plus de 5 Mio) est signalé dans `unreadable`, sans que
  son contenu soit deviné ; les autres listes restent lues.
- Les listes sont lisibles même serveur arrêté.

### Modifications : serveur en marche seulement

- Choix validé : MineControl n'écrit jamais ces fichiers. Toute modification
  passe par le serveur en marche, qui la vérifie (par exemple, que le joueur
  existe) et enregistre ses propres fichiers.
- Serveur arrêté, en démarrage ou en arrêt : `409 server_not_running` ou
  `409 server_stopping`. Orphelin : `409 console_unavailable`, car
  MineControl n'a plus son entrée standard.

### Commandes console, construites par MineControl

- Chaque action devient la commande console qui existe dans toutes les
  versions : `whitelist add|remove|on|off`, `op`, `deop`, `ban`, `pardon`,
  `ban-ip`, `pardon-ip` et `kick`.
- La commande est construite seulement à partir de parties vérifiées, jamais
  à partir du texte saisi tel quel :
  - nom de joueur : 1 à 16 lettres, chiffres ou `_` (ni espace, ni
    sélecteur `@a`) ;
  - adresse : IPv4 seulement, comme l'accepte Minecraft ;
  - raison (`ban`, `ban-ip`, `kick`) : une ligne, sans caractère de
    contrôle, 200 caractères au plus.
  Sans ces règles, une seule requête pourrait envoyer plusieurs commandes.
- La commande apparaît dans la console (`> ban Alex …`), mais pas dans
  l'historique des commandes de l'utilisateur : ce n'est pas lui qui l'a
  tapée.

### Confirmation : relecture des fichiers

- Après l'envoi, MineControl relit les listes pendant **3 s** au plus. La
  réponse indique `applied: true` si le changement y apparaît.
- Sinon, il est seulement **envoyé** : joueur inconnu, version qui
  n'enregistre pas l'état de la whitelist dans `server.properties`, ou
  serveur trop occupé. La console du serveur dit pourquoi.
- Une expulsion ne laisse aucune trace dans les fichiers : elle est toujours
  signalée comme envoyée.
- Chaque action ajoute un événement `players.*` au journal, « appliquée » ou
  « demandée » selon le résultat.

### API et interface

- `GET /api/v1/servers/{id}/players` : joueurs connectés (ceux du monitoring),
  état de la whitelist, les quatre listes et les fichiers illisibles.
- `POST /api/v1/servers/{id}/players/actions` :
  `{action, target, reason}`. La réponse donne la commande envoyée, `applied`
  et les listes relues.
- La page du serveur a une section « Joueurs » : connectés, whitelist,
  opérateurs, joueurs bannis et adresses IP bannies. Le bannissement et
  l'expulsion sont confirmés d'abord, avec une raison facultative. Les noms
  et adresses sont vérifiés avant l'envoi. Serveur arrêté, les listes sont
  visibles mais pas modifiables.

## Options écartées

- **Écrire les fichiers avec le serveur arrêté** : il faudrait retrouver
  l'UUID de chaque joueur auprès de Mojang (et les UUID hors ligne pour les
  serveurs en `online-mode=false`), reproduire chaque format de fichier, et
  le serveur pourrait écraser le changement s'il tourne en fait. Écarté pour
  l'instant ; possible plus tard.
- **MSMP** (`minecraft:allowlist`, `minecraft:bans`, `minecraft:operators`…) :
  réponses exactes, mais seulement en 1.21.9+ et pas pour les orphelins sans
  connexion. Il aurait fallu deux chemins, alors que la console couvre toutes
  les versions.
- **Analyser la réponse de la console** : son texte change selon les versions
  et la langue des messages ; relire les fichiers est plus sûr.
- **Envoyer le texte saisi dans une commande libre** : la console le permet
  déjà, pour qui le veut.

## Conséquences

- Les listes d'un serveur arrêté ne sont pas modifiables depuis MineControl.
- Un changement « envoyé » peut quand même s'appliquer plus tard : la liste
  est relue toutes les 5 s par l'interface.
- Les adresses IPv6 ne peuvent pas être bannies, comme dans Minecraft.
- Une action attend jusqu'à 3 s la confirmation avant de répondre.
