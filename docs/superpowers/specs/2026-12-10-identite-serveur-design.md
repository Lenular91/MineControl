# Identité du serveur : icône et message d'accueil (phase 33)

## Intention

Dans la liste Multijoueur de Minecraft, les serveurs de l'utilisateur ont
l'icône par défaut et un message d'accueil (MOTD) en texte brut. Il veut que
ses serveurs aient la même allure que les serveurs populaires (Hypixel) :
une icône à eux et un message en couleurs sur deux lignes, réglables à la
création et ensuite. C'est la première de trois phases visuelles
(identité du serveur, puis personnalisation de l'app, puis améliorations
visuelles proposées).

## Objectifs

- Choisir une **icône** à la création ou plus tard : image recadrée en carré
  dans l'app, convertie en PNG 64 × 64, écrite en `server-icon.png` dans le
  dossier du serveur, et montrée aussi dans MineControl à la place du logo
  du logiciel.
- Écrire un **MOTD sur deux lignes** avec les 16 couleurs et les styles de
  Minecraft (gras, italique, souligné, barré, texte brouillé), un bouton
  « Centrer », et un **aperçu en direct** d'une ligne de la liste
  Multijoueur (icône, nom, MOTD, « 0/20 »).

## Non-objectifs

- Couleurs libres et dégradés (`#ff00aa`) : demandent un plugin, Paper
  seulement.
- Texte au survol, nombre de joueurs ou version affichés à la place des vrais.
- Personnalisation de l'app (couleur d'accent, couleur par serveur) : phase
  suivante.

## Anti-objectifs

- Afficher un faux nombre de joueurs.
- Imposer un plugin.
- Utiliser le logo Minecraft/Mojang, le bloc d'herbe ou la police de
  Minecraft (l'aperçu imite la disposition, pas les ressources du jeu).
- Accepter un fichier image sans le refaire : tout fichier reçu est décodé
  et réencodé par MineControl.

## Approches

### Image
- **A. Recadrage dans l'app, conversion par MineControl** (choisie) :
  l'utilisateur choisit le carré gardé ; le backend refait toujours un PNG
  64 × 64 avec Pillow (déjà une dépendance), refuse les fichiers piégés ou
  énormes, retire les métadonnées.
- B. Conversion sans recadrage : écartée, un logo décentré serait mal coupé.

### Éditeur de MOTD
- **A. Champ de texte avec codes `&` et aperçu en direct** (choisie) :
  boutons qui insèrent `&c`, `&l`…, codes connus des joueurs et des sites de
  MOTD, copier-coller possible.
- B. Éditeur « traitement de texte » : écarté, fragile (curseur,
  copier-coller) pour deux petites lignes.

## Décisions

### Icône
- Fichier : `<dossier du serveur>/server-icon.png`, la source de vérité.
  Une icône posée à la main (gestionnaire de fichiers) est donc reconnue.
- `ServerResponse` gagne `icon_version: int | None` : date de modification
  du fichier (ns), `null` sans icône ; sert à recharger l'image dans le
  navigateur. Pas de migration.
- Routes :
  - `GET /servers/{id}/icon` : le PNG (404 `icon_not_found`).
  - `PUT /servers/{id}/icon` : corps brut (comme les envois de fichiers
    existants), 5 Mo au plus ; formats que Pillow décode (PNG, JPEG, WebP,
    GIF, première image) ; limite de pixels de décodage ; image non carrée
    recadrée au centre par sécurité ; mise à 64 × 64 (agrandissement « au
    plus proche » sous 64 px pour garder le pixel art, sinon lissage) ;
    PNG RGBA sans métadonnées ; écriture atomique. 422 `invalid_icon` si
    illisible, 413 `icon_too_large`.
  - `DELETE /servers/{id}/icon` : 204 ; sans confirmation (rien de perdu
    qu'on ne puisse renvoyer).
- Serveur en marche : accepté ; Minecraft ne lit l'icône qu'au démarrage,
  l'interface dit « visible au prochain démarrage ».
- Interface : recadreur carré (glisser, zoom) sur l'image choisie, aperçu
  64 × 64 ; dans l'assistant (étape Réglages) et dans l'onglet Réglages.
  Dans l'assistant, l'icône est envoyée juste après la création du serveur ;
  un échec est affiché sans annuler la création.
- `ServerLogo` affiche l'icône quand elle existe, sinon le logo du logiciel
  (ADR 0036 inchangée pour ce cas) ; halo violet en marche conservé.
- L'export d'un serveur (ADR 0035) emporte le fichier avec le reste du
  dossier.

### MOTD
- Stocké tel que Minecraft le lit : codes `§`, deux lignes au plus séparées
  par un retour à la ligne (`\n` dans `server.properties`, déjà échappé par
  l'écriture existante).
- Validation backend : au plus 2 lignes ; longueur portée de 150 à 256
  caractères (les codes comptent) ; seul caractère de contrôle accepté :
  un `\n`.
- Éditeur : l'utilisateur écrit avec `&` ; `&` suivi d'un code valide
  (`0-9 a-f k-o r`) devient `§` à l'enregistrement, `§` redevient `&` à
  l'affichage. Deux lignes de saisie.
- Boutons : 16 couleurs (noms français au survol), gras, italique, souligné,
  barré, brouillé, réinitialiser ; ils insèrent le code au curseur.
- « Centrer » : ajoute devant chaque ligne les espaces qui la centrent, à
  partir des largeurs de caractères de la police par défaut de Minecraft
  (6 px la plupart, plus étroits pour `i l ! . , :` etc., +1 px en gras)
  et d'une largeur de zone de **270 px** (à vérifier en jeu).
- Aperçu : fond sombre, icône (ou icône par défaut neutre de MineControl),
  nom du serveur, « 0/20 » (le maximum réglé), les deux lignes avec les
  vraies couleurs de Minecraft ; police à chasse fixe du système ; `&k`
  animé, sauf si l'utilisateur réduit les animations ; avertissement si une
  ligne dépasse la largeur (« sera coupée dans Minecraft »).
- Changer le MOTD reste un réglage de serveur arrêté, comme aujourd'hui.
- Utilisé partout où le MOTD se saisit : assistant, création depuis un
  modpack, onglet Réglages.

## Contraintes

- Fichiers limités au dossier du serveur ; aucun chemin venant du frontend.
- Textes en français, contrastes vérifiés (`check:contrast`).
- ADR 0040, ROADMAP phase 33, README.

## Laissé au constructeur

- Découpage des composants (recadreur, éditeur, aperçu) et de leurs fichiers.
- Table exacte des largeurs de caractères (police par défaut, ASCII et
  lettres accentuées courantes).
- Icône neutre par défaut de l'aperçu.

## Essai réel

Serveur de test isolé, icône et MOTD posés, puis lecture du statut par le
protocole de ping de Minecraft (`favicon` et `description`) pour vérifier ce
que voit un client. L'utilisateur vérifie le rendu dans son jeu (centrage,
270 px).
