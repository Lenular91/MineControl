# 0061 - Dropper et Dé à coudre

## Contexte

Ce sont les huitième et neuvième mini-jeux ([ADR 0053](0053-mini-jeux.md)). Les deux
se jouent en tombant dans l'eau, mais ils sont différents : le Dropper est une course,
le Dé à coudre se joue à tour de rôle jusqu'au dernier en vie. Comme pour les jeux
précédents, aucun plugin de plus.

## Décision

### Dropper

- **Une course** : il reprend les règles du Jump ([ADR 0055](0055-jump.md)), avec le
  chronomètre, le record et la dernière minute à 30 % d'arrivés. Une course dure au plus 12 minutes.
  Ses records sont séparés de ceux du Jump.
- **Six puits** de 148 blocs, dessinés par `tools/minigames/puits.py` : lanternes,
  cerisier géant, torii, bambouseraie, pagode et dragon. L'eau mène au puits suivant ;
  toucher autre chose ramène en haut du même puits, sans dégâts.
- **Toujours faisable** : la construction simule la chute d'un joueur et creuse les
  obstacles autour de son passage. Elle s'arrête si le puits fini n'a pas de passage
  avec de la marge. Du deuxième au dernier, elle ferme aussi les lignes droites : il
  faut se diriger pour arriver en bas.
- **Qui a fini, ou arrive en retard**, vole au-dessus des puits.

### Dé à coudre

- **Un tour** : 12 s pour sauter du plongeoir. Un bloc à la couleur du joueur remplace
  l'eau à l'endroit de la chute. Rater l'eau ou ne pas sauter coûte une vie.
- **Dé à coudre** : une case dont les quatre voisines ne sont plus de l'eau rapporte une
  vie, cinq au plus, et laisse un bloc d'or.
- **Durée** : les autres attendent leur tour. Un grand groupe a donc moins de vies (3
  jusqu'à 6 joueurs, 2 jusqu'à 12, 1 au-delà) et un bassin plus grand au départ.
- **Bassin plein** : il se remplit de nouveau, un cran plus petit. La partie finit
  toujours par devenir difficile.
- **Seul**, c'est un entraînement sans point. Un ami qui arrive relance la partie. Plus
  tard, les retardataires regardent depuis la galerie.
- Les règles sont dans `tools/minigames/plongeon.py`, le lieu dans `bassin.py`.

### Hub

Sept portails entourent déjà la place. Pour ne pas la resserrer, les deux nouveaux jeux
ont leur propre entrée dans le jardin : un vieux puits et un petit bain, à cliquer. Le
menu de la boussole les montre avec les autres.

## Conséquences

- Deux nouvelles icônes changent le pack de textures : les joueurs le téléchargent à
  la prochaine connexion. Il doit être sur `main` avant la mise à jour d'un serveur.
- La carte est redessinée au premier démarrage après la mise à jour. Les records du
  Jump sont gardés.
- Des robots ont joué des parties complètes sur un vrai serveur, jusqu'à 20 joueurs.
  La difficulté des puits et l'attente entre deux tours restent à valider avec de vrais
  joueurs.
