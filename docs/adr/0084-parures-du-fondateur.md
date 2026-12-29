# 0084 - Les parures du fondateur

- **Complète** : [ADR 0072](0072-titres-des-joueurs.md) (les titres) et [ADR 0079](0079-profil-et-succes.md) (le profil et les récompenses)

## Contexte

Les récompenses du profil se débloquent avec des succès, et tout le monde peut les avoir. Le fondateur du serveur veut un titre, une
traînée et un effet de victoire que personne d'autre ne porte, bien plus beaux que les autres, et libres d'être mis ou non.

## Décision

- **Un titre, « Shogun de Hanami »** : des lettres d'or sous le pseudo, où passe une lumière.
- **Une traînée, « Ailes du phénix »** : de grandes ailes et une queue de feu, un modèle 3D de notre pack. Elles sont repliées au
  repos, s'ouvrent en marchant, et battent en courant ou en l'air. Au hub seulement, comme les autres traînées. Une première version en
  particules a été abandonnée : dans le vrai jeu, elles étaient ternes et trop petites.
- **Un effet de victoire, « Le couronnement »** : deux dragons, l'un d'or et l'autre rose cerisier, sortent du sol et s'enroulent autour du
  gagnant. Une couronne d'or descend entre eux et s'arrête au-dessus de sa tête, puis les dragons repartent dans le ciel, qui s'illumine. Les
  dragons et la couronne sont des modèles 3D, comme les ailes. Il dure moins de six secondes, le temps de la plus courte fin de partie.
- **Au choix** : chacune se met d'un clic et s'enlève d'un autre. Le titre porté avant revient.
- **Au fondateur seul** : sa page **Récompenses** a trois cases de plus. Les autres joueurs ne les voient pas, et le jeu refuse la
  commande à qui n'est pas fondateur. Si le titre de fondateur passe à quelqu'un d'autre, les trois s'enlèvent en une seconde.

## Conséquences

- Elles ne changent rien au jeu : des particules, des sons, et des modèles sans corps. La couronne et les dragons partent à la fin de l'effet, les ailes
  dès que leur propriétaire quitte le hub.
- Elles portent le numéro 99, loin de ceux des récompenses à venir.
- Minecraft ne permet pas d'attacher un objet à un joueur : les ailes le rejoignent à chaque instant. En courant, leur propriétaire
  peut les voir flotter un peu derrière lui.
- Le pack de textures atteint 2 020 Ko : la limite promise passe de 2 à 2,5 Mo.
