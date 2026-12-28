# 0074 - Hanako, un jeu d'horreur en équipe

- **Complète** : [ADR 0053](0053-mini-jeux.md) (les mini-jeux) et [ADR 0070](0070-cartes-en-structures.md) (les cartes)

## Contexte

Tous les jeux du hub opposent les joueurs. La demande : un jeu où tout le monde est dans la même équipe, et qui fasse
vraiment peur. Les autres contraintes ne changent pas : aucun mod à installer, un seul serveur Paper, et le style
japonais. « Hanako », le fantôme des toilettes d'une école, est une légende connue au Japon.

## Décision

- **Une école abandonnée sur trois niveaux**, avec une vieille aile fermée au début. La place des talismans et des piles
  est tirée au sort à chaque partie.
- **Le noir comme décor.** Les seules lumières sont des ampoules fatiguées et la lampe de chaque joueur : un bloc de
  lumière invisible posé là où elle vise. Chaque talisman rapporté éteint des ampoules et rend Hanako plus rapide.
- **Hanako est un mannequin, sans créature derrière.** Une créature du jeu ne sait ni ouvrir ces portes ni fouiller un casier, et
  garde des comportements qu'on ne peut pas retirer. Ses trajets viennent d'une table calculée à la fabrication :
  pour chaque salle, les sorties qui rapprochent d'une autre. Elle entend, voit, poursuit et abandonne.
- **Un choix laissé au joueur** : courir est bruyant, la lampe se voit, le casier ne protège que si elle ne vous a pas vu
  entrer.
- **Une seconde chance** : attrapé, on finit au cachot, qu'un ami peut ouvrir. La deuxième fois est la dernière.
- **La peur propre à chacun** : battements de cœur selon la distance, bruits et silhouettes qu'un seul joueur entend ou
  déclenche. Le visage plein écran est une image du pack de textures, sur un objet porté sur la tête.
- **Des poupées qui n'avancent que hors du regard** dans la vieille aile : on ne peut plus tout surveiller seul.
- **Pas de voix dans le jeu.** La voix de proximité (Simple Voice Chat) demande un mod à chaque joueur. Idée
  abandonnée, Discord suffit.

## Conséquences

- La fabrication s'arrête si une salle, un casier ou un passage de Hanako est bouché, ou si un talisman tombe dans un casier.
- Le pack de textures dépasse 120 Ko : la limite promise passe à 150 Ko.
- Mesuré avec huit robots : 4 ms par tick en moyenne, pour 50 disponibles.
- Une partie rapporte 3 points à chaque joueur sorti, aucun si personne ne sort.
- La peur ne se teste pas avec des robots : la vitesse de Hanako, la durée de la lampe et le nombre de talismans
  sont des constantes en tête de `hanako.py`, à régler après de vraies parties.
- Le jeu contient des cris et des images soudaines : sa description et le guide préviennent les joueurs.
- Hanako et Kamikakushi n'ont que 8 places (28 décembre 2026), alors que les autres jeux en ont 20 : à vingt, personne n'a
  peur. Qui arrive en trop regarde, et passe en premier quand la soirée renvoie tout le monde (`places.py`).
