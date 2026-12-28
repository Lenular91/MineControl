# 0083 - Kamikakushi, les messages importants à l'écran et dans un carnet

- **Complète** : [ADR 0077](0077-creatures-et-enigmes.md) (les énigmes) et [ADR 0081](0081-kamikakushi-la-suite.md) (la suite)

## Contexte

Les indices, les objectifs et les papiers trouvés s'écrivaient dans le chat. Il défile vite, surtout à plusieurs, et une information
perdue bloquait une énigme. Le jeu n'a qu'une grande ligne au milieu de l'écran, trop courte pour une phrase.

## Décision

- **Un panneau au milieu de l'écran**, sous le viseur : quatre lignes au plus, avec sa sorte (indice, objectif, danger, forêt) et sa
  couleur. Il est écrit avec nos propres polices, une par ligne, dans le sous-titre du jeu : aucun mod n'est nécessaire.
- **Les panneaux attendent leur tour.** Deux messages à la suite ne s'effacent pas, un texte long se lit en plusieurs panneaux, et
  chacun reste selon sa longueur. Un danger passe devant tout de suite.
- **Un carnet**, à côté de la lampe, garde chaque indice, chaque papier et chaque objectif, le plus récent en premier. Qui arrive en
  cours de partie reçoit les pages déjà trouvées par les autres.
- **Les paroles** s'affichent comme un sous-titre de film, seulement si l'écran est libre, et n'entrent pas dans le carnet.
- **Le chat garde tout**, comme avant.

## Conséquences

- Les lettres utilisées doivent exister dans nos polices : un test vérifie chaque texte.
- Hanako ne change pas : son école ne donne pas d'indices, c'est voulu.
