# 0031 – Accès à distance par réseau privé

- **Statut** : acceptée, implémentée (phase 24) — 2026-12-08
- **Précise** : [ADR 0005](0005-protection-api-locale.md) (protection de
  l'API locale)
- **Conception** : [accès à distance](../superpowers/specs/2026-12-08-acces-a-distance-design.md)

## Contexte

L'utilisateur veut se servir de MineControl quand il n'est pas devant son
PC : depuis son téléphone, une tablette ou un autre PC, par exemple pour
démarrer un serveur pour des amis. Le PC reste allumé avec MineControl
lancé.

Chaque installation est indépendante : un ami qui installe MineControl
configure son propre accès. La mise en place doit donc être simple pour
quelqu'un qui n'est pas développeur.

Jusqu'ici, la règle était : lié à `127.0.0.1`, jamais exposé.

## Approches considérées

- **A. Page guidée, Tailscale Serve lancé par MineControl** (choisie).
  Tailscale reçoit les connexions des appareils du réseau privé de
  l'utilisateur, en HTTPS avec un certificat valide, et les transmet à
  `http://127.0.0.1:<port>`. MineControl reste lié à `127.0.0.1`.
- **B. Même protection, Tailscale réglé à la main** à partir du README :
  trop difficile pour un ami non développeur.
- **Écoute sur l'adresse Tailscale** (écartée) : elle casse la règle de
  `127.0.0.1`, et elle est sans HTTPS, ce qui bloque le presse-papiers et
  les cookies sécurisés.
- **Tailscale Funnel, redirection de port** (écartés) : ils ouvriraient
  MineControl à tout Internet.

## Décision

### Local ou à distance

Avec Tailscale Serve, toutes les requêtes arrivent de `127.0.0.1`. C'est
l'en-tête `Host` qui les distingue (`api/security.py`) :

- `Host` de bouclage : local, comme avant, sans mot de passe ;
- `Host` égal au nom Tailscale du PC (`<machine>.<tailnet>.ts.net`),
  enregistré à l'activation et accepté **seulement tant que l'accès est
  activé** : requête à distance, avec l'origine `https://<nom>` seulement ;
- tout autre `Host` : 400, comme avant. Une fois l'accès coupé, le nom
  Tailscale est refusé, même si Tailscale transmet encore.

### Mot de passe et sessions (`services/remote_auth.py`)

- Le mot de passe fait au moins 10 caractères. Il est stocké en
  `scrypt` (n=2¹⁴, r=8, p=1, sel de 16 octets) et comparé en temps
  constant.
- Une connexion réussie ouvre une session : un jeton aléatoire de 32
  octets, dont seul le SHA-256 est gardé. Le cookie `minecontrol_session`
  est `HttpOnly`, `Secure` et `SameSite=Strict`. Il dure 30 jours avec
  « Rester connecté », sinon jusqu'à la fermeture du navigateur (8 h au
  plus côté serveur).
- Les essais ratés sont limités :
  - 5 essais libres, puis une attente de 1 min qui double à chaque échec,
    jusqu'à 1 h ;
  - pendant l'attente, même le bon mot de passe est refusé (429) ;
  - chaque échec est noté au journal (`remote.login_failed`).
- Changer le mot de passe ou couper l'accès ferme toutes les sessions.
- Mot de passe oublié : on le redéfinit depuis le PC, où il n'est pas
  demandé.
- Données : migration `0013`, tables `remote_access` (une ligne) et
  `remote_sessions`.

### Contrôle des requêtes (`api/remote_auth.py`)

`RemoteSessionMiddleware` exige une session valide pour toute requête à
distance vers `/api` ou `/ws`. La console WebSocket est fermée avant
l'acceptation. Restent ouverts sans session :

- `GET /api/v1/remote/session` et `POST /api/v1/remote/login` ;
- les fichiers de l'interface, pour que la page de connexion se charge.

### Réglages depuis le PC seulement

Le mot de passe, l'activation et la coupure renvoient 403
(`remote_local_only`) à distance. Une session volée ne peut donc ni changer
le mot de passe ni enfermer le propriétaire dehors.

### Tailscale (`services/tailscale.py`)

MineControl trouve `tailscale.exe` (dans le `PATH`, puis dans
`Program Files\Tailscale`). Il lance des commandes fixes, en liste, sans
shell et avec 20 s au plus chacune :

- `status --json` (installé, lancé, connecté, nom DNS) ;
- `serve status --json` (transmission réelle vers ce MineControl) ;
- `serve --bg --https=443 http://127.0.0.1:<port>` ;
- `serve --https=443 off`.

Le seul paramètre est le port de MineControl, un entier. Si HTTPS n'est
pas encore autorisé sur le réseau Tailscale, la commande attend en
affichant un lien : MineControl l'arrête au bout du délai et montre ce
lien (« Autoriser HTTPS sur votre réseau Tailscale »).

### Interface

- La page « Accès à distance » guide en 5 étapes :
  1. mot de passe ;
  2. installation de Tailscale ;
  3. connexion à Tailscale ;
  4. activation ;
  5. adresse à ouvrir, avec « Copier » et « Couper l'accès » (confirmé).
- À distance, la page est en lecture seule, avec « Se déconnecter ».
- La page de connexion tient sur un téléphone de 375 px.
- Une session qui expire ramène à la page de connexion.

## Vérification

- Tests unitaires et d'API : mot de passe, attente, sessions, `Host` et
  `Origin`, WebSocket, réglages locaux seulement, Tailscale simulé.
- Tests Playwright : étapes guidées, lien d'autorisation HTTPS, connexion,
  attente, lecture seule à distance, téléphone de 375 px.
- Essai réel sur le backend lancé, avec le nom Tailscale simulé (Tailscale
  n'était pas installé sur la machine de développement) :
  - 401 sans session, 200 pour les fichiers de l'interface ;
  - 401 pour un mauvais mot de passe, avec l'événement au journal ;
  - 204 et cookie `HttpOnly; Secure; SameSite=strict` pour le bon ;
  - 200 avec la session, 403 pour les réglages à distance ;
  - 200 en local sans session, 400 pour un autre `Host` ;
  - 400 après la coupure.
- À faire par l'utilisateur avec son compte Tailscale : activation réelle,
  puis ouverture depuis le téléphone.

## Conséquences

- La règle de sécurité du CLAUDE.md est précisée : jamais d'exposition
  publique. L'accès à distance n'est permis que par Tailscale Serve vers
  `127.0.0.1`, avec mot de passe, et désactivé par défaut.
- Un seul utilisateur : pas de comptes ni de droits différents.
