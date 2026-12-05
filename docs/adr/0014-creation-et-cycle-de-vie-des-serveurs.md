# 0014 – Création et cycle de vie des serveurs

- **Statut** : acceptée, implémentée (phase 7) — 2026-12-05
- **Précise** : [ADR 0002](0002-cycle-de-vie-des-serveurs.md) (les serveurs
  s'arrêtent avec MineControl) et [ADR 0010](0010-processus-java-sous-windows.md)
  (processus Java sous Windows)
- **Précisée par** : [ADR 0019](0019-configuration-et-fichiers.md) (les autres
  clés de `server.properties` se modifient depuis l'interface)

## Contexte

Les ADR 0002 et 0010 fixent le principe : des processus Java indépendants,
arrêtés proprement avec MineControl, et des orphelins détectés après un
plantage. La phase 7 devait encore trancher plusieurs points :

- comment installer les fichiers d'un serveur ;
- comment recueillir l'acceptation de l'EULA ;
- quand un arrêt forcé est permis ;
- que faire d'un orphelin sans MSMP (Minecraft avant 1.21.9) ;
- que faire du pare-feu Windows.

## Décision

### Création et installation

- **Vérifications avant d'enregistrer** : la version doit exister avec un
  serveur, et le logiciel choisi doit publier un jar pour elle. Pour Paper,
  il faut un build stable : un build expérimental ne suffit pas. Il faut
  aussi une LTS Java assez récente. Le Java du serveur est la LTS choisie
  selon l'[ADR 0013](0013-environnements-java-geres.md) ; le build Paper est
  le dernier build stable. Ces deux valeurs viennent du catalogue, jamais de
  l'appelant.
- **Installation en arrière-plan** : deux installations au plus en parallèle.
  Le jar est téléchargé en HTTPS, uniquement depuis `piston-data.mojang.com`,
  `launcher.mojang.com` ou `fill-data.papermc.io`. La taille est bornée, et
  l'empreinte est vérifiée : sha1 de Mojang ou sha256 de Paper. Le jar
  remplace l'ancien par un renommage atomique. Une installation coupée par
  l'arrêt de MineControl est marquée en échec au démarrage suivant, et
  l'utilisateur peut la relancer.
- **Java** : il n'est nécessaire qu'au démarrage. La création ne l'attend donc
  pas, et l'assistant propose d'installer le Java manquant.

### EULA

- Elle n'est **jamais acceptée automatiquement**, ni par défaut. La case de
  l'assistant n'est jamais cochée d'avance ; l'utilisateur peut aussi
  l'accepter plus tard depuis la carte du serveur. Chaque fois, un lien mène
  au texte officiel (https://aka.ms/MinecraftEULA).
- L'acceptation est enregistrée avec sa date (`eula_accepted_at`).
  `eula.txt` n'est écrit qu'après cette acceptation.
- Un serveur dont l'EULA n'est pas acceptée ne démarre pas
  (`eula_not_accepted`).

### Fichiers du serveur

- `server.properties` : MineControl ne gère que ses propres clés (port,
  joueurs, mode, difficulté, MOTD, MSMP) et laisse les autres lignes telles
  quelles. Le fichier reste en ASCII, avec des échappements `\uXXXX`. Le mode
  et la difficulté sont écrits en nombres : c'est lisible par toutes les
  versions, vérifié sur 1.12.2, 1.16.5 et 26.3.
- **Log4Shell** (Vanilla, versions vulnérables uniquement), selon les
  consignes de Mojang :
  - jusqu'à 1.11.2 : fichier `log4j2_17-111.xml` ;
  - avant 1.17 : fichier `log4j2_112-116.xml` ;
  - pour les versions suivantes, jusqu'à 1.18 : `-Dlog4j2.formatMsgNoLookups=true`.

  Les fichiers XML viennent de Mojang et sont vérifiés par sha1.

### Démarrage, état, arrêt

- **Vérifications avant de lancer** : le serveur doit être installé, son EULA
  acceptée et son Java installé. La mémoire libre doit couvrir le minimum
  demandé, et le port doit être libre. Chaque refus a son propre code
  d'erreur.
- **Lancement** : `java -Xms -Xmx … -jar server.jar nogui`, sans shell et isolé
  de la console ([ADR 0010](0010-processus-java-sous-windows.md)). MSMP est
  activé à chaque démarrage, sur 127.0.0.1, avec :
  - un port libre tiré au hasard ;
  - un secret aléatoire propre au serveur, que l'API n'expose jamais ;
  - TLS désactivé, puisque rien ne sort de la machine.

  Les versions antérieures à 1.21.9 ignorent ces clés.
- **État réel**, renvoyé par `/servers` : `stopped`, `starting`, `running`
  (dès la ligne `Done (…)!`), `stopping` ou `orphaned`. Pour un serveur en
  marche, l'API renvoie aussi le PID, les heures de lancement et de
  disponibilité, et si un arrêt forcé est permis.
- **Arrêt** : `stop` est envoyé sur l'entrée standard. Le redémarrage enchaîne
  un arrêt propre puis un démarrage.
- **Arrêt forcé** : c'est le dernier recours. Il n'est permis que si un arrêt
  propre attend depuis 60 s, ou s'il n'existe aucun moyen d'arrêt propre.
  L'utilisateur le confirme en retapant le nom du serveur (`?confirm=`).
- **Fermeture de MineControl** : `stop` est envoyé à tous les serveurs, puis
  MineControl attend 60 s au plus. Un serveur qui ne s'arrête pas n'est
  **jamais tué** : on le retrouve comme orphelin au démarrage suivant.

### Orphelins

- **Détection au démarrage** : une exécution encore ouverte en base est un
  orphelin si son processus existe toujours, avec le même PID, la même heure
  de création, `server.jar` dans sa ligne de commande et le dossier du serveur
  comme dossier courant. Sinon, l'exécution est close comme « perdue ».
- Un orphelin n'est **jamais tué automatiquement**. MineControl le surveille
  jusqu'à sa fin, et refuse de le démarrer ou de le redémarrer
  (`server_orphaned`).
- **Arrêt propre** par MSMP (`minecraft:server/stop`) si le processus écoute
  sur son port de gestion, c'est-à-dire pour Minecraft 1.21.9 et plus.
- **Sans MSMP** : seul l'arrêt forcé est proposé, avec confirmation et
  avertissement de perte de progression. Choix validé par le propriétaire du
  dépôt. RCON est écarté, car il ne peut pas écouter uniquement sur
  127.0.0.1 : l'activer exposerait une console d'administration au réseau.

### Suppression

- La suppression concerne un serveur arrêté, hors installation, et se
  confirme en retapant son nom.
- Le dossier est d'abord mis à l'écart (`.trash-*`). Vient ensuite la
  suppression en base, puis celle du dossier. Si l'une de ces étapes échoue,
  tout est restauré. Les restes sont nettoyés au démarrage.

### Pare-feu

- MineControl **ne modifie jamais le pare-feu** : il ne demande aucune
  élévation UAC et ne crée aucune règle. Choix validé par le propriétaire du
  dépôt.
- L'interface explique la fenêtre Windows qui s'affiche au premier lancement
  de Java :
  - refuser pour ne jouer que sur ce PC ;
  - n'autoriser que les réseaux privés pour jouer en réseau local.

  Elle donne aussi, pour chaque serveur, les commandes `netsh` à lancer en
  administrateur pour autoriser son port sur les réseaux privés ou retirer
  cette autorisation.

## Conséquences

- Un serveur ne démarre que si tout ce qu'il lui faut est présent, vérifié et
  accepté par l'utilisateur. Chaque refus est expliqué en français dans
  l'interface.
- Aucun monde n'est corrompu par MineControl : il n'arrête jamais brutalement
  un serveur sans l'accord de l'utilisateur.
- Avant 1.21.9, un orphelin ne peut être arrêté que de force. Le risque est
  limité : il faut un plantage de MineControl, et le serveur sauvegarde
  automatiquement.
- Les essais manuels réels (26.3, 1.12.2 sous Java 8) ont validé le
  démarrage, l'arrêt, le redémarrage, la reprise d'un orphelin par MSMP et
  l'arrêt forcé.
- Pour les phases suivantes :
  - la console en temps réel (la sortie est déjà gardée en mémoire, 2 000
    lignes) ;
  - le monitoring par serveur ;
  - la modification des réglages depuis l'interface (l'API `PATCH` existe
    déjà).
