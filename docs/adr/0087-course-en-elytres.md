# 0087 - Course en élytres

- **Complète** : [ADR 0053](0053-mini-jeux.md), [ADR 0070](0070-cartes-en-structures.md), [ADR 0080](0080-course-de-bateaux.md)

## Contexte

- Les courses du serveur se jouaient à pied, en chute ou en bateau. Il manquait le vol, avec de grands paysages.
- Le vol est difficile à régler à la main : un anneau trop haut est impossible à atteindre, et on ne le voit pas sur un dessin.
- Un datapack ne peut pas donner une vitesse à un joueur, sauf avec l'effet d'un enchantement.

## Décision

- **Deux cartes très différentes**, chacune sur un disque d'environ 470 blocs. La Vallée, au soleil couchant : un mont enneigé, une gorge, des
  cerisiers, un grand Bouddha et un village sur l'eau. La Mer du dragon, dans l'orage : une vague géante, un masque d'oni à traverser,
  une flotte fantôme, un dragon et un volcan que l'on remonte de l'intérieur.
- **Deux tours, d'anneau en anneau.** Un anneau doré propulse là où l'on regarde, un anneau bleu fait remonter. Dans le puits de la fin du
  tour, le joueur est recentré puis lancé vers le haut, et tourné vers la sortie en arrivant.
- **On ne perd que du temps.** Anneau manqué, joueur posé ou tombé à l'eau : il revient au dernier anneau, avec une poussée assez forte pour
  repartir. S'accroupir fait la même chose, et retient au départ de l'anneau tant que l'on reste accroupi.
- **Les poussées viennent d'un enchantement des ailes**, qui lit un score. La force ajoutée est la même quel que soit l'angle du regard.
- **La construction du paquet vole la course.** Un planeur simulé suit les formules du jeu : il fait les deux tours, puis repart de
  chaque anneau comme un joueur qui l'a manqué. Un mur sur la route ou un anneau hors d'atteinte arrête la construction.
- **Les règles communes sont celles de la course de bateaux** : tours, places, minute de grâce et records. Une course dure au plus dix minutes.
- **Les blocs que personne ne voit ne sont pas posés** : l'intérieur des montagnes est vide.

## Conséquences

- Le paquet de mini-jeux passe d'environ 11 à 14 Mo. Le pack de textures des joueurs ne grossit presque pas.
- La mise à jour d'un serveur dure plus longtemps, une seule fois : environ une minute et demie pour poser les cartes, avec quelques secondes
  de blocage. Personne ne peut jouer pendant ce temps.
- La course prend une place du Parcours au hub. Neuf places restent libres.
