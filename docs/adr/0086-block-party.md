# 0086 - Block Party

- **Complète** : [ADR 0053](0053-mini-jeux.md), [ADR 0070](0070-cartes-en-structures.md)

## Contexte

- La catégorie Élimination avait trois jeux, tous sur un sol qui s'use. Il manquait un jeu de réflexes, simple à comprendre et drôle à
  deux comme à vingt.
- Une manche ne doit jamais être perdue d'avance : la couleur demandée peut être loin, et le temps devient court.

## Décision

- **Une piste de 36 blocs sur 36** au milieu d'un festival d'été. Autour, une galerie avec des stands d'où les éliminés regardent la fin.
- **Trois temps par manche** : on danse, une couleur est appelée, puis le reste du sol disparaît pendant deux secondes.
- **35 dessins, de dix couleurs chacun.** Chacun est une petite structure, posée d'un coup. Leur difficulté est mesurée : c'est la
  distance entre l'endroit le plus mal placé et la couleur la plus proche.
- **Le temps décide des dessins possibles.** Une manche ne tire que parmi ceux où tout joueur peut arriver en courant, avec un temps de
  réaction. La construction du paquet s'arrête s'il en reste moins de quatre pour une étape.
- **Trois pièges à partir de la cinquième manche**, un peu moins d'une fois sur deux : un mot écrit dans une autre couleur, une couleur
  à éviter au lieu de la rejoindre, ou une manche plus rapide avec un effet de vitesse.
- **Ceux qui tombent ensemble partagent leur place.** Si plus personne n'est debout, les derniers rejouent la manche, deux fois au plus, puis
  ils sont ex æquo.
- **Une musique propre au jeu**, écrite pour lui et jouée avec les sons de Minecraft. Elle accélère à la huitième manche, et n'ajoute rien au
  pack de textures.
- **Seul, c'est un entraînement** : il garde le meilleur nombre de manches, sans point pour la soirée. L'arrivée d'un ami lance une vraie partie.

## Conséquences

- La carte passe à la version 28 : la mise à jour d'un serveur dessine la nouvelle arène. Les autres jeux ne changent pas.
- Block Party prend la dernière place de l'Élimination au hub. Dix places restent libres.
- Une arène de plus coûte très peu de mémoire : son dessin est lu une fois, puis oublié ([ADR 0070](0070-cartes-en-structures.md)).
- Le montage du paquet prépare les dessins sur plusieurs cœurs : il dure environ une minute au lieu de deux.
