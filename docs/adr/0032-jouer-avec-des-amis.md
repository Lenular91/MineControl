# 0032 – Jouer avec des amis par UPnP

- **Statut** : acceptée, implémentée (phase 25) — 2026-12-08
- **Précise** : [ADR 0005](0005-protection-api-locale.md) (rien d'autre que
  le port Minecraft n'est ouvert) et
  [ADR 0017](0017-gestion-des-joueurs.md) (whitelist par pseudo)
- **Conception** : [jouer avec des amis](../superpowers/specs/2026-12-08-jouer-avec-des-amis-design.md)

## Contexte

L'utilisateur veut inviter des amis sur un serveur sans aller dans les
réglages de sa box : il démarre le serveur, MineControl donne l'adresse à
envoyer, et les amis la collent dans Minecraft sans rien installer.

Il a écarté un tunnel extérieur (playit.gg : on ne le maîtrise pas, il faut
un compte) et Tailscale pour les amis (trop contraignant pour eux).

## Approches considérées

- **UPnP piloté par MineControl** (choisie) : connexion directe, sans compte
  ni service extérieur. Ne marche que si la box accepte l'UPnP et a une
  adresse publique ; sinon l'utilisateur est guidé.
- **Tunnel playit.gg** : écarté.
- **Tailscale pour les amis** : écarté.

## Décision

### Option par serveur

- Colonne `open_to_friends` (migration `0014`), désactivée par défaut.
- Tant qu'un serveur avec l'option tourne, son port est ouvert sur la box ;
  il est fermé à son arrêt, quand l'option est décochée, et quand MineControl
  s'arrête (avant l'arrêt des serveurs).
- L'ouverture se fait dans un fil, une opération à la fois par serveur : elle
  ne bloque ni ne fait échouer le démarrage. Un échec est seulement affiché.
- L'état (fermé, ouverture, ouvert, impossible) vit en mémoire
  (`services/friends.py`).

### Client UPnP (`services/upnp.py`)

- Sans nouvelle dépendance : SSDP, puis SOAP par `httpx2` (client propre, sans
  proxy ni redirection).
- La recherche SSDP est envoyée depuis **chaque carte du réseau local** :
  Windows enverrait sinon la multidiffusion par une seule carte, souvent celle
  d'un VPN (Tailscale, Radmin), et la box ne répondrait jamais. Essai réel :
  c'était le cas sur le PC de développement.
- La description et le contrôle de la box ne sont acceptés que sur une adresse
  privée du réseau local ; le XML est limité à 64 Kio, sans `DOCTYPE`.
- Redirection TCP vers ce PC, décrite `MineControl <8 premiers caractères de
  l'id>`. Port externe : celui du serveur, sinon jusqu'aux 20 suivants s'ils
  sont pris par un autre appareil. Plusieurs serveurs, sur ce PC ou d'autres
  de la maison, ont chacun leur port.
- Des ports libres refusés l'un après l'autre (erreur 718 sans redirection
  visible) donnent `upnp_port_refused` : c'est ce que fait une Freebox avec
  une IPv4 partagée, qui n'autorise qu'une plage de ports par ligne (essai
  réel). L'aide propose de demander une « IP fullstack » à Free.
  Après le passage en IP fullstack, l'essai réel a ouvert, vu puis refermé
  le port 25599 sur la box.
- Bail d'une heure, renouvelé toutes les 30 minutes : si MineControl
  disparaît, la box ferme le port d'elle-même. Au lancement suivant, les
  redirections `MineControl …` **de ce PC** des serveurs arrêtés sont
  retirées. Un serveur resté lancé d'une session précédente est vérifié à
  chaque renouvellement.
- Adresse publique : celle de `GetExternalIPAddress`. Privée (10/8,
  172.16/12, 192.168/16) ou partagée (100.64/10, CGNAT) : « pas d'adresse
  publique ». Aucune requête vers un service extérieur.

### Pare-feu Windows (`services/firewall.py`)

- Bouton « Autoriser dans le pare-feu Windows » : `netsh` avec la
  confirmation administrateur de Windows (`ShellExecuteExW` et `runas`).
  MineControl lui-même ne tourne jamais en administrateur.
- Arguments fixes : nom du serveur sans guillemets, port entier, réseaux
  privés seulement.
- Refusé à distance (403 `remote_local_only`) : la confirmation n'apparaît que
  sur le PC.

### API et interface

- `GET` et `PUT /api/v1/servers/{id}/friends`,
  `POST /api/v1/servers/{id}/friends/firewall`.
- Carte « Jouer avec des amis » sur la page du serveur : l'option, l'état,
  l'adresse avec « Copier » (sans `:25565`), l'aide selon l'erreur, la
  suggestion de liste blanche, le bouton du pare-feu (caché à distance).

## Conséquences

- Seul le port Minecraft du serveur est ouvert, jamais MineControl.
- Sans UPnP ni adresse publique, les amis ne peuvent pas rejoindre
  directement : c'est expliqué, sans service extérieur.
- L'adresse IP de la box peut changer : la carte affiche toujours l'actuelle.
