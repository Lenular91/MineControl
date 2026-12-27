# 0072 - Titres devant le pseudo : fondateur, admins et maître du jeu

- **Complète** : [ADR 0053](0053-mini-jeux.md), [ADR 0054](0054-panneau-soiree.md) et
  [ADR 0071](0071-groupes-et-liste-des-joueurs.md) (la liste des joueurs)

## Contexte

En jeu, rien ne distingue la personne qui tient le serveur des autres joueurs, ni sur le serveur de mini-jeux,
ni pendant un Fallen Kingdom. Une arrivée mise en scène et une statue ont été écartées : seul un titre est voulu.

## Décision

### Serveur de mini-jeux

- **Deux titres**, « ♛ FONDATEUR » pour une personne et « ✿ ADMIN » pour dix au plus, choisis dans la carte
  **Titres** de l'onglet Soirée. Ils sont gardés dans la base (migration `0029`) et redits au jeu à chaque
  démarrage.
- **Un titre ne donne aucun droit**, et MineControl ne le déduit pas des droits d'opérateur : ceux-ci se prêtent
  le temps d'un test, un titre non. Depuis l'[ADR 0073](0073-menu-du-fondateur.md), celui du fondateur ouvre un menu.
- **Un titre est le préfixe d'une équipe du jeu.** Minecraft l'affiche alors au-dessus de la tête et dans la
  liste des joueurs, triée par nom d'équipe : les titres viennent en premier, sans plugin.
- **La couronne est un dessin** du pack de textures, avec une fleur de cerisier. C'est la même lettre « ♛ », dans une
  police à nous : la console l'écrit comme avant, et MineControl la lit toujours. Un Fallen Kingdom, sans pack, garde la
  couronne du jeu.
- **Paper laisse les équipes hors du chat** par défaut. MineControl change une seule ligne de
  `config/paper-world-defaults.yml` (`use-vanilla-world-scoreboard-name-coloring`), à la création et à la mise à
  jour. Les autres réglages de ce fichier sont gardés. En partie, le chat prend aussi la couleur de l'équipe.
- **Le titre s'efface là où il gênerait.** Il reste au hub, chez les spectateurs, et dans TNT Run, Spleef,
  Dé à coudre, Jump et Dropper. Ces trois derniers mettent leurs joueurs dans une équipe où personne ne se pousse :
  chaque titre y a sa variante. Ailleurs, il dénoncerait un joueur caché ou prendrait la place des équipes du jeu.

### Fallen Kingdom

- **« ♛ MAÎTRE DU JEU »** suit le pseudo déjà choisi dans **Équipes**, sans réglage de plus.
- **Seulement hors d'une équipe** : un maître du jeu qui joue porte les couleurs de la sienne.
- **Avant Minecraft 1.13**, aucune commande n'écrit un préfixe. L'équipe est ajoutée à `scoreboard.dat` juste avant
  le lancement, quand personne d'autre n'utilise ce fichier. Un préfixe y compte 16 caractères au plus : le titre
  devient « ♛ MAÎTRE ».
- FallenKingdom ne partage le tableau des scores du jeu que s'il l'a trouvé sans équipe à son premier démarrage.
  En 1.8.8, MineControl attend donc que `save.yml` le confirme.

### Lecture de la console

Le serveur écrit les titres dans sa console (« ♛ FONDATEUR Ana joined the game »). Ils sont retirés en un seul endroit,
avant tous les lecteurs de MineControl (joueurs, manches, morts, positions). La console montrée à l'utilisateur
garde le texte d'origine.

## Conséquences

- Les serveurs de mini-jeux existants reçoivent les titres avec « Mettre à jour », sans téléchargement ni
  nouveau pack de textures.
- Pendant un Fallen Kingdom, le chat ne montre pas le titre : MineControl ne touche pas à ce réglage de Paper
  sur un serveur dont le plugin met déjà en forme le chat des équipes.
- Un maître du jeu retiré de son équipe avec une commande en jeu retrouve son titre à sa prochaine
  connexion, ou avec **Préparer**.
- En 1.8.8, le tout premier démarrage d'un serveur se fait sans titre.
