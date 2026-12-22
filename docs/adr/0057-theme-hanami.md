# 0057 - Hanami, le thème et le logo de MineControl

## Contexte

Le hub des mini-jeux ([ADR 0053](0053-mini-jeux.md)) a donné un style à
MineControl : un jardin japonais de nuit, avec des cerisiers et des lanternes.
L'application gardait son gris anthracite, son violet
([ADR 0022](0022-design-system.md)) et un logo sans lien avec ce jardin
([ADR 0036](0036-logos.md)). L'utilisateur veut le même style partout, sans
perdre le choix du thème ([ADR 0044](0044-personnalisation.md)).

## Décision

Hanami est le thème par défaut. Crépuscule, Boréal, Obsidienne et les huit
couleurs d'accent restent dans **Paramètres > Apparence**.

### Couleurs

L'interface reste sombre : c'est un jardin la nuit, éclairé par ses lanternes.

- Le fond de la page est un ciel, indigo en haut et prune en bas.
- L'accent est le rose des cerisiers. Un bouton plein est rose clair avec un
  texte foncé : un rose foncé serait trop proche du rouge des actions
  dangereuses. Pour la même raison, le vermillon des torii reste dans les images.
- Un serveur en marche a la lueur chaude d'une lanterne. Sa pastille est verte
  dans tous les thèmes : c'est la couleur d'état de l'ADR 0022.
- Les deux courbes des graphiques, rose et pervenche, restent distinctes pour
  les trois formes de daltonisme. L'écart a été calculé.

### Lanternes

Dans la bannière du tableau de bord, chaque serveur a sa lanterne : allumée quand
il tourne, à demi quand il démarre ou s'arrête, éteinte sinon. La corde en porte
huit au plus, les allumées d'abord. Elle disparaît quand la bannière est étroite.
C'est un décor : la carte en dessous donne chaque état en toutes lettres.

Quelques pétales tombent à l'ouverture de la page, puis l'image redevient fixe.
Rien ne bouge si le système demande moins d'animations.

### Logo

Une lanterne en papier allumée, une fleur de cerisier imprimée dessus et le « M »
en pixels à l'encre, comme l'enseigne d'une boutique. Dans l'application, le
papier prend la couleur d'accent. Les icônes de l'onglet, de la fenêtre et de
l'installateur gardent les couleurs de Hanami. Le « M » suit une grille de
2 unités sur 32, pour rester net à 16, 32 et 48 pixels.

### Titres

Le nom MineControl est écrit en Kaisei Tokumin, ainsi que les titres des pages et
les noms des serveurs dans Hanami. Cette police libre (SIL OFL) est livrée avec
l'application et réduite aux lettres latines (20 Ko). Le reste garde les polices
de Windows.

### Choix déjà enregistrés

Changer un réglage les enregistre tous, même ceux que personne n'a touchés.
L'ancienne clé `minecontrol.appearance.v1` contient donc souvent Crépuscule,
l'ancien thème par défaut, sans que l'utilisateur l'ait choisi. Les préférences
passent sous `minecontrol.appearance.v2` : à la première ouverture, Crépuscule
devient Hanami. Les autres thèmes et tous les autres réglages sont repris.

Les identifiants des thèmes ne changent pas (`sakura` pour Hanami), car les
couvertures des serveurs les utilisent aussi.

## Options écartées

- **Un torii qui forme le « M »** : à la taille d'un onglet, la lettre ne se lit
  plus.
- **Une lanterne rouge** : le rouge est la couleur des erreurs.
- **Une fleur seule** : rien ne la relie à l'application, alors qu'une lanterne
  s'allume quand un serveur tourne.

## Conséquences

- Qui avait vraiment choisi Crépuscule doit le choisir de nouveau, une fois.
- `npm run check:contrast` vérifie aussi les textes posés sur le bas de la page.
- Changer le logo : modifier `MineControlLogo.tsx` et `src/assets/favicon.svg`
  ensemble (un test les compare), lancer `npm run icon:app`, puis `write_icon` de
  `installer/build_installer.py` pour `MineControl.ico`.
- L'icône de l'onglet est dans `src/assets/`, pas dans `public/` : son adresse
  contient l'empreinte du fichier et change avec lui. À adresse égale, Firefox
  garde l'ancienne icône tant qu'on n'appuie pas sur Ctrl+F5.
- Changer le thème par défaut : l'ordre des thèmes dans `preferences.ts`, les
  attributs de `index.html` et le fond de la fenêtre dans `app_window.py`.
