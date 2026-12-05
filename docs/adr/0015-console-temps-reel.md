# 0015 – Console en temps réel

- **Statut** : acceptée, implémentée (phase 8) — 2026-12-05
- **Précise** : [ADR 0010](0010-processus-java-sous-windows.md) (sortie et
  entrée standard des processus Java)
- **Précisée par** : [ADR 0016](0016-monitoring-des-serveurs.md) (joueurs
  estimés d'après la console), [ADR 0017](0017-gestion-des-joueurs.md)
  (commandes construites par MineControl) et [ADR 0018](0018-sauvegardes.md)
  (`save-off`, `save-all flush`, `save-on`)

## Contexte

L'ADR 0010 lit la sortie des serveurs et leur écrit `stop` sur l'entrée
standard. La phase 8 devait en faire une console utilisable depuis le
navigateur. Plusieurs points restaient à trancher :

- comment envoyer la sortie au navigateur sans ralentir le serveur ;
- comment reprendre après une coupure sans perdre ni doubler de lignes ;
- quoi montrer pour un serveur qui n'a pas tourné depuis le lancement de
  MineControl ;
- comment envoyer des commandes sans ouvrir la porte à autre chose ;
- que faire de `stop` tapé dans la console ;
- où garder l'historique des commandes.

## Décision

### Sortie : WebSocket en lecture seule

- La sortie passe par `ConsoleHub` (`services/console.py`). Il garde les
  2 000 dernières lignes de chaque serveur, nettoyées : sans codes ANSI ni
  caractères de contrôle, tabulations remplacées par 4 espaces, coupées à
  4 096 caractères.
- Chaque ligne porte un numéro unique pour toute la vie de MineControl, et
  chaque exécution un numéro de `run`.
- Le thread qui lit le serveur ne fait qu'ajouter la ligne et réveiller les
  lecteurs (une seule fois jusqu'à leur lecture). Un lecteur lent ne bloque
  jamais le serveur : s'il a perdu des lignes, il reçoit un nouvel instantané.
- `/ws/servers/{id}/console` envoie :
  - un **instantané** (`snapshot`) à la connexion, au début d'une nouvelle
    exécution et quand le lecteur a pris du retard ;
  - puis les **lignes ajoutées** (`lines`), regroupées toutes les 100 ms, par
    paquets de 500 au plus.
- Chaque message porte `run` et `after` (dernier numéro envoyé). Le navigateur
  se reconnecte seul et les renvoie en paramètres : il ne reçoit que les lignes
  manquées, ou un instantané si elles ne sont plus en mémoire.
- La WebSocket ne reçoit rien : les commandes passent par l'API REST, validée
  par Pydantic. Elle est protégée comme le reste de l'API par `Host` et
  `Origin` ([ADR 0005](0005-protection-api-locale.md)).
- Un serveur inconnu reçoit `{"type":"error","code":"server_not_found"}`,
  puis la connexion est fermée avec le code 4404.

### Exécutions précédentes : `logs/latest.log`

- Si le serveur n'a pas tourné depuis le lancement de MineControl, la console
  montre la fin de son `logs/latest.log`, écrit par Minecraft. MineControl en
  lit au plus 1 Mio et en garde les 2 000 dernières lignes. Le fichier est lu
  en UTF-8, ou en Windows-1252 pour les anciennes versions, puis nettoyé comme
  la sortie en direct.
- Le message dit d'où viennent les lignes (`source` : `memory`, `log_file`
  ou `none`) ; l'interface l'indique.
- MineControl ne garde pas d'autre copie de la sortie.

### Commandes

- `POST /api/v1/servers/{id}/console/commands` écrit une commande Minecraft
  sur l'entrée standard du serveur, jamais dans un shell ni à Windows.
- Une commande tient sur une ligne : sans saut de ligne ni caractère de
  contrôle, 1 000 caractères au plus. Le `/` initial est retiré. Sans ces
  règles, une seule requête pourrait envoyer plusieurs commandes.
- La commande est répétée dans la console sous la forme `> commande`, car
  Minecraft ne l'affiche pas.
- **`stop`** (et `minecraft:stop`, `end`) devient un arrêt normal de
  MineControl. Le serveur apparaît « Arrêt… », la raison de fin est
  « demandée », et l'arrêt forcé reste proposé s'il ne s'arrête pas.
- Un orphelin n'a pas de console : MineControl n'a pas son entrée standard
  (`409 console_unavailable`). Les commandes sont aussi refusées si le serveur
  ne tourne pas ou s'arrête.

### Historique des commandes

- Les commandes envoyées sont gardées dans SQLite (table `console_commands`),
  200 au plus par serveur, et supprimées avec le serveur.
- Dans l'interface, ↑ et ↓ les rappellent comme dans un terminal ; une
  commande répétée plusieurs fois de suite n'est rappelée qu'une fois.

### Interface

- La console se trouve sur la page du serveur (`/servers/{id}`).
- La sortie est toujours affichée comme du texte, jamais comme du HTML.
- Les lignes sont colorées selon leur niveau : avertissement, erreur (avec
  les lignes de détail qui la suivent) ou commande envoyée.
- La recherche ne garde que les lignes qui correspondent.
- La vue suit les nouvelles lignes, sauf si l'utilisateur remonte : un bouton
  donne alors le nombre de nouvelles lignes et permet de revenir en bas.

## Options écartées

- **Server-Sent Events** : sens unique comme la sortie, mais l'interface
  relaie déjà `/ws`, et la protection par `Origin` s'applique de la même façon
  aux WebSockets.
- **Commandes sur la WebSocket** : il aurait fallu une deuxième validation et
  un deuxième format d'erreur, alors que l'API REST les a déjà.
- **Envoyer `stop` tel quel** : le serveur s'arrêterait sans que MineControl
  le sache, donc sans état « Arrêt… » ni arrêt forcé proposé.
- **Historique dans le navigateur** (`localStorage`) : perdu en changeant de
  navigateur et jamais supprimé avec le serveur.
- **Copie de la sortie par MineControl dans `logs/`** : `latest.log` existe
  déjà ; une seconde copie doublerait l'écriture sur le disque.
- **RCON** pour les commandes : il faudrait ouvrir un port et gérer un mot de
  passe, alors que l'entrée standard suffit
  ([ADR 0014](0014-creation-et-cycle-de-vie-des-serveurs.md)).

## Conséquences

- La sortie d'une exécution n'est complète que si MineControl tournait
  pendant toute l'exécution. Sinon, seul `latest.log` en donne la fin.
- Les commandes d'un orphelin restent impossibles jusqu'à ce qu'il soit arrêté
  puis relancé par MineControl.
- Les lignes en mémoire sont perdues quand MineControl s'arrête ;
  `latest.log` prend le relais au démarrage suivant.
- Supprimer un serveur efface aussi sa sortie en mémoire et son historique de
  commandes.
