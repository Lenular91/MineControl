# 0060 - Build Battle

## Contexte

Build Battle est le septième mini-jeu ([ADR 0053](0053-mini-jeux.md)) : tout le monde
construit sur le même thème, puis chacun note les autres. Les joueurs passent en
mode créatif, qui permet de tout casser et de tout faire apparaître : il faut donc
protéger le reste de l'arène. Comme pour les jeux précédents, aucun plugin de plus.

Avec sept jeux, leur liste prenait aussi trop de place : en haut de l'écran du hub,
sur la page de création et dans les README.

## Décision

BattleArena garde l'entrée, l'attente, le compte à rebours et la sortie, et
n'autorise à construire que pendant la partie. Notre datapack porte les règles,
écrites par `tools/minigames/batir.py` :

1. **Thème** (8 s) : tiré au hasard. Aucun ne revient avant tous les autres.
2. **Construction** (5 min) : chacun caché dans sa salle, en créatif.
3. **Visite** : tout le monde est téléporté de salle en salle. Pour chacune, 15 s pour
   noter de 1 à 5 avec les objets de la barre, puis 4 s pour découvrir l'auteur. Le vote
   se termine en 2 s dès que tout le monde a noté.
4. **Podium** : la moyenne décide, les ex æquo partagent leur place.

- **Sans note** : le joueur compte pour « Bien » (3 sur 5) : s'abstenir ne
  pénalise pas une construction.
- **Départ d'un joueur** : sa salle est sautée. La partie s'arrête s'il ne reste
  qu'une personne.
- **Atelier libre** : à moins de 3 joueurs, on construit sans thème ni note. La partie
  commence au troisième, dans des salles neuves.
- **Retardataires** : ils suivent la partie en spectateurs.

### Vingt salles fermées

Dans la première version, un jardin ouvert laissait voir les constructions des autres
avant la visite. Au premier essai, l'utilisateur a demandé des salles séparées.

- Un mur plein de 7 blocs sépare deux salles : la portée d'un joueur est de 5 blocs, il
  ne peut donc pas le percer.
- Les murs montent à 27 blocs et les joueurs volent jusqu'à 20 : rien ne dépasse et
  personne ne regarde par-dessus. Le haut reste ouvert sur le ciel.
- Côté salle, ils imitent un paravent : panneaux de papier, collines et ciel peints.
- Les noms des joueurs, visibles à travers les murs, sont masqués pendant la
  construction.

### Protection de l'arène

- Un joueur ne peut pas sortir de sa salle, même en volant.
- Les murs sont comparés à une copie cachée sous les salles et réparés en moins d'une
  seconde, un morceau à la fois. Rien n'est réparé pendant que la carte se dessine : la
  copie serait encore l'ancienne.
- Hors du temps de construction, la portée des joueurs est nulle : ils volent sans
  pouvoir toucher un bloc.
- Les objets qui font sortir ou qui explosent malgré les règles sont retirés, comme
  les monstres. Les animaux calmes restent, immobiles.
- Les salles sont nettoyées au début de la partie suivante, en 2 secondes.

### Liste des jeux

- En haut de l'écran, le hub ne nomme que les jeux où quelqu'un joue.
- À la création, chaque jeu tient sur une ligne ; un clic montre ses règles.
- Dans les README, quatre petites cartes par rangée, sans texte dans l'image. Les
  règles sont dans une liste repliée.

### Mise à jour

La carte change, donc le hub et les arènes sont redessinés. Les records du Jump
restent. Le pack de textures ne change pas.

## Limites

- Le jeu ne juge pas ce qui est construit.
- Un retardataire ou un spectateur vole partout et voit toutes les constructions : il
  ne doit rien révéler.
- Les règles ont été vérifiées sur un vrai serveur avec des robots, jusqu'à
  20 joueurs (2 ms de calcul par cycle en moyenne). À 20, la visite dure plus de
  6 minutes. Les durées et le confort restent à valider en jeu.
