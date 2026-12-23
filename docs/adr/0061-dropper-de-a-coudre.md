# 0061 - Dropper et Dé à coudre

## Contexte

Ce sont les huitième et neuvième mini-jeux ([ADR 0053](0053-mini-jeux.md)). Les deux
se jouent en tombant dans l'eau, mais ils sont différents : le Dropper est une course,
le Dé à coudre se joue à tour de rôle jusqu'au dernier en vie. Comme pour les jeux
précédents, aucun plugin de plus.

## Décision

### Dropper

- **Une course** : il reprend les règles du Jump ([ADR 0055](0055-jump.md)), avec le
  chronomètre, le record et la dernière minute à 30 % d'arrivés. Une course dure au plus 15 minutes.
  Ses records sont séparés de ceux du Jump.
- **Six puits** de 148 blocs, dessinés par `tools/minigames/puits.py` : lanternes,
  cerisier géant, torii, bambouseraie, pagode et dragon. L'eau mène au puits suivant ;
  toucher autre chose ramène en haut du même puits, sans dégâts. L'écran le dit : sans
  message, l'utilisateur a pris ce retour pour un bug. Un pied dans l'eau suffit.
- **Toujours faisable** : la construction simule la chute d'un joueur et creuse les
  obstacles autour de son passage. Elle s'arrête si le puits fini n'a pas de passage
  avec de la marge. Elle ferme aussi les lignes droites, dans chaque puits : il
  faut se diriger pour arriver en bas.
- **Qui a fini, ou arrive en retard**, vole au-dessus des puits.

#### Difficulté

Au premier essai, l'utilisateur a trouvé les puits beaucoup trop faciles. La difficulté est
donc mesurée : `tools/minigames/chute.py` fait tomber un bon joueur simulé, qui voit une
seconde et demie devant lui, réagit en 0,15 s et vise presque juste. Il réussissait de
33 à 97 % de ses chutes, et le premier puits presque à chaque fois.

- Ce qui rend un puits difficile est de le traverser d'un bord à l'autre par des passages
  étroits. Ajouter des changements de direction raccourcit les traversées et le rend plus
  facile.
- Les étages des torii, des bambous et de la pagode sont maintenant pleins, sauf au passage.
- Parmi 50 dessins de chaque puits, on garde ceux qui donnent une progression régulière :
  34, 21, 17, 12, 9 puis 7 % de chutes réussies.
- Les temps faits dans les anciens puits sont effacés : personne ne pourrait les battre.

### Dé à coudre

- **Un tour** : 12 s pour sauter du plongeoir. Un bloc à la couleur du joueur remplace
  l'eau à l'endroit de la chute. Rater l'eau ou ne pas sauter coûte une vie, et chacun n'en a
  qu'une au départ.
- **Dé à coudre** : une case dont les quatre voisines ne sont plus de l'eau rapporte une
  vie, cinq au plus, et laisse un bloc d'or.
- **Durée** : les autres attendent leur tour. Un grand groupe a un bassin plus grand au
  départ.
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
