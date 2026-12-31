# 0104 - Un diagnostic permanent, sans rien écrire dans la console

- **Complète** : [ADR 0016](0016-monitoring-des-serveurs.md), [ADR 0021](0021-diagnostic-et-performances.md), [ADR 0099](0099-cartes-endormies.md),
  [ADR 0103](0103-mises-a-jour-sures.md)

## Contexte

- MineControl ne montrait que le processeur, la mémoire du processus et les joueurs. Le TPS n'était mesuré que sur un clic, parce que la commande s'écrit dans la
  console du serveur (ADR 0016).
- Pour savoir si une soirée ralentit, et pourquoi, il faut des mesures continues : la durée des ticks, la mémoire de Java, ses pauses, les mondes chargés.
- Une mesure absente ne doit jamais ressembler à un zéro.

## Décision

- **RCON, sur cette machine seulement.** Une question posée par RCON reçoit sa réponse en 0,2 à 1,5 ms et n'écrit rien dans la console. Une seule connexion reste
  ouverte par serveur : elle y laisse une ligne quand elle s'ouvre et une quand elle se ferme.
  - Il n'est ouvert que sur un Paper qui connaît `rcon.ip`, ce que MineControl vérifie dans le serveur lui-même. Seul compte le serveur que `server.jar` annonce, avec la bonne empreinte SHA-256 : les versions précédentes restent dans le dossier et ne prouvent rien. Au moindre doute, RCON reste fermé. Il écoute alors sur 127.0.0.1. Ailleurs, RCON
    écouterait sur toutes les adresses de la machine : MineControl ne l'ouvre pas, et dit que la mesure n'est pas disponible.
  - Le mot de passe est aléatoire, refait à chaque démarrage, jamais affiché, et retiré des sauvegardes. Avant de l'envoyer, MineControl vérifie que c'est bien le
    serveur qui écoute, et seulement sur 127.0.0.1.
  - Un RCON réglé par l'utilisateur n'est jamais modifié. MineControl s'en sert tel quel.
- **Les pauses de Java** viennent d'un petit journal que Java écrit lui-même (`logs/minecontrol-gc.log`, 4 Mo au plus). Java 8 ne sait pas le faire.
- **Trois niveaux, au choix pour chaque serveur.**

| Niveau | Ce qui est mesuré |
|---|---|
| Coupé | Rien. RCON et le journal ne sont pas préparés au démarrage suivant |
| Essentiel (par défaut) | TPS, durée des ticks (moyenne, P95, P99, la plus longue), mémoire de Java, pauses, ralentissements |
| Avancé | En plus, tant que la page est ouverte : chunks et entités de chaque monde, arènes, temps de réveil |

- **Le TPS est calculé**, pas estimé par le serveur : ticks passés entre deux mesures, divisés par le temps écoulé. Un serveur que Minecraft met en pause faute de joueurs est
  « en pause », pas lent.
- **Les ralentissements sont gardés** 30 jours, 200 au plus par serveur, avec ce qui se passait à ce moment-là : joueurs, jeux, sauvegarde, préparation du monde.
  Le panneau dit « pendant », jamais « à cause de ». La première minute d'un démarrage, toujours lente, ne compte pas.
- **Chaque mesure absente donne sa raison** : serveur arrêté, logiciel, version, Java 8, prochain démarrage, pause, pas de réponse. L'API renvoie `null` avec cette raison.
- **Les anomalies** ne reposent que sur des faits lus : plugin installé puis disparu, arrêts inattendus, disque presque plein, mémoire pleine après un nettoyage,
  mise à jour interrompue ou annulée, points suspendus. Chacune dit quoi faire.
- **Les mini-jeux tiennent la liste** des arènes éveillées et des vingt derniers réveils (révision 51), dans un stockage que MineControl lit. Un serveur plus ancien
  n'a pas ces deux mesures avant sa mise à jour.
- **Une liste est demandée élément par élément.** Par RCON, Minecraft coupe une longue réponse par « ... » après une centaine de caractères, sans le dire. Les
  robots l'ont montré avec quatre arènes éveillées (ADR 0105). La console, elle, donne toute la réponse.
- **L'onglet « Graphiques » devient « Diagnostic »** et garde ses courbes. L'ancienne adresse l'ouvre toujours. Le même onglet montre les versions, le journal des mises à
  jour, la vérification des fichiers et le retour à la version précédente (ADR 0103).

## Mesures

Serveur Hanami d'essai sous Windows, Paper 26.1.2, deux robots connectés, niveau avancé.

- RCON n'écoute que sur 127.0.0.1, et la console ne reçoit que l'ouverture et la fermeture de la connexion.
- Coût : deux séries de 25 secondes par niveau. Java prend 5 et 7 % d'un cœur diagnostic coupé, 8 et 4 % au niveau essentiel, 4 et 3 % au niveau avancé avec la page
  ouverte. L'écart entre deux séries identiques est plus grand que l'écart entre les niveaux : le coût n'est pas visible.
- Toutes les mesures avancées ensemble arrivent en 17 ms.
- Réveil d'une carte par un vrai robot : une seule arène s'éveille sur 59, en 699 ms.
- Un blocage provoqué de 1,4 seconde est mesuré, puis noté dans les ralentissements. Ce contrôle a trouvé un défaut que les tests n'avaient pas : changer un réglage
  faisait oublier les ralentissements de la minute suivante.

## Conséquences

- Un serveur déjà en marche quand MineControl est mis à jour n'est mesuré qu'à partir de son prochain démarrage.
- Vanilla, Fabric, NeoForge, Forge et les vieux Paper gardent la mesure du TPS sur demande et l'historique du processeur et de la mémoire. Les pauses de Java y sont mesurées, et
  la mémoire de Java y est connue au dernier nettoyage.
- Le mot de passe de RCON est lisible dans `server.properties` par qui peut déjà lire les fichiers du serveur, comme celui de MSMP.
- Reste à faire : le même contrôle sur la machine Linux.
