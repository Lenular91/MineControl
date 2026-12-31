# 0016 – Monitoring des serveurs

- **Statut** : acceptée, implémentée (phase 9) — 2026-12-05
- **Précise** : [ADR 0010](0010-processus-java-sous-windows.md) (MSMP) et
  [ADR 0015](0015-console-temps-reel.md) (console)
- **Précisée par** : [ADR 0017](0017-gestion-des-joueurs.md) (gestion des
  joueurs) et [ADR 0104](0104-diagnostic-d-un-serveur.md) (TPS mesuré en
  continu par RCON, sans rien écrire dans la console)

## Contexte

Les spécifications demandent, pour chaque serveur, le CPU et la RAM du
processus, la RAM maximale, le nombre de joueurs, la durée de fonctionnement
et le TPS lorsque la mesure est disponible. Le tableau de bord doit aussi
montrer les joueurs connectés, le CPU et la RAM utilisés et l'état des
serveurs. La phase 9 devait trancher :

- où prendre le nombre de joueurs, sachant que MSMP n'existe qu'à partir de
  Minecraft 1.21.9 ;
- s'il fallait mesurer le TPS, qu'aucune version n'expose sans envoyer de
  commande ;
- où garder l'historique des mesures.

## Décision

### Mesures des processus

- `MetricsSampler` (`services/metrics.py`) mesure toutes les **5 s** chaque
  processus en marche, orphelins compris, avec psutil :
  - **CPU** : part de toute la machine (100 % = tous les cœurs), pour être
    comparable au tableau de bord. La première mesure d'un processus n'a pas
    encore d'intervalle : elle est vide ;
  - **mémoire** : mémoire résidente du processus Java (working set). Elle peut
    dépasser le maximum de Java (`-Xmx`), qui ne compte que le tas.
- La durée de fonctionnement vient de l'heure de lancement du processus, pas
  d'une mesure.
- Un processus terminé entre deux mesures, ou inaccessible, est ignoré sans
  erreur.
- Un processus créé plus de 2 s après le lancement du serveur est ignoré :
  le processus du serveur s'est terminé et Windows a donné son numéro (PID) à
  un autre programme.

### Historique en mémoire

- La **dernière heure** de chaque serveur (720 mesures) est gardée en mémoire
  seulement, choix validé. Le graphique est déjà rempli en ouvrant la page, et
  rien n'est écrit sur le disque.
- Une nouvelle exécution commence un nouvel historique. Un serveur arrêté
  garde celui de sa dernière exécution jusqu'au prochain démarrage ; sa
  suppression l'efface.
- L'historique est perdu quand MineControl s'arrête.

### Joueurs : MSMP, sinon la console

- **Minecraft 1.21.9+** : liste exacte par `minecraft:players`, sur **une
  connexion MSMP gardée ouverte** par serveur. Minecraft note chaque
  connexion dans sa console et dans `latest.log` : une connexion par mesure
  aurait ajouté deux lignes toutes les 5 s (constaté lors de l'essai réel). Si
  la connexion est coupée, elle est rouverte à la mesure suivante.
- Le secret MSMP n'est envoyé que si c'est bien le processus du serveur qui
  écoute sur le port de gestion, jamais à un autre programme qui l'aurait pris.
- **Versions plus anciennes**, ou MSMP qui ne répond pas encore : estimation à
  partir des lignes `<nom> joined the game` et `<nom> left the game` de
  l'exécution en cours. Seules les lignes écrites par le serveur comptent : un
  joueur qui écrit cette phrase dans le chat ne fausse pas le compte.
  L'interface marque ce nombre « estimé ».
- **Orphelin sans MSMP** : nombre inconnu, car MineControl n'a pas sa console.
- Rien n'est jamais envoyé à la console du serveur pour compter les joueurs.

### TPS

- Pas mesuré pour l'instant, choix validé. L'API renvoie toujours `tps: null`
  et l'interface affiche « Non disponible ».
- **Précisé par l'[ADR 0021](0021-diagnostic-et-performances.md)** (phase 14) :
  le TPS est mesuré seulement quand l'utilisateur clique sur « Mesurer »
  (`tps` sur Paper, `tick query` sur Vanilla 1.20.3+). `tps` renvoie la
  dernière mesure de l'exécution en cours, sinon `null`. Rien n'est envoyé
  en tâche de fond.

### API et interface

- Chaque réponse serveur porte, dans `process.metrics`, la dernière mesure du
  processus en cours : CPU, mémoire, nombre de joueurs et sa source. C'est
  aussi le cas des réponses aux actions.
- `GET /api/v1/servers/{id}/metrics` renvoie l'état du serveur, la durée de
  fonctionnement, le maximum de Java, les joueurs (nombre, noms, source), le
  TPS (vide) et l'historique.
- **Page du serveur** : 5 tuiles (processeur, mémoire, joueurs, durée,
  TPS) et 3 graphiques de la dernière heure, un par mesure. On ne met jamais
  deux échelles sur un même axe, et la ligne du maximum de Java est tracée
  sur le graphique de la mémoire.
- **Tableau de bord** : totaux des serveurs en marche (joueurs, processeur,
  mémoire) et état de chaque serveur. Un serveur pas encore mesuré, ou dont
  les joueurs sont inconnus, est signalé au lieu d'être compté pour zéro.

## Options écartées

- **Commande `list` envoyée régulièrement** : elle marche pour toutes les
  versions, mais remplit la console et le journal du serveur.
- **TPS par `tps` (Paper) ou `tick query` (Vanilla 1.20.3+)** : même
  inconvénient, et il faudrait analyser des réponses dont le format change
  selon les versions.
- **Historique dans SQLite** : il survivrait aux redémarrages, mais au prix
  d'une écriture sur le disque toutes les 5 s et d'une migration, pour un
  besoin non exprimé.
- **Historique dans le navigateur** (comme le graphique des ressources de la
  machine) : le graphique repartirait de zéro à chaque ouverture de la page.
- **Notifications MSMP** (`players/joined`, `players/left`) : elles évitent
  d'interroger, mais il faudrait suivre l'état de la connexion pour ne rien
  manquer. Interroger toutes les 5 s sur une connexion ouverte est plus simple
  et donne toujours la liste exacte.

## Conséquences

- L'historique d'un serveur ne couvre que ce que MineControl a vu : rien
  avant son lancement, rien après sa fermeture.
- Le nombre de joueurs d'une version sans MSMP n'est exact que si MineControl
  a lancé le serveur avant l'arrivée des joueurs.
- MineControl garde une connexion MSMP ouverte par serveur en marche
  (1.21.9+). Minecraft l'indique une fois par exécution dans sa console.
- Le TPS pourra être ajouté plus tard sans changer l'API : le champ existe
  déjà.
