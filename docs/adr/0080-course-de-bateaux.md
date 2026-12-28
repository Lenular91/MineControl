# 0080 - Course de bateaux sur glace

- **Complète** : [ADR 0053](0053-mini-jeux.md), [ADR 0070](0070-cartes-en-structures.md)

## Contexte

- Les deux jeux de parcours, le Jump et le Dropper, se jouent à pied. Un bateau sur la glace est la seule vraie
  conduite de Minecraft sans mod.
- Le serveur ne conduit pas un bateau : c'est le jeu de chaque joueur qui calcule sa trajectoire.

## Décision

- **Un circuit fermé de 816 blocs, à faire trois fois**, large de 11 blocs. Il est dessiné autour d'une courbe : le
  sol, les bordures, les portes et le décor en découlent. Le décor est un jardin japonais : pont sur un lac, tunnel de
  torii, temple, colline de cristaux, bambous, érables, jardin sec et pagode.
- **Deux glaces.** La piste est en glace compactée, trois passages sont en glace bleue, plus rapide.
- **Onze portes par tour**, dans l'ordre. Elles donnent la place en direct et empêchent de couper. Une porte sautée est
  pardonnée si la suivante est passée : une connexion lente ne coûte pas un tour.
- **Chacun son bateau, invulnérable.** En sortir, prendre celui d'un autre ou tomber à l'eau ramène à la dernière porte,
  dans un bateau neuf. C'est aussi le moyen de se sortir d'un coin.
- **Les règles d'une course sont celles du Jump et du Dropper** : temps, records, fin une minute après l'arrivée de
  30 % des joueurs.
- **Le départ est dans le hub**, sur un petit ponton.

## Conséquences

- La construction s'arrête si la piste est bouchée, si une porte est de travers ou si la salle d'attente est ouverte.
- Un robot prudent, avec la vraie physique du bateau, tourne en une minute environ. La durée d'une course entre joueurs
  reste à mesurer.
- Changer le circuit remet les records à zéro : il faut alors le dire au moment de la mise à jour.
- Le départ d'une course effaçait les arrivées d'une autre en cours, Jump et Dropper compris : il ne touche plus que ses
  propres joueurs.
