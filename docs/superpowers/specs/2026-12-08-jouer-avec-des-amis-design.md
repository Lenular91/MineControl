# Faire rejoindre des amis (phase 25) — conception

- **Date** : 2026-12-08

## Intention

Inviter des amis sur un serveur sans toucher aux réglages de la box. On
démarre le serveur, et MineControl donne l'adresse à envoyer aux amis.
Ceux-ci la collent dans Minecraft (Multijoueur, puis Ajouter un serveur),
sans rien installer.

L'utilisateur a écarté deux solutions :

- un service extérieur (playit.gg) : on ne le maîtrise pas, et il faut un
  compte en plus ;
- faire rejoindre Tailscale aux amis : trop contraignant pour eux.

## Objectifs

- Sur chaque serveur, une option **« Ouvert aux amis »**, désactivée par
  défaut.
- Tant que le serveur tourne avec cette option :
  - MineControl ouvre son port sur la box automatiquement, par UPnP ;
  - il le referme à l'arrêt.
- L'adresse à donner (`<adresse IP publique>:<port>`, sans `:25565` quand
  c'est le port par défaut) est affichée avec un bouton « Copier ».
- Quand ça ne peut pas marcher, MineControl dit pourquoi et quoi faire :
  - **UPnP absent ou désactivé** : comment l'activer dans l'interface de la
    box, et le réglage manuel en dernier recours ;
  - **pas d'adresse publique** (connexion partagée, CGNAT : la box reçoit
    elle-même une adresse privée) : impossible sans service extérieur,
    expliqué simplement ;
  - **port déjà utilisé sur la box** par un autre appareil : MineControl prend
    automatiquement le port externe libre suivant (voir plus bas).
- **Plusieurs serveurs** ouverts en même temps, sur ce PC ou sur d'autres PC
  de la maison : chacun a sa propre redirection et sa propre adresse.
- Pare-feu Windows :
  - un bouton « Autoriser dans le pare-feu Windows » lance la règle
    existante (la même que l'aide actuelle) ;
  - c'est une commande fixe, avec la confirmation administrateur de
    Windows.
- La whitelist par pseudo est proposée quand on ouvre aux amis et qu'elle
  est désactivée. Elle existe déjà (ADR 0017).

## Non-objectifs

- Une liste d'adresses IP autorisées : la whitelist par pseudo suffit,
  choix de l'utilisateur.
- Un tunnel ou un relais extérieur (playit.gg, ngrok), ou Tailscale pour
  les amis.
- Joueurs Bedrock (Geyser) : une autre idée, plus tard.
- Un nom de domaine fixe : l'adresse IP de la box peut changer, et
  MineControl affiche toujours l'actuelle.

## Anti-objectifs

- Un port laissé ouvert sur la box après l'arrêt du serveur, ou après un
  plantage de MineControl.
- MineControl lui-même joignable depuis Internet : seul le port Minecraft
  du serveur est ouvert.
- Une ouverture faite sans que l'utilisateur l'ait demandée pour ce
  serveur.

## Approches

- **UPnP piloté par MineControl** (choisie par l'utilisateur) : la
  connexion est directe, sans compte ni service extérieur. Ça ne marche que
  si la box accepte l'UPnP et a une adresse publique ; sinon, l'utilisateur
  est guidé.
- **Tunnel playit.gg** : écarté, c'est un service extérieur avec un
  compte.
- **Tailscale pour les amis** : écarté, trop contraignant pour eux.

## Conception

### UPnP (service `services/upnp.py`)

Petit client UPnP IGD, sans nouvelle dépendance :

- **Découverte** : SSDP en multidiffusion sur le réseau local, délai court.
  Description de la box lue par `httpx2`, en refusant toute adresse hors du
  réseau local. Service `WANIPConnection` ou `WANPPPConnection`.
- **Actions SOAP** :
  - `GetExternalIPAddress` ;
  - `AddPortMapping` (TCP, port externe égal au port du serveur, vers
    l'adresse locale de ce PC, bail d'une heure) ;
  - `DeletePortMapping` ;
  - `GetSpecificPortMappingEntry`, pour voir si le port est déjà pris par un
    autre appareil.
- **Port externe** : d'abord le port du serveur. S'il est pris par un autre
  appareil (ou une autre redirection), MineControl essaie les ports
  suivants, jusqu'à 20 essais, et l'adresse affichée contient le port
  obtenu. Le port externe obtenu est réutilisé tant que le serveur tourne.
- **Description** de chaque redirection : `MineControl <id court du
  serveur>`. Elle sert à reconnaître les siennes.
- **Bail** : une heure, renouvelé toutes les 30 minutes tant que le serveur
  tourne, pour les box qui refusent un bail illimité. Si MineControl
  disparaît, la box finit par fermer le port d'elle-même.
- **Au démarrage de MineControl**, les redirections `MineControl …` des
  serveurs arrêtés sont retirées. Ce sont les restes d'un plantage.
- **Adresse publique** :
  - c'est celle que la box donne par `GetExternalIPAddress` ;
  - si elle est privée (10/8, 172.16/12, 192.168/16) ou partagée
    (100.64/10), c'est l'état « pas d'adresse publique » ;
  - aucune requête vers un service extérieur.

### Cycle de vie

- La redirection est ouverte au démarrage du serveur, quand l'option est
  activée.
- Elle est fermée à l'arrêt, au plantage, et à l'arrêt de MineControl.
- L'ouverture ne bloque jamais le démarrage : un échec est seulement
  affiché, avec la raison.
- Activer ou désactiver l'option pendant que le serveur tourne ouvre ou
  ferme tout de suite.

### Données

Colonne `open_to_friends` sur les serveurs (migration `0014`), fausse par
défaut. L'état de la redirection (ouverte, raison de l'échec, adresse) vit
en mémoire, comme l'état des processus.

### Pare-feu Windows

- Le bouton lance, avec la confirmation administrateur de Windows
  (`ShellExecute` avec `runas`), la commande `netsh` déjà montrée par
  l'aide :
  `add rule name="MineControl - <nom>" … localport=<port> profile=private`.
- Ses arguments sont fixes : le port est un entier, et le nom est nettoyé
  comme aujourd'hui.
- Cette confirmation n'apparaît que sur le PC. Depuis le téléphone, le
  bouton n'est pas proposé.

### Interface

Sur la page du serveur, une carte « Jouer avec des amis » contient :

- l'option « Ouvert aux amis » ;
- l'état :
  - « Fermé » ;
  - « Ouverture… » ;
  - « Ouvert », avec l'adresse et « Copier » ;
  - « Impossible », avec la raison et quoi faire ;
- la suggestion d'activer la whitelist si elle est désactivée ;
- le bouton du pare-feu.

## Laissé au constructeur

- Les textes exacts de l'aide pour activer l'UPnP. Ils restent génériques,
  sans liste de box.
- Les délais exacts de découverte et des requêtes SOAP.
- Le choix de l'adresse locale de ce PC quand il en a plusieurs : celle par
  laquelle on joint la box.
