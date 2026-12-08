# Accès à distance par réseau privé (phase 24) — conception

- **Date** : 2026-12-08
- **Suite de** : [ADR 0029](../../adr/0029-installation-windows.md),
  [ADR 0030](../../adr/0030-fenetre-application.md)

## Intention

Utiliser MineControl quand on n'est pas devant son PC : depuis son
téléphone, une tablette ou un autre PC. Par exemple, démarrer un serveur pour
des amis en étant dehors. Le PC reste allumé avec MineControl lancé.

Chaque installation est indépendante. Un ami qui installe MineControl
configure son propre accès, avec son propre compte Tailscale et son propre
mot de passe, pour ses propres serveurs. La mise en place doit donc être
simple pour quelqu'un qui n'est pas développeur.

## Objectifs

- Une page « Accès à distance » qui guide pas à pas :
  1. choisir un mot de passe ;
  2. installer Tailscale (lien officiel) ;
  3. se connecter à Tailscale ;
  4. activer l'accès d'un bouton ;
  5. lire l'adresse à ouvrir sur l'autre appareil, avec un bouton pour la
     copier.
- Un bouton pour couper l'accès, et un pour changer le mot de passe.
- À distance : une page de connexion par mot de passe, puis toute
  l'interface, console en direct comprise.
- Sur le PC lui-même, rien ne change : aucun mot de passe.

## Non-objectifs

- Plusieurs utilisateurs, comptes ou droits différents : un seul
  utilisateur, le propriétaire du PC.
- Accès depuis Internet public sans réseau privé : jamais de Tailscale
  Funnel, de redirection de port ou d'écoute sur `0.0.0.0`.
- Allumer le PC à distance.
- Une application mobile : le navigateur du téléphone suffit.

## Anti-objectifs

- Une ouverture au réseau sans mot de passe, même un instant.
- Un mot de passe stocké en clair ou devinable par essais répétés.
- Un accès qui reste ouvert après l'avoir coupé dans MineControl.
- Une commande système construite à partir de ce que la page envoie.

## Approches

- **A. Page guidée, Tailscale Serve lancé par MineControl** (choisie par
  l'utilisateur). Tailscale reçoit les connexions des appareils du réseau
  privé, en HTTPS avec un certificat valide, et les transmet à
  `http://127.0.0.1:<port>`. MineControl reste lié à `127.0.0.1`.
  MineControl lance lui-même les commandes `tailscale`, toujours fixes.
- **B. Même protection, Tailscale réglé à la main** à partir du README.
  Plus rapide à faire, mais difficile pour un ami non développeur.
- **Écartée : écoute sur l'adresse Tailscale.** Elle casse la règle « liée à
  `127.0.0.1` ». Elle est aussi sans HTTPS, ce qui bloque le presse-papiers
  et les cookies sécurisés.

## Conception

### Comment MineControl reconnaît une requête à distance

Avec Tailscale Serve, toutes les requêtes arrivent de `127.0.0.1`. C'est
l'en-tête `Host` qui les distingue :

- **Locale** : `Host` de bouclage (`127.0.0.1`, `localhost`, `::1`), comme
  aujourd'hui.
- **À distance** : `Host` égal au nom Tailscale du PC
  (`<machine>.<tailnet>.ts.net`). Ce nom est enregistré quand on active
  l'accès, et seulement tant que l'accès est activé.
- **Tout autre `Host`** : refusé comme aujourd'hui (400). Accès coupé → le
  nom Tailscale est refusé aussi, même si Tailscale transmet encore.

`LocalOnlyMiddleware` accepte en plus l'origine `https://<nom Tailscale>`
pour ces requêtes.

### Mot de passe et session

- Le mot de passe fait au moins 10 caractères. Il est stocké haché avec
  `hashlib.scrypt` et un sel aléatoire, sans nouvelle dépendance.
- La connexion réussie crée une session : un jeton aléatoire, gardé haché
  côté serveur. Le cookie est `HttpOnly`, `Secure` et `SameSite=Strict`,
  valable 30 jours, avec une option « rester connecté ».
- Toute requête à distance sans session valide reçoit 401, sauf la page de
  connexion et ses fichiers. La console WebSocket est fermée sans session.
- Les essais ratés sont limités : 5 erreurs donnent 1 minute d'attente, puis
  l'attente double, jusqu'à 1 heure. Chaque essai raté entre dans le journal
  des événements de MineControl.
- Changer le mot de passe ou couper l'accès ferme toutes les sessions.
- Mot de passe oublié : on le redéfinit depuis le PC, où il n'est pas
  demandé.
- Activer l'accès est impossible sans mot de passe défini.
- Les réglages de l'accès à distance (mot de passe, activation) ne sont
  modifiables que depuis le PC. À distance, la page les montre en lecture
  seule, avec « Se déconnecter ».

### Tailscale, piloté par MineControl

- Un service dédié (`services/tailscale.py`) trouve `tailscale.exe` (dans le
  `PATH`, puis `Program Files\Tailscale`). Il lance des commandes fixes, en
  liste et sans shell, avec une limite de temps :
  - `tailscale status --json` → installé ou non, connecté ou non, nom DNS
    du PC (`Self.DNSName`) ;
  - `tailscale serve --bg --https=443 http://127.0.0.1:<port>` → active ;
  - `tailscale serve --https=443 off` → coupe ;
  - `tailscale serve status --json` → état réel.
- Le seul paramètre est le port de MineControl, un entier validé. Rien ne
  vient de la page.
- HTTPS pas encore autorisé sur le réseau Tailscale : Tailscale renvoie un
  lien d'autorisation. MineControl l'affiche (« Autoriser HTTPS sur votre
  réseau Tailscale »), puis on réessaie.
- La page lit l'état réel à chaque affichage. Si Tailscale a été coupé à
  côté, elle le dit.

### Données

Une nouvelle table de réglages (migration `0013`) : hachage du mot de passe,
accès activé, nom Tailscale, sessions et compteur d'essais. Rien n'est écrit
en dehors du dossier de données de MineControl.

### Interface

- Une nouvelle page « Accès à distance » dans la navigation, avec les étapes
  ci-dessus et des états vides, de chargement et d'erreur.
- Une page de connexion, utilisable sur un téléphone de 375 px.
- Sur un téléphone, l'interface existante est déjà adaptée (ADR 0022).
  L'essai réel sur téléphone dira ce qui reste à corriger.

## Sécurité, résumé

- Toujours lié à `127.0.0.1`. Seul Tailscale, sur le réseau privé de
  l'utilisateur, fait le lien.
- Désactivé par défaut. Mot de passe obligatoire à distance ; HTTPS fourni
  par Tailscale.
- Commandes fixes, sans entrée venant de la page.
- Cette phase modifie la règle « jamais exposé » du CLAUDE.md : un ADR 0031
  l'écrit, et le CLAUDE.md est mis à jour pour dire ce qui est permis.

## Laissé au constructeur

- Les messages exacts des étapes et des erreurs, en français.
- Le stockage exact de la session (table ou colonne), dans le respect de ce
  qui précède.
- La façon de distinguer les erreurs de `tailscale` (non connecté, HTTPS
  non autorisé, service arrêté) à partir de ses sorties.
