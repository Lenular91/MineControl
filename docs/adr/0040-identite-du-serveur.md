# 0040 – Identité du serveur : icône et message d'accueil

- **Statut** : acceptée, implémentée (phase 33) — 2026-12-10
- **Précise** : [ADR 0036](0036-logos.md) (une icône choisie remplace le
  logo du logiciel)
- **Conception** : [identité du serveur](../superpowers/specs/2026-12-10-identite-serveur-design.md)

## Contexte

Dans la liste Multijoueur de Minecraft, les serveurs de l'utilisateur
avaient l'icône par défaut et un message d'accueil (MOTD) en texte brut.
Il veut l'allure des serveurs populaires : une icône à eux et un message en
couleurs sur deux lignes, réglables à la création et ensuite.

## Approches considérées

- **Image — A. recadrage dans l'app, conversion par MineControl** (choisie) :
  l'utilisateur choisit le carré gardé, le backend refait toujours le PNG.
  B, conversion sans recadrage : écartée, un logo décentré serait mal coupé.
- **MOTD — A. codes `&`, barre de boutons et aperçu en direct** (choisie) :
  codes connus des joueurs, copier-coller possible. B, éditeur « traitement
  de texte » : écarté, fragile pour deux petites lignes.

## Décision

### Icône

- `<dossier du serveur>/server-icon.png` est la source de vérité : une icône
  posée à la main est reconnue, l'export (ADR 0035) l'emporte.
- `ServerResponse.icon_version` : date de modification du fichier (ns), ou
  `null` ; elle recharge l'image dans le navigateur. Pas de migration.
- `GET /servers/{id}/icon` (404 `icon_not_found`), `PUT` (corps brut, 5 Mo
  au plus, 422 `icon_too_large` au-delà), `DELETE` (204, sans confirmation :
  rien qu'on ne puisse renvoyer).
- Tout fichier reçu est décodé puis réencodé par Pillow : limite de
  40 millions de pixels et bombes de décompression refusées
  (`invalid_icon`), première image d'un GIF, recadrage au centre si l'image
  n'est pas carrée, 64 × 64 (« au plus proche » sous 64 px pour garder le
  pixel art, sinon lissage), PNG RGBA sans métadonnées, écriture atomique.
- Dans l'interface : recadreur carré (glisser, zoom) qui envoie un PNG de
  256 px, dans l'assistant (étape Réglages, envoyée juste après la création,
  un échec n'annule rien) et dans la carte « Icône du serveur » de l'onglet
  Réglages. Minecraft ne lit l'icône qu'au démarrage : un serveur en marche
  l'affiche au prochain.
- `ServerLogo` montre l'icône quand elle existe, sinon le logo du logiciel ;
  halo violet en marche conservé.

### MOTD

- Stocké tel que Minecraft le lit : codes `§`, deux lignes au plus séparées
  par `\n`, 256 caractères codes compris (migration `0019`, `VARCHAR(256)` ;
  retour en arrière refusé si un MOTD dépasse 150). Espaces de début gardés
  (centrage), fins de ligne retirées, aucun autre caractère de contrôle
  (`invalid_motd`).
- L'utilisateur écrit avec `&` : `&` suivi d'un code connu (`0-9 a-f k-o r`)
  devient `§` à l'enregistrement, et l'inverse à l'affichage.
- Barre : 16 couleurs (noms français), gras, italique, souligné, barré,
  brouillé, réinitialiser ; « Centrer » ajoute des espaces d'après les
  largeurs de la police par défaut de Minecraft et une zone de 270 px.
- Aperçu d'une ligne de la liste Multijoueur (icône, nom, `0/<max>`, deux
  lignes en couleurs, `&k` animé sauf animations réduites) et avertissement
  quand une ligne sera coupée. Ni police ni ressources du jeu.
- Couleurs libres et dégradés écartés : ils demandent un plugin (Paper). Pas
  de faux nombre de joueurs.

## Conséquences

- Essai réel (serveur isolé, Vanilla 26.3) : le ping du protocole Minecraft
  renvoie l'icône en `data:image/png;base64` de 64 × 64 et le MOTD en deux
  lignes avec ses couleurs.
- La largeur de 270 px et les largeurs de caractères sont une estimation :
  le centrage peut différer d'un pixel ou deux en jeu.
