# 0021 – Diagnostic, TPS et réglages de performance

- **Statut** : acceptée, implémentée (phase 14) — 2026-12-06
- **Précise** : [ADR 0016](0016-monitoring-des-serveurs.md) (le TPS, d'abord
  écarté, est mesuré à la demande) et
  [ADR 0019](0019-configuration-et-fichiers.md) (réglages d'un serveur)
- **Précisée par** : [ADR 0038](0038-serveur-optimise.md) (serveur optimisé
  dès la création) et [ADR 0104](0104-diagnostic-d-un-serveur.md) (mesures
  permanentes et onglet Diagnostic)

## Contexte

Les phases 1 à 13 ont rendu les serveurs Vanilla et Paper utilisables. Avant
les mods, la phase 14 devait les rendre plus clairs et plus rapides :

- la page d'un serveur s'allongeait section après section ;
- un serveur qui plante ou ralentit ne disait pas pourquoi ;
- le TPS, le chiffre que regardent les joueurs, n'était pas mesuré ;
- Java démarrait sans réglage adapté à Minecraft ;
- l'interface ne permettait pas de modifier la mémoire, le port ou les
  joueurs d'un serveur existant, alors que l'API le permettait.

Choix validés au questionnaire : page en onglets, diagnostic des plantages,
mesure du TPS, optimisation des performances. Les essais réels sont faits
par l'utilisateur.

## Décision

### Page du serveur en onglets

- Sections : Console, Joueurs, Sauvegardes, Réglages, Plugins, Fichiers,
  Graphiques. L'onglet ouvert est dans l'adresse (`?onglet=reglages`), il
  survit à un rechargement et peut être lié.
- Seul l'onglet ouvert charge ses données. La console reste montée, cachée,
  pour garder sa connexion et sa position.
- La carte du serveur (état, actions) reste à droite, collante ; elle passe
  en haut sur un écran étroit.

### Diagnostic

- `GET /servers/{id}/diagnostics` lit la sortie de la dernière exécution :
  en mémoire, sinon la fin de `logs/latest.log`. Il y ajoute le plus récent
  rapport de `crash-reports/` écrit depuis le début de cette exécution.
  Les chemins passent par `locate` : aucun lien suivi, rien hors du dossier.
- Règles écrites à la main, une expression régulière par cause connue :
  mémoire épuisée, port pris, Java trop ancien, EULA, monde verrouillé ou
  illisible, dépendance de plugin manquante, plugin en échec, serveur figé,
  plantage, chunks illisibles, serveur surchargé (`Can't keep up`).
- Chaque cause garde la première ligne trouvée, montrée à l'utilisateur, et
  le nombre de lignes. C'est une cause probable, présentée comme telle.
- Page serveur : un encadré au-dessus des onglets, seulement s'il y a
  quelque chose à dire (plantage, ou cause trouvée). Chaque cause explique
  quoi faire et mène à l'onglet utile. L'encadré se masque jusqu'à
  l'exécution suivante (mémorisé dans le navigateur).
- Rien n'est envoyé ailleurs : les journaux contiennent des noms de joueurs
  et des adresses IP.

### TPS mesuré à la demande

- Le protocole MSMP n'expose ni TPS ni temps par tick (vérifié dans sa
  documentation). Aucune version ne le donne sans commande.
- Choix validé : un bouton « Mesurer » sur la tuile TPS. Il envoie :
  - `tps` sur Paper : la valeur sur la dernière minute est gardée ;
  - `tick query` sur Vanilla 1.20.3+ (snapshot 23w43a, date du catalogue) :
    l'état, le rythme visé et le temps moyen par tick (MSPT). Le TPS vaut le
    rythme visé, ou moins si un tick dure plus que sa part de seconde.
  - Avant 1.20.3 : `tps_unsupported` (422).
- C'est l'exception à l'[ADR 0016](0016-monitoring-des-serveurs.md) :
  seulement sur clic, jamais en tâche de fond, donc la console ne se remplit
  pas. La commande passe par `send_internal` : visible dans la console, hors
  de l'historique de l'utilisateur.
- Seules les lignes écrites par le serveur après l'envoi sont lues, et
  seulement celles qui commencent par le préfixe du journal : un joueur qui
  écrit la même phrase dans le chat ne fausse rien. Vanilla 26.x ajoute
  « System chat: » après ce préfixe, et écrit le temps par tick sur une
  ligne de suite sans préfixe (constaté lors d'un essai réel) : les deux
  formes sont lues. Sans réponse en 3 s :
  `tps_no_answer` (503).
- La dernière mesure est gardée en mémoire et renvoyée par
  `GET …/metrics` (`tps`) tant que dure l'exécution.

### Configuration d'un serveur dans l'interface

- Onglet Réglages, carte « Configuration » : nom, mémoire, port, joueurs,
  mode, difficulté, options Java, message d'accueil. Mêmes champs et mêmes
  vérifications que l'assistant de création.
- Seulement serveur arrêté, comme l'API (`PATCH /servers/{id}`) ; seuls les
  champs changés sont envoyés.

### Options Java

- Colonne `servers.jvm_profile` (migration `0007`) : `standard` (la mémoire
  seulement) ou `optimized`.
- **Optimisé** : G1 réglé pour Minecraft (les réglages connus sous le nom de
  « flags d'Aikar »), avec deux adaptations :
  - seulement des options qui existent de Java 8 à Java 25 : une option
    retirée par un Java plus récent empêcherait le démarrage ;
    `-XX:+UseG1GC` est toujours donné, car Java 8 ne le choisit pas seul ;
  - la taille des régions et la jeune génération suivent la mémoire
    maximale (moins de 4 Go : G1 choisit ; 12 Go et plus : réglages des
    gros tas) ; `AlwaysPreTouch` est écarté.
- **Mémoire rendue** (2026-12-30) : `MinHeapFreeRatio=10` et
  `MaxHeapFreeRatio=30`. Un serveur demande bien plus de mémoire pour
  démarrer que pour tourner, et G1 garde par défaut jusqu'à 70 % de son tas
  vide : un serveur de mini-jeux réglé de 2 à 4 Go restait à 4,3 Go sans
  aucun joueur, pour 1,3 Go utiles. Avec ces options, il redescend à 2,5 Go.
  Il ne descend jamais sous la mémoire minimale. Avant Java 12, G1 ne rend
  la mémoire qu'après une collecte complète : l'option est alors sans effet
  ou presque.
  - En jeu (deux courses d'élytres à la fois) : 2,5 Go au lieu de 4,4 Go.
    Les pauses sont plus nombreuses (26 au lieu de 6 en 114 s) mais plus
    courtes (20 ms au plus au lieu de 36 ms), sous les 50 ms d'un tick.
  - `G1PeriodicGCInterval` est écarté : seul, il ne rend rien (4,0 Go), et
    il n'existe pas avant Java 12.
  - `UseCompactObjectHeaders` (Java 25) est écarté pour l'instant : environ
    150 Mo de moins, mais une option à part selon la version de Java.
- Choix validé : « Optimisé » par défaut pour les nouveaux serveurs ; les
  serveurs existants gardent « Standard », leur démarrage ne change pas.
- La migration ajoute la colonne par un simple `ALTER TABLE` : reconstruire
  `servers` en mode batch d'Alembic ferait perdre la collation `NOCASE` du
  nom, que SQLite ne restitue pas.

### Recommandations

- `GET /servers/{id}/recommendations` : réglages qui gagneraient à changer,
  avec la raison, les valeurs actuelles et celles proposées. Rien n'est
  modifié.
- Règles, à partir de faits seulement :
  - **plus de mémoire** : Java en a manqué (moitié en plus), ou moins de
    2 Go ;
  - **moins de mémoire** : plus des trois quarts de la machine ;
  - **options Java optimisées** : serveur encore en standard ;
  - **distances** : serveur qui ralentit (`Can't keep up`, tick figé, ou TPS
    mesuré sous 18) : `view-distance` ramenée à 8 et `simulation-distance`
    à 6 ; hors ralentissement, une distance de simulation supérieure à la
    distance d'affichage est ramenée à celle-ci.
- Une mémoire ne dépasse jamais la limite de la machine, une distance n'est
  jamais augmentée.
- Interface : carte « Recommandations » en tête de l'onglet Réglages, un
  bouton « Appliquer » par recommandation. L'application passe par les
  routes existantes (`PATCH /servers/{id}`, `PUT …/properties`) et leurs
  vérifications.

## Options écartées

- **TPS mesuré en continu** (commande toutes les N secondes) : la console et
  le journal se rempliraient, comme écarté par l'ADR 0016.
- **Lire le TPS dans un plugin ou un agent Java** : il faudrait installer
  quelque chose dans chaque serveur, et rien pour Vanilla.
- **Envoyer les journaux à un service d'analyse** : ils contiennent des
  données personnelles, et les règles locales couvrent les causes courantes.
- **Appliquer les recommandations d'office** : une distance plus courte
  change le jeu, et la mémoire dépend de ce que l'utilisateur fait d'autre
  sur la machine.
- **ZGC générationnel (Java 21+)** : il demande plus de mémoire et n'existe
  pas pour les anciennes versions ; G1 couvre toutes les versions.
- **Passer les serveurs existants en « Optimisé »** : leur démarrage
  changerait sans que l'utilisateur l'ait choisi.

## Conséquences

- Le diagnostic et les recommandations ne voient que ce que le serveur a
  écrit : une cause qu'il ne signale pas reste inconnue.
- Le format des réponses de `tps` et `tick query` est lu tel qu'écrit par
  les versions actuelles ; s'il change, la mesure répond `tps_no_answer`
  sans rien casser d'autre.
- Les options « Optimisé » doivent être confirmées par un démarrage réel par
  version de Java ; le serveur repasse en « Standard » d'un clic si besoin.
